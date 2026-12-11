import json
from datetime import timedelta

from django.conf import settings
from django.utils import timezone


def product_status(product):
    if product.quantity is None:
        return "available"

    unit = product.unit
    amount = float(product.quantity)
    low_stock = (
        (unit == "pcs" and amount <= 2)
        or (unit == "g" and amount <= 200)
        or (unit == "kg" and amount <= 0.5)
        or (unit == "ml" and amount <= 250)
        or (unit == "l" and amount <= 0.5)
    )

    if low_stock:
        return "low_stock"
    if product.expiration_date and (product.expiration_date - timezone.localdate()).days <= 3:
        return "expiring_soon"
    return "available"


def product_to_dict(product):
    return {
        "name": product.name,
        "quantity": float(product.quantity) if product.quantity is not None else None,
        "unit": "" if product.unit == "none" else product.unit,
        "expiration_date": product.expiration_date.isoformat() if product.expiration_date else None,
        "expiration_date_is_estimated": product.expiration_date_is_estimated,
        "status": product_status(product),
    }


def estimate_expiration_date(product_name):
    today = timezone.localdate()
    fallback_days = 7

    if not settings.OPENAI_API_KEY:
        return (
            today + timedelta(days=fallback_days),
            "Estimated fallback: add OPENAI_API_KEY for AI shelf-life estimates.",
            None,
        )

    prompt = (
        "Estimate a typical home-storage expiration date for this food. "
        "Return only realistic shelf life from today. Product: "
        f"{product_name}. Today: {today.isoformat()}."
    )

    schema = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "days_until_expiration": {"type": "integer"},
            "reason": {"type": "string"},
        },
        "required": ["days_until_expiration", "reason"],
    }

    try:
        data, usage = ask_openai_json(prompt, schema, "expiration_estimate")
        days = max(1, min(365, int(data["days_until_expiration"])))
        return today + timedelta(days=days), data["reason"][:255], usage
    except Exception as exc:
        return (
            today + timedelta(days=fallback_days),
            f"AI estimate failed, fallback used: {exc}"[:255],
            None,
        )


_NUTRITION = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "calories": {"type": "integer"},
        "protein": {"type": "number"},
        "fat": {"type": "number"},
        "carbs": {"type": "number"},
    },
    "required": ["calories", "protein", "fat", "carbs"],
}

RECIPE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "title": {"type": "string"},
        "short_description": {"type": "string"},
        "cook_time_minutes": {"type": "integer"},
        "fridge_life_days": {"type": "integer"},
        "difficulty": {"type": "string", "enum": ["easy", "medium", "hard"]},
        "servings": {"type": "integer"},
        "serving_weight_g": {"type": "integer"},
        "nutrition_per_100g": _NUTRITION,
        "nutrition_per_serving": _NUTRITION,
        "ingredients": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "name": {"type": "string"},
                    "graph_name": {"type": "string"},
                    "amount": {"type": "string"},
                    "amount_g": {"type": "number"},
                    "optional": {"type": "boolean"},
                },
                "required": ["name", "graph_name", "amount", "amount_g", "optional"],
            },
        },
        "detailed_steps": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "title", "short_description", "cook_time_minutes", "fridge_life_days", "difficulty", "servings", "serving_weight_g",
        "nutrition_per_100g", "nutrition_per_serving", "ingredients", "detailed_steps",
    ],
}

RECIPES_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {"recipes": {"type": "array", "items": RECIPE_SCHEMA}},
    "required": ["recipes"],
}

_RULES = """Rules:
- Suggest real, familiar home dishes people actually cook (soups, pastas, stir-fries, omelettes, salads, bakes, plov, syrniki and similar). No odd fusion just to use everything up.
- If there is a USER WISH, at least two recipes must clearly follow it (dish type, mood or meal).
- Use the products marked [USE FIRST] first. A recipe may use only a subset of what is at home.
- NEVER use any ingredient listed under NEVER USE, and respect every diet and dislike. If a classic dish needs a forbidden ingredient, use a safe substitute from the graph.
- Prefer ingredients that are at home or staples. You may add a few common missing ingredients.
- When an ingredient is missing but a KNOWN SUBSTITUTE is at home, use the substitute.
- Do not repeat dishes cooked in the last 7 days or marked 'not for me'. Use highly rated dishes as a hint about taste.
- For each ingredient set graph_name to the exact matching name from GRAPH INGREDIENT NAMES (English), or "" if none fits.
- amount_g is the realistic weight in grams (for liquids, ml = g). amount is a readable amount like "2 pcs" or "200 g".
- cook_time_minutes is the TOTAL time including preparation. If a TIME range is given, every recipe must fit it.
- If a MEAL is given, every recipe must be a typical dish for that meal.
- fridge_life_days: how many days the cooked dish keeps in a fridge (soups, stews, plov ~3; dressed salads 1; fried fish 1-2; eggs 1).
- amounts and servings: write the recipe for the number of servings you set in servings.
- Steps must be clear and detailed so a home cook gets an edible, appealing dish.
- KBJU means calories, protein, fat, carbs.
- Return JSON only."""


def generate_recipes(context_text, vocabulary, language="en", count=3):
    """Ask the AI for recipes, grounded in the graph context subgraph."""
    if not settings.OPENAI_API_KEY:
        raise ValueError("OPENAI_API_KEY is not configured on the backend.")
    language_name = "Russian" if language == "ru" else "English"
    prompt = f"""You are the cook. The kitchen knowledge graph gives you this context:

{context_text}

GRAPH INGREDIENT NAMES: {", ".join(vocabulary)}

Write {count} different recipes in {language_name} (titles, names, steps in {language_name}; graph_name stays English).
{_RULES}
"""
    data, usage = ask_openai_json(prompt, RECIPES_SCHEMA, "recipe_recommendations")
    return data.get("recipes", [])[:count], usage


def repair_recipe(recipe, explanation, context_text, vocabulary, language="en"):
    """One repair round: the graph found a safety problem; ask the AI to fix it."""
    language_name = "Russian" if language == "ru" else "English"
    clean = {k: v for k, v in recipe.items() if k in RECIPE_SCHEMA["properties"]}
    prompt = f"""The kitchen graph checked this recipe and found ingredients that are unsafe for the people eating:
{explanation}

Rewrite the recipe so it contains none of the unsafe ingredients, preferably using the safe replacements named above.
Keep the dish recognizable, update amounts and steps. Answer in {language_name}.

Context:
{context_text}

GRAPH INGREDIENT NAMES: {", ".join(vocabulary)}

Recipe JSON:
{json.dumps(clean, ensure_ascii=False)}

{_RULES}
"""
    data, usage = ask_openai_json(prompt, RECIPE_SCHEMA, "recipe_repair")
    return data, usage


def ask_openai_json(prompt, schema, name):
    from openai import OpenAI

    client = OpenAI(api_key=settings.OPENAI_API_KEY)
    response = client.responses.create(
        model=settings.OPENAI_MODEL,
        input=[
            {
                "role": "system",
                "content": "You are a careful nutrition and home cooking assistant. Always return valid JSON.",
            },
            {"role": "user", "content": prompt},
        ],
        text={
            "format": {
                "type": "json_schema",
                "name": name,
                "schema": schema,
                "strict": True,
            }
        },
    )
    usage = None
    if getattr(response, "usage", None) is not None:
        usage = {
            "input_tokens": getattr(response.usage, "input_tokens", 0) or 0,
            "output_tokens": getattr(response.usage, "output_tokens", 0) or 0,
            "total_tokens": getattr(response.usage, "total_tokens", 0) or 0,
        }
    return json.loads(response.output_text), usage


_ask_openai_json = ask_openai_json  # backwards-compatible name
