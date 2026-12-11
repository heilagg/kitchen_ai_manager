"""Quick add: "2 кг картошки, молоко, 6 eggs, курица 800г" or a photo -> product drafts.

With an OpenAI key the AI parses text and photos. Without one, text is parsed
by simple rules. Each draft is matched to a graph Ingredient for the preview.
"""

import base64
import logging
import re

from django.conf import settings

logger = logging.getLogger(__name__)

UNITS = {
    "kg": "kg", "кг": "kg", "килограмм": "kg", "кило": "kg",
    "g": "g", "gr": "g", "г": "g", "гр": "g", "грамм": "g", "граммов": "g",
    "l": "l", "л": "l", "литр": "l", "литра": "l", "литров": "l",
    "ml": "ml", "мл": "ml",
    "pcs": "pcs", "pc": "pcs", "шт": "pcs", "штук": "pcs", "штуки": "pcs", "x": "pcs",
}
_UNIT_RE = "|".join(sorted((re.escape(u) for u in UNITS), key=len, reverse=True))
_NUM = r"(\d+(?:[.,]\d+)?)"
_LEADING = re.compile(rf"^\s*{_NUM}\s*({_UNIT_RE})?\.?\s+(.+)$", re.IGNORECASE)
_TRAILING = re.compile(rf"^(.+?)\s+{_NUM}\s*({_UNIT_RE})?\.?\s*$", re.IGNORECASE)
_SPLIT = re.compile(r"[,;\n]+|\s+(?:и|and)\s+", re.IGNORECASE)

DRAFT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "name": {"type": "string"},
                    "quantity": {"type": ["number", "null"]},
                    "unit": {"type": "string", "enum": ["g", "kg", "ml", "l", "pcs", "none"]},
                },
                "required": ["name", "quantity", "unit"],
            },
        }
    },
    "required": ["items"],
}


def parse_text_rules(text):
    drafts = []
    for chunk in _SPLIT.split(text or ""):
        chunk = chunk.strip(" .")
        if not chunk:
            continue
        quantity, unit, name = None, "none", chunk
        m = _LEADING.match(chunk)
        if m:
            quantity, unit_word, name = m.group(1), m.group(2), m.group(3)
        else:
            m = _TRAILING.match(chunk)
            if m:
                name, quantity, unit_word = m.group(1), m.group(2), m.group(3)
        if quantity is not None:
            quantity = float(quantity.replace(",", "."))
            unit = UNITS.get((unit_word or "").lower(), "pcs")
        drafts.append({"name": name.strip()[:100], "quantity": quantity, "unit": unit})
    return drafts


def _language_hint(language):
    return "Russian" if language == "ru" else "English"


def parse_text_ai(text, language="en"):
    from .ai import ask_openai_json

    prompt = (
        "Split this grocery note into products. Use the singular, nominative product name as a person would "
        f"write it on a shelf label, in {_language_hint(language)} unless the user wrote another language. "
        "quantity is a number or null when no amount is given; unit is one of g, kg, ml, l, pcs, none.\n"
        f"Note: {text}"
    )
    data, usage = ask_openai_json(prompt, DRAFT_SCHEMA, "quick_add")
    return data["items"], usage


def parse_photo_ai(image_bytes, content_type, language="en"):
    from openai import OpenAI
    import json

    data_url = f"data:{content_type};base64,{base64.b64encode(image_bytes).decode()}"
    client = OpenAI(api_key=settings.OPENAI_API_KEY)
    response = client.responses.create(
        model=settings.OPENAI_MODEL,
        input=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_text",
                        "text": (
                            "This is a grocery receipt or a photo of a fridge or shelf. List the food products you can "
                            f"identify, with quantity and unit when visible, names in {_language_hint(language)}. "
                            "Skip non-food items, prices and totals."
                        ),
                    },
                    {"type": "input_image", "image_url": data_url},
                ],
            }
        ],
        text={"format": {"type": "json_schema", "name": "photo_add", "schema": DRAFT_SCHEMA, "strict": True}},
    )
    usage = None
    if getattr(response, "usage", None) is not None:
        usage = {
            "input_tokens": response.usage.input_tokens or 0,
            "output_tokens": response.usage.output_tokens or 0,
            "total_tokens": response.usage.total_tokens or 0,
        }
    return json.loads(response.output_text)["items"], usage


def enrich(drafts, language="en", canonical_single_words=False):
    """Attach the matched graph ingredient; tidy names from the rule parser."""
    from .graph.service import ru_name
    from .graph.matching import match_ingredient
    from .graph.store import run
    from .graph import queries as Q

    try:
        ingredients = {r["name"]: r for r in run(Q.ALL_INGREDIENTS)}
    except Exception:
        ingredients = {}
    out = []
    for d in drafts:
        name = (d.get("name") or "").strip()
        if not name:
            continue
        try:
            ingredient = match_ingredient(name, remember=False)
        except Exception:
            ingredient = None
        if canonical_single_words and ingredient and len(name.split()) == 1:
            # "картошки" -> "картофель": rule-parsed single words get the canonical name
            cyrillic = bool(re.search("[а-яё]", name, re.IGNORECASE))
            name = ru_name(ingredient, ingredients.get(ingredient, {}).get("synonyms")) if cyrillic else ingredient
        out.append(
            {
                "name": name[:1].upper() + name[1:],
                "quantity": d.get("quantity"),
                "unit": d.get("unit") if d.get("unit") in ("g", "kg", "ml", "l", "pcs", "none") else "none",
                "expiration_date": None,
                "ingredient": ingredient,
                "ingredient_ru": ru_name(ingredient, ingredients.get(ingredient, {}).get("synonyms")) if ingredient else None,
            }
        )
    return out
