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
        return today + timedelta(days=fallback_days), "Estimated fallback: add OPENAI_API_KEY for AI shelf-life estimates."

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
        data = _ask_openai_json(prompt, schema, "expiration_estimate")
        days = max(1, min(365, int(data["days_until_expiration"])))
        return today + timedelta(days=days), data["reason"][:255]
    except Exception as exc:
        return today + timedelta(days=fallback_days), f"AI estimate failed, fallback used: {exc}"[:255]


def generate_recipes(products, profile, language="en"):
    product_data = [product_to_dict(product) for product in products]
    if not product_data:
        return []

    if not settings.OPENAI_API_KEY:
        raise ValueError("OPENAI_API_KEY is not configured on the backend.")

    language_name = "Russian" if language == "ru" else "English"
    prompt = f"""
Generate 3 detailed home recipes in {language_name} based on available products.

User preferences:
- Diet: {profile.diet or "not specified"}
- Allergies: {profile.allergies or "not specified"}

Available products JSON:
{json.dumps(product_data, ensure_ascii=False)}

Rules:
- Use available ingredients when possible.
- You may add missing ingredients, but mark them with status "missing".
- Ingredients that are available but low_stock or expiring_soon must keep that status.
- Every recipe must include title, ingredients, cook time, difficulty, servings, serving weight, KBJU per 100 g, KBJU per serving, and very detailed cooking steps.
- KBJU means calories, protein, fat, carbs. If language is English, use the label "nutrition"; if Russian, use "КБЖУ".
- Give realistic gram amounts for ingredients and portions.
- Return JSON only.
"""

    schema = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "recipes": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "id": {"type": "string"},
                        "title": {"type": "string"},
                        "cook_time_minutes": {"type": "integer"},
                        "difficulty": {"type": "string"},
                        "servings": {"type": "integer"},
                        "serving_weight_g": {"type": "integer"},
                        "nutrition_per_100g": {
                            "type": "object",
                            "additionalProperties": False,
                            "properties": {
                                "calories": {"type": "integer"},
                                "protein": {"type": "number"},
                                "fat": {"type": "number"},
                                "carbs": {"type": "number"},
                            },
                            "required": ["calories", "protein", "fat", "carbs"],
                        },
                        "nutrition_per_serving": {
                            "type": "object",
                            "additionalProperties": False,
                            "properties": {
                                "calories": {"type": "integer"},
                                "protein": {"type": "number"},
                                "fat": {"type": "number"},
                                "carbs": {"type": "number"},
                            },
                            "required": ["calories", "protein", "fat", "carbs"],
                        },
                        "ingredients": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "additionalProperties": False,
                                "properties": {
                                    "name": {"type": "string"},
                                    "amount": {"type": "string"},
                                    "status": {
                                        "type": "string",
                                        "enum": ["available", "missing", "low_stock", "expiring_soon", "estimated_expiration"],
                                    },
                                },
                                "required": ["name", "amount", "status"],
                            },
                        },
                        "short_description": {"type": "string"},
                        "detailed_steps": {
                            "type": "array",
                            "items": {"type": "string"},
                        },
                    },
                    "required": [
                        "id",
                        "title",
                        "cook_time_minutes",
                        "difficulty",
                        "servings",
                        "serving_weight_g",
                        "nutrition_per_100g",
                        "nutrition_per_serving",
                        "ingredients",
                        "short_description",
                        "detailed_steps",
                    ],
                },
            }
        },
        "required": ["recipes"],
    }

    data = _ask_openai_json(prompt, schema, "recipe_recommendations")
    return data.get("recipes", [])


def _ask_openai_json(prompt, schema, name):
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
    return json.loads(response.output_text)
