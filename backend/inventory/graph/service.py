"""Graph logic: Context -> (AI) -> Validation -> Memory, plus the offline fallback.

Everything user-specific is anchored on (:User {user_id}) so one store safely
holds many users.
"""

import logging
import math
import re
import uuid
from datetime import date, timedelta

from django.utils import timezone

from . import queries as Q
from .knowledge import ALLERGENS
from .matching import match_ingredient, normalize, vocabulary
from .store import run, run_many

logger = logging.getLogger(__name__)

EXPIRING_DAYS = 3
_LOW_FRACTION = 0.9


# ---------------------------------------------------------------- helpers
def today():
    return timezone.localdate()


def days_left(iso):
    if not iso:
        return None
    try:
        return (date.fromisoformat(str(iso)[:10]) - today()).days
    except ValueError:
        return None


def to_grams(quantity, unit, piece_g):
    """Product quantity in grams, or None when unknown."""
    if quantity is None:
        return None
    q = float(quantity)
    if unit in ("g", "ml"):
        return q
    if unit in ("kg", "l"):
        return q * 1000
    if unit == "pcs":
        return q * piece_g if piece_g else None
    return None


def from_grams(grams, unit, piece_g):
    """Convert grams back into the product's unit (for deductions)."""
    if unit in ("g", "ml"):
        return round(grams, 1)
    if unit in ("kg", "l"):
        return round(grams / 1000, 3)
    if unit == "pcs" and piece_g:
        return max(1, math.ceil(grams / piece_g - 0.25))
    return None


def amount_text(grams, piece_g=None):
    if grams is None:
        return ""
    if piece_g and piece_g >= 30 and grams >= piece_g * 0.8:
        pcs = round(grams / piece_g)
        return f"{pcs} pcs (~{int(grams)} g)"
    return f"{int(round(grams))} g"


def node(text, kind):
    return {"n": text, "k": kind}


def rel(name, direction="->", props=None):
    return {"r": name, "dir": direction, "props": props or {}}


def _days_text(days):
    if days is None:
        return ""
    if days < 0:
        return f"expired {-days} day(s) ago"
    if days == 0:
        return "expires today"
    if days == 1:
        return "expires in 1 day"
    return f"expires in {days} days"


def ru_name(ingredient_name, synonyms):
    for syn in synonyms or []:
        if re.search("[а-яё]", syn, re.IGNORECASE):
            return syn
    return ingredient_name


# ---------------------------------------------------------------- users & people
_ensured = set()


def self_pid(uid):
    return f"u{uid}:me"


def ensure_user(user):
    """Create (:User) and the self (:Person) once per process; migrate old profile fields."""
    if user.id in _ensured:
        return
    run(Q.ENSURE_USER, {"uid": user.id, "username": user.username})
    run(Q.ENSURE_SELF_PERSON, {"uid": user.id, "pid": self_pid(user.id), "name": user.username})
    _migrate_profile(user)
    _ensured.add(user.id)


def forget_ensured():
    _ensured.clear()


def _migrate_profile(user):
    """Move the legacy UserProfile.diet / allergies text into the graph (once)."""
    rows = run(Q.SELF_MIGRATED, {"pid": self_pid(user.id)})
    if rows and rows[0]["migrated"]:
        return
    from ..models import UserProfile

    profile = UserProfile.objects.filter(user=user).first()
    allergies, dislikes, diets = [], [], []
    if profile is not None:
        for word in re.split(r"[,;\n]+", profile.allergies or ""):
            if not word.strip():
                continue
            allergen = match_allergen(word)
            if allergen:
                allergies.append(allergen)
            else:
                ing = match_ingredient(word, remember=False)
                if ing:
                    dislikes.append(ing)
        diet = match_diet(profile.diet or "")
        if diet:
            diets.append(diet)
    if allergies or diets or dislikes:
        _set_prefs(user.id, self_pid(user.id), allergies, diets, dislikes)
    run(Q.SET_SELF_MIGRATED, {"pid": self_pid(user.id)})


_DIET_WORDS = {
    "Vegetarian": ["vegetarian", "вегетариан"],
    "Vegan": ["vegan", "веган"],
    "Pescatarian": ["pescatarian", "пескетариан"],
    "Gluten-free": ["gluten", "глютен", "celiac", "целиак"],
    "Dairy-free": ["dairy", "lactose", "лактоз", "без молочн"],
    "Halal": ["halal", "халял", "no pork", "без свинины"],
}


def match_diet(text):
    t = (text or "").lower()
    for diet, words in _DIET_WORDS.items():
        if any(w in t for w in words):
            return diet
    return None


def match_allergen(text):
    t = (text or "").strip().lower()
    if not t:
        return None
    for name, keywords in ALLERGENS.items():
        if t == name.lower():
            return name
    for name, keywords in ALLERGENS.items():
        if any(k in t for k in keywords) or (len(t) >= 4 and any(t in k for k in keywords)):
            return name
    if "nut" in t.split() or t in ("nuts", "орехи"):
        return "Tree nuts"
    return None


def list_people(uid):
    return run(Q.PEOPLE, {"uid": uid})


def _set_prefs(uid, pid, allergies, diets, dislikes):
    params = {"uid": uid, "pid": pid}
    run_many(
        [
            (Q.CLEAR_PERSON_PREFS, params),
            (Q.SET_PERSON_ALLERGIES, {**params, "names": sorted(set(allergies))}),
            (Q.SET_PERSON_DIETS, {**params, "names": sorted(set(diets))}),
            (Q.SET_PERSON_DISLIKES, {**params, "names": sorted(set(dislikes))}),
        ]
    )


def save_person(uid, data, pid=None):
    """Create or update a Person. Free-text allergies/dislikes are matched to graph nodes."""
    name = (data.get("name") or "").strip()[:60]
    if not pid:
        if not name:
            raise ValueError("Name is required.")
        pid = f"u{uid}:{uuid.uuid4().hex[:10]}"
        run(Q.UPSERT_PERSON, {"uid": uid, "pid": pid, "name": name})
    else:
        existing = {p["pid"]: p for p in list_people(uid)}
        if pid not in existing:
            raise LookupError("Person not found.")
        if name:
            run(Q.RENAME_PERSON, {"uid": uid, "pid": pid, "name": name})

    unmatched = []
    allergies = []
    for item in data.get("allergies") or []:
        allergen = match_allergen(item)
        (allergies.append(allergen) if allergen else unmatched.append(item))
    diets = [d for d in (data.get("diets") or []) if d in _known_diets()]
    dislikes = []
    for item in data.get("dislikes") or []:
        ing = match_ingredient(item)
        (dislikes.append(ing) if ing else unmatched.append(item))
    _set_prefs(uid, pid, allergies, diets, dislikes)
    person = next(p for p in list_people(uid) if p["pid"] == pid)
    return person, unmatched


def delete_person(uid, pid):
    run(Q.DELETE_PERSON, {"uid": uid, "pid": pid})


_diet_cache = []


def _known_diets():
    if not _diet_cache:
        _diet_cache.extend(r["name"] for r in run(Q.ALL_DIETS))
    return _diet_cache


def vocab():
    return {
        "allergens": [r["name"] for r in run(Q.ALL_ALLERGENS)],
        "diets": _known_diets(),
        "ingredients": vocabulary(),
    }


# ---------------------------------------------------------------- product sync
def sync_product(product):
    """Mirror one Django Product into the graph and link it to its Ingredient."""
    ingredient = match_ingredient(product.name, use_llm=True)
    run_many(
        [
            (
                Q.UPSERT_PRODUCT,
                {
                    "uid": product.user_id,
                    "product_id": product.id,
                    "name": product.name,
                    "quantity": float(product.quantity) if product.quantity is not None else None,
                    "unit": product.unit,
                    "expiration_date": product.expiration_date.isoformat() if product.expiration_date else None,
                    "status": product.status,
                },
            ),
            (Q.LINK_PRODUCT_INGREDIENT, {"product_id": product.id, "ingredient": ingredient or ""}),
        ]
    )
    return ingredient


def delete_product(product_id):
    run(Q.DELETE_PRODUCT, {"product_id": product_id})


def resync_user(user, products):
    """Full resync of one user's products (used by manage.py sync_graph)."""
    ensure_user(user)
    keep = {p.id for p in products}
    for row in run(Q.USER_PRODUCT_IDS, {"uid": user.id}):
        if row["product_id"] not in keep:
            delete_product(row["product_id"])
    for product in products:
        sync_product(product)


# ---------------------------------------------------------------- context
class Kitchen:
    """What one user has at home, loaded once per request."""

    def __init__(self, uid):
        self.uid = uid
        self.products = run(Q.HOME_PRODUCTS, {"uid": uid})
        for p in self.products:
            p["days_left"] = days_left(p["expiration_date"])
            p["grams"] = to_grams(p["quantity"], p["unit"], p["piece_g"])
        self.by_ingredient = {}
        for p in self.products:
            if p["ingredient"]:
                self.by_ingredient.setdefault(p["ingredient"], []).append(p)
        for items in self.by_ingredient.values():
            items.sort(key=lambda x: (x["days_left"] if x["days_left"] is not None else 999))
        staples = run(Q.STAPLES, {"uid": uid})
        row = staples[0] if staples else {"mine": [], "defaults": []}
        self.staples = set(row["mine"] or []) | set(row["defaults"] or [])
        self.ingredients = {r["name"]: r for r in run(Q.ALL_INGREDIENTS)}

    def expiring(self):
        return [p for p in self.products if p["days_left"] is not None and p["days_left"] <= EXPIRING_DAYS]

    def low_stock(self):
        out = []
        for p in self.products:
            g, unit, q = p["grams"], p["unit"], p["quantity"]
            if q is None:
                continue
            if (unit == "pcs" and q <= 2) or (g is not None and unit in ("g", "ml", "kg", "l") and g <= 200):
                out.append(p)
        return out


MEAL_RULES = {
    "breakfast": (
        "BREAKFAST: only classic breakfast dishes (omelette, fried or scrambled eggs, shakshuka, syrniki, "
        "bliny, oladyi or pancakes, porridge: oatmeal, semolina, rice, buckwheat; toasts, granola with yogurt, "
        "sandwiches). No soups and no heavy main courses."
    ),
    "lunch": (
        "LUNCH: a filling main meal (a soup, or meat / fish / chicken with a side such as rice, potatoes, "
        "buckwheat or pasta; plov, pasta, casseroles). No porridges, pancakes or sweet breakfast dishes."
    ),
    "dinner": (
        "DINNER: a satisfying main dish, may be a bit lighter than lunch (meat / fish / chicken with vegetables "
        "or a side, stews, pasta, stir-fries, casseroles, warm salads with protein). No porridges, pancakes or "
        "sweet breakfast dishes."
    ),
}
MEALS = tuple(MEAL_RULES)


def time_range_text(min_minutes, max_minutes):
    if min_minutes and max_minutes:
        return f"{min_minutes}-{max_minutes} minutes"
    if max_minutes:
        return f"at most {max_minutes} minutes"
    if min_minutes:
        return f"at least {min_minutes} minutes"
    return ""


_STOP_WORDS = {"с", "со", "и", "в", "на", "по", "из", "для", "with", "and", "the", "a", "of", "in", "on", "style"}
BREAKFAST_WORDS = (
    "omelet", "omelette", "scrambl", "fried egg", "frittata", "egg bake", "egg casserole", "porridge", "oatmeal", "pancake", "syrniki", "granola", "toast",
    "омлет", "яичниц", "яичн", "фриттат", "скрамбл", "болтун", "глазун", "каша", "овсянк", "блин", "оладь", "сырник", "гранол", "тост", "гренк",
)


def title_stems(title):
    """Word stems of a title, so "Яичница с шпинатом" and "Яичница со шпинатом" count as the same dish."""
    words = re.findall(r"[a-zа-яё]+", (title or "").lower())
    return frozenset(w[:5] for w in words if len(w) > 2 and w not in _STOP_WORDS)


def similar_titles(a, b):
    sa, sb = (a if isinstance(a, frozenset) else title_stems(a)), (b if isinstance(b, frozenset) else title_stems(b))
    if not sa or not sb:
        return False
    return len(sa & sb) / len(sa | sb) >= 0.75


def looks_like_breakfast(title):
    low = (title or "").lower()
    return any(w in low for w in BREAKFAST_WORDS)


def fits_time(recipe, min_minutes=None, max_minutes=None):
    """Strict check of the total cooking time (including prep) against the chosen range."""
    if not min_minutes and not max_minutes:
        return True
    try:
        minutes = int(recipe.get("cook_time_minutes") or 0)
    except (TypeError, ValueError):
        return False
    if minutes <= 0:
        return False
    return (not min_minutes or minutes >= min_minutes) and (not max_minutes or minutes <= max_minutes)


def build_context(user, pids, max_minutes=None, wish="", min_minutes=None, meal=None, exclude=None):
    """Collect the compact, relevant subgraph that is sent to the AI."""
    uid = user.id
    kitchen = Kitchen(uid)
    since = (today() - timedelta(days=7)).isoformat()
    people = run(Q.PEOPLE_CONSTRAINTS, {"uid": uid, "pids": pids})
    forbidden = run(Q.FORBIDDEN_INGREDIENTS, {"uid": uid, "pids": pids})
    diet_forbidden = run(Q.DIET_FORBIDDEN, {"uid": uid, "pids": pids})
    expiring = kitchen.expiring()
    expiring_ings = sorted({p["ingredient"] for p in expiring if p["ingredient"]})
    subs = run(Q.SUBSTITUTES_AT_HOME, {"uid": uid})
    forbidden_names = {f["ingredient"] for f in forbidden} | {f["ingredient"] for f in diet_forbidden}
    subs = [
        s for s in subs
        if s["substitute"] not in forbidden_names and s["original"] not in kitchen.staples
    ]
    ctx = {
        "kitchen": kitchen,
        "people": people,
        "pids": pids,
        "forbidden": forbidden,
        "diet_forbidden": diet_forbidden,
        "expiring": expiring,
        "low_stock": kitchen.low_stock(),
        "staples": sorted(kitchen.staples),
        "recent": run(Q.RECENTLY_COOKED, {"uid": uid, "since": since}),
        "liked": run(Q.LIKED_RECIPES, {"uid": uid}),
        "rejected": run(Q.REJECTED_RECIPES, {"uid": uid}),
        "substitutes": subs,
        "pairings": run(Q.PAIRINGS_FOR, {"names": expiring_ings}) if expiring_ings else [],
        "inspiration": run(Q.RECIPES_USING, {"uid": uid, "names": expiring_ings}) if expiring_ings else [],
        "max_minutes": max_minutes,
        "min_minutes": min_minutes,
        "meal": meal if meal in MEALS else None,
        "exclude": [str(t)[:150] for t in (exclude or []) if t][:60],
        "wish": (wish or "").strip()[:200],
    }
    return ctx


def _fmt_product(p):
    qty = "" if p["quantity"] is None else f"{p['quantity']:g} {'' if p['unit'] == 'none' else p['unit']}".strip()
    parts = [p["name"]]
    if p["ingredient"] and p["ingredient"].lower() != p["name"].lower():
        parts.append(f"(= {p['ingredient']})")
    if qty:
        parts.append(qty)
    if p["days_left"] is not None:
        parts.append(_days_text(p["days_left"]))
    return " ".join(parts)


def context_text(ctx):
    """Render the context subgraph as compact facts for the prompt."""
    k = ctx["kitchen"]
    lines = []
    lines.append("AT HOME (product, ingredient, quantity, expiry):")
    for p in sorted(k.products, key=lambda x: (x["days_left"] if x["days_left"] is not None else 999)):
        flag = " [USE FIRST]" if p in ctx["expiring"] else (" [LOW]" if p in ctx["low_stock"] else "")
        lines.append(f"- {_fmt_product(p)}{flag}")
    lines.append("ALWAYS AVAILABLE STAPLES: " + ", ".join(ctx["staples"]))
    lines.append("COOKING FOR:")
    for person in ctx["people"]:
        bits = []
        if person["allergens"]:
            bits.append("allergic to " + ", ".join(person["allergens"]))
        if person["diets"]:
            bits.append("diet " + ", ".join(person["diets"]))
        if person["dislikes"]:
            bits.append("dislikes " + ", ".join(person["dislikes"]))
        lines.append(f"- {person['name']}: " + ("; ".join(bits) or "no restrictions"))
    if ctx["forbidden"]:
        lines.append("NEVER USE (graph path ingredient-CONTAINS->allergen<-ALLERGIC_TO-person):")
        for f in ctx["forbidden"]:
            lines.append(f"- {f['ingredient']} (contains {f['allergen']}; {', '.join(f['people'])})")
    if ctx["diet_forbidden"]:
        by_diet = {}
        for f in ctx["diet_forbidden"]:
            by_diet.setdefault(f["diet"], []).append(f["ingredient"])
        for diet, names in by_diet.items():
            lines.append(f"AVOID FOR {diet.upper()} DIET: " + ", ".join(sorted(names)))
    if ctx["substitutes"]:
        lines.append("KNOWN SUBSTITUTES AVAILABLE AT HOME (missing ingredient <- use instead, ratio):")
        for s in ctx["substitutes"][:20]:
            lines.append(f"- {s['original']} <- {s['product']} x{s['ratio']:g} ({s['note']})")
    if ctx["pairings"]:
        lines.append("GOOD PAIRINGS FOR THE EXPIRING ITEMS:")
        for row in ctx["pairings"]:
            lines.append(f"- {row['ingredient']}: {', '.join(row['pairs_with'])}")
    if ctx["inspiration"]:
        lines.append("KNOWN RECIPES THAT USE THE EXPIRING ITEMS: " + ", ".join(r["title"] for r in ctx["inspiration"]))
    if ctx["recent"]:
        lines.append("COOKED IN THE LAST 7 DAYS (do not repeat): " + ", ".join(sorted({r["title"] for r in ctx["recent"]})))
    if ctx["liked"]:
        lines.append("RECIPES THE USER RATED HIGHLY (taste examples): " + ", ".join(f"{r['title']} ({r['stars']}*)" for r in ctx["liked"]))
    if ctx["rejected"]:
        lines.append("USER SAID 'NOT FOR ME' TO: " + ", ".join(r["title"] for r in ctx["rejected"]))
    span = time_range_text(ctx.get("min_minutes"), ctx["max_minutes"])
    if span:
        lines.append(
            f"TIME (hard requirement): the total cooking time including preparation must be {span}. "
            "Set cook_time_minutes honestly; recipes outside this range are rejected."
        )
    if ctx.get("meal"):
        lines.append("MEAL (hard requirement): " + MEAL_RULES[ctx["meal"]])
    if ctx.get("exclude"):
        lines.append("ALREADY SHOWN, suggest different dishes (no repeats or near-copies): " + "; ".join(ctx["exclude"]))
    if ctx["wish"]:
        lines.append(f"USER WISH: {ctx['wish']}")
    return "\n".join(lines)


def context_summary(ctx):
    return {
        "products": len(ctx["kitchen"].products),
        "expiring": [_fmt_product(p) for p in ctx["expiring"]],
        "people": [p["name"] for p in ctx["people"]],
        "allergens": sorted({a for p in ctx["people"] for a in p["allergens"]}),
        "diets": sorted({d for p in ctx["people"] for d in p["diets"]}),
        "forbidden_count": len({f["ingredient"] for f in ctx["forbidden"]}),
        "substitutes_at_home": len(ctx["substitutes"]),
        "recently_cooked": sorted({r["title"] for r in ctx["recent"]}),
        "liked": [r["title"] for r in ctx["liked"]],
        "facts": len(context_text(ctx).splitlines()),
    }


# ---------------------------------------------------------------- validation
def _keyword_allergens(name, allergens):
    low = (name or "").lower()
    return [a for a in allergens if any(k in low for k in ALLERGENS.get(a, []))]


def validate_recipe(ctx, recipe):
    """Check one recipe against the graph. Returns (recipe_with_graph_info, conflicts).

    conflicts: list of {ingredient, allergen, people, safe_substitutes} that make it unsafe.
    """
    kitchen = ctx["kitchen"]
    uid, pids = kitchen.uid, ctx["pids"]
    vocab_names = kitchen.ingredients
    people_allergens = sorted({a for p in ctx["people"] for a in p["allergens"]})
    people_diets = sorted({d for p in ctx["people"] for d in p["diets"]})

    items = recipe.get("ingredients", [])
    for item in items:
        gname = item.get("graph_name") or ""
        if gname not in vocab_names:
            gname = match_ingredient(item.get("name", ""), remember=False) or match_ingredient(gname, remember=False) or ""
        item["graph_name"] = gname
    names = sorted({i["graph_name"] for i in items if i["graph_name"]})

    allergen_rows = run(Q.ALLERGEN_PATHS, {"uid": uid, "pids": pids, "names": names}) if names else []
    diet_rows = run(Q.DIET_PATHS, {"uid": uid, "pids": pids, "names": names}) if names else []
    dislike_rows = run(Q.DISLIKE_PATHS, {"uid": uid, "pids": pids, "names": names}) if names else []

    # Ingredients we may need a substitute for: conflicts + missing ones.
    paths, warnings, conflicts = [], [], []
    by_ing = {}
    for row in allergen_rows:
        entry = by_ing.setdefault(row["ingredient"], {"ingredient": row["ingredient"], "allergen": row["allergen"], "people": []})
        if row["person"] not in entry["people"]:
            entry["people"].append(row["person"])
    # Safety net: names the graph does not know, scanned for allergen keywords.
    unmatched = []
    for item in items:
        if not item["graph_name"]:
            unmatched.append(item.get("name", ""))
            for allergen in _keyword_allergens(item.get("name", ""), people_allergens):
                people = [p["name"] for p in ctx["people"] if allergen in p["allergens"]]
                by_ing.setdefault(item.get("name", ""), {"ingredient": item.get("name", ""), "allergen": allergen, "people": people, "unmatched": True})

    availability = _availability(kitchen, items)
    need_subs = set(by_ing) | {r["ingredient"] for r in diet_rows} | {r["ingredient"] for r in dislike_rows}
    need_subs |= {i["graph_name"] for i in items if i.get("availability") == "buy" and i["graph_name"]}
    sub_rows = run(Q.SUBSTITUTE_OPTIONS, {"names": sorted(need_subs)}) if need_subs else []
    safe_subs = {}
    for s in sub_rows:
        if set(s["alt_allergens"] or []) & set(people_allergens):
            continue
        if set(s["alt_violates"] or []) & set(people_diets):
            continue
        s["at_home"] = s["substitute"] in kitchen.by_ingredient or s["substitute"] in kitchen.staples
        safe_subs.setdefault(s["original"], []).append(s)
    for options in safe_subs.values():
        options.sort(key=lambda s: (not s["at_home"], s["substitute"]))

    for ing, entry in by_ing.items():
        entry["safe_substitutes"] = safe_subs.get(ing, [])
        conflicts.append(entry)
        for person in entry["people"]:
            first = node(ing + (" (not in graph, keyword match)" if entry.get("unmatched") else ""), "Ingredient")
            paths.append(
                {
                    "kind": "allergen",
                    "segments": [first, rel("CONTAINS"), node(entry["allergen"], "Allergen"), rel("ALLERGIC_TO", "<-"), node(person, "Person")],
                }
            )

    for row in diet_rows:
        options = safe_subs.get(row["ingredient"], [])
        hint = f"; try {options[0]['substitute']}" if options else ""
        warnings.append(f"{row['ingredient']} breaks {row['person']}'s {row['diet']} diet{hint}")
        paths.append({"kind": "diet", "segments": [node(row["ingredient"], "Ingredient"), rel("VIOLATES"), node(row["diet"], "Diet"), rel("FOLLOWS", "<-"), node(row["person"], "Person")]})
    for row in dislike_rows:
        options = safe_subs.get(row["ingredient"], [])
        hint = f"; try {options[0]['substitute']}" if options else ""
        warnings.append(f"{row['person']} dislikes {row['ingredient']}{hint}")
        paths.append({"kind": "dislike", "segments": [node(row["person"], "Person"), rel("DISLIKES"), node(row["ingredient"], "Ingredient")]})

    # Substitutes for missing ingredients that are at home.
    for item in items:
        if item.get("availability") != "buy" or not item["graph_name"]:
            continue
        home = [s for s in safe_subs.get(item["graph_name"], []) if s["substitute"] in kitchen.by_ingredient]
        if not home:
            continue
        s = home[0]
        product = kitchen.by_ingredient[s["substitute"]][0]
        need_g = item.get("amount_g") or 0
        item["availability"] = "substitute"
        item["substitute"] = {"ingredient": s["substitute"], "product": product["name"], "ratio": s["ratio"], "note": s["note"]}
        item["deduct"] = _plan_deduction(kitchen.by_ingredient[s["substitute"]], need_g * (s["ratio"] or 1))
        paths.append(
            {
                "kind": "substitute",
                "segments": [
                    node(f"needs {item['graph_name']} (not at home)", "Ingredient"),
                    rel("SUBSTITUTE_FOR", "<-", {"ratio": s["ratio"]}),
                    node(s["substitute"], "Ingredient"),
                    rel("IS_A", "<-"),
                    node(f"your {product['name']}", "Product"),
                ],
                "note": s["note"],
            }
        )

    # Expiring products this recipe uses.
    used_expiring = []
    for item in items:
        for p in kitchen.by_ingredient.get(item["graph_name"], []) if item["graph_name"] else []:
            if p["days_left"] is not None and p["days_left"] <= EXPIRING_DAYS:
                used_expiring.append(p["name"])
                paths.insert(
                    0,
                    {
                        "kind": "expiring",
                        "segments": [
                            node(f"your {p['name']} ({_days_text(p['days_left'])})", "Product"),
                            rel("IS_A"),
                            node(item["graph_name"], "Ingredient"),
                            rel("NEEDS", "<-"),
                            node("this recipe", "Recipe"),
                        ],
                    },
                )
                break

    for item in items:
        item["status"] = _legacy_status(item)
    checked = [p["name"] for p in ctx["people"]]
    recipe["graph"] = {
        "status": "blocked" if conflicts else ("warning" if warnings else "safe"),
        "checked_people": checked,
        "warnings": warnings,
        "paths": paths,
        "unmatched": unmatched,
        "used_expiring": sorted(set(used_expiring)),
        "missing": [i["name"] for i in items if i.get("availability") == "buy" and not i.get("optional")],
        "fixes": recipe.get("graph", {}).get("fixes", []),
    }
    return recipe, conflicts


def _plan_deduction(products, grams):
    """Take ``grams`` from products, soonest-expiring first."""
    plan, left = [], grams
    for p in products:
        if left <= 0:
            break
        if p["grams"] is None:
            plan.append({"product_id": p["product_id"], "product_name": p["name"], "amount": None, "unit": p["unit"]})
            break
        take = min(left, p["grams"])
        amount = from_grams(take, p["unit"], p["piece_g"])
        if amount:
            plan.append({"product_id": p["product_id"], "product_name": p["name"], "amount": amount, "unit": p["unit"]})
        left -= take
    return plan


def _availability(kitchen, items):
    for item in items:
        g = item.get("graph_name")
        need = float(item.get("amount_g") or 0)
        products = kitchen.by_ingredient.get(g, []) if g else []
        item["deduct"] = []
        item.pop("substitute", None)
        item["piece_g"] = (kitchen.ingredients.get(g) or {}).get("piece_g") if g else None
        if products:
            known = [p["grams"] for p in products if p["grams"] is not None]
            have = sum(known)
            unknown = len(known) < len(products)
            item["have_g"] = None if unknown else round(have)
            item["availability"] = "have" if unknown or not need or have >= need * _LOW_FRACTION else "low"
            days = [p["days_left"] for p in products if p["days_left"] is not None]
            item["expiring_days"] = min(days) if days and min(days) <= EXPIRING_DAYS else None
            item["deduct"] = _plan_deduction(products, need) if need else []
        elif g and g in kitchen.staples:
            item["availability"] = "staple"
        else:
            item["availability"] = "buy"
    return items


def _legacy_status(item):
    a = item.get("availability")
    if a == "have":
        return "expiring_soon" if item.get("expiring_days") is not None else "available"
    if a == "low":
        return "low_stock"
    if a == "staple":
        return "available"
    if a == "substitute":
        return "substitute"
    return "missing"


def apply_substitutions(recipe, conflicts):
    """Deterministic fix: swap each conflicting ingredient for a safe graph substitute.

    Returns False when some conflict has no safe substitute (recipe must be blocked).
    """
    fixes = []
    for conflict in conflicts:
        options = conflict.get("safe_substitutes") or []
        if not options:
            return False, []
        sub = options[0]
        old = conflict["ingredient"]
        for item in recipe["ingredients"]:
            if item.get("graph_name") == old or item.get("name") == old:
                grams = (item.get("amount_g") or 0) * (sub["ratio"] or 1)
                item["replaced"] = item.get("name")
                item["name"] = sub["substitute"]
                item["graph_name"] = sub["substitute"]
                item["amount_g"] = grams
                item["amount"] = amount_text(grams)
        pattern = re.compile(re.escape(old), re.IGNORECASE)
        recipe["detailed_steps"] = [pattern.sub(sub["substitute"].lower(), s) for s in recipe.get("detailed_steps", [])]
        fixes.append(
            {
                "kind": "allergen_fix",
                "text": f"Replaced {old} with {sub['substitute']} ({sub['note'] or 'graph substitute'})",
                "segments": [
                    node(old, "Ingredient"), rel("CONTAINS"), node(conflict["allergen"], "Allergen"),
                    rel("ALLERGIC_TO", "<-"), node(", ".join(conflict["people"]), "Person"),
                ],
                "replacement": [node(sub["substitute"], "Ingredient"), rel("SUBSTITUTE_FOR", "->", {"ratio": sub["ratio"]}), node(old, "Ingredient")],
            }
        )
    return True, fixes


def conflict_explanation(conflicts):
    lines = []
    for c in conflicts:
        options = ", ".join(s["substitute"] for s in c.get("safe_substitutes", [])[:3]) or "no known substitute - drop it"
        lines.append(
            f"- {c['ingredient']} -CONTAINS-> {c['allergen']} <-ALLERGIC_TO- {', '.join(c['people'])}. Safe replacements from the graph: {options}."
        )
    return "\n".join(lines)


def finalize(ctx, recipe, conflicts, repaired_by=None, original_conflicts=None):
    """Set the final graph status and the human-readable badge."""
    g = recipe["graph"]
    if original_conflicts and not conflicts:
        g["status"] = "fixed"
        if repaired_by == "ai":
            for c in original_conflicts:
                g["fixes"].append(
                    {
                        "kind": "allergen_fix",
                        "text": f"AI suggested {c['ingredient']}; the graph found it unsafe and the AI replaced it",
                        "segments": [
                            node(c["ingredient"], "Ingredient"), rel("CONTAINS"), node(c["allergen"], "Allergen"),
                            rel("ALLERGIC_TO", "<-"), node(", ".join(c["people"]), "Person"),
                        ],
                    }
                )
    elif conflicts:
        g["status"] = "blocked"
        g["blocked_reason"] = "; ".join(
            f"{c['ingredient']} contains {c['allergen']} ({', '.join(c['people'])}) and the graph has no safe substitute"
            for c in conflicts
        )
    return recipe


# ---------------------------------------------------------------- offline recommendations
def _recipe_from_graph(row, kitchen, language):
    items = []
    for need in row["needs"]:
        if not need.get("name"):
            continue
        info = kitchen.ingredients.get(need["name"], {})
        display = ru_name(need["name"], info.get("synonyms")) if language == "ru" else (need.get("label") or need["name"])
        items.append(
            {
                "name": display,
                "graph_name": need["name"],
                "amount_g": need["amount_g"],
                "amount": amount_text(need["amount_g"], info.get("piece_g")),
                "optional": bool(need.get("optional")),
            }
        )
    title = row["title_ru"] if language == "ru" and row.get("title_ru") else row["title"]
    return {
        "id": row["rid"],
        "rid": row["rid"],
        "title": title,
        "short_description": row.get("short_description") or "",
        "cook_time_minutes": row["cook_time"],
        "difficulty": row["difficulty"] or "easy",
        "servings": row["servings"] or 2,
        "nutrition_per_serving": {"calories": row["kcal_per_serving"], "protein": None, "fat": None, "carbs": None} if row.get("kcal_per_serving") else None,
        "ingredients": items,
        "detailed_steps": list(row["steps"] or []),
        "source": row.get("source") or "seed",
        "meals": [m for m in (row.get("meals") or []) if m],
        "fridge_life_days": row.get("fridge_life_days"),
    }


def _title_key(text):
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def candidate_rows(ctx):
    """Graph recipes that pass the hard filters: time range, meal type, not rejected, not already shown."""
    rows = run(
        Q.CANDIDATE_RECIPES,
        {"uid": ctx["kitchen"].uid, "max_minutes": ctx["max_minutes"], "min_minutes": ctx.get("min_minutes"), "meal": ctx.get("meal")},
    )
    excluded = {_title_key(t) for t in ctx.get("exclude") or []}
    excluded_rids = set(ctx.get("exclude_rids") or [])
    return [
        r for r in rows
        if r["rid"] not in excluded_rids
        and _title_key(r["title"]) not in excluded
        and _title_key(r.get("title_ru")) not in excluded
    ]


def offline_recommendations(ctx, language="en", count=3):
    """Rank graph recipes (seed + the user's saved ones) by how well they use what is at home."""
    kitchen = ctx["kitchen"]
    rows = candidate_rows(ctx)
    recent = {r["rid"] for r in ctx["recent"]}
    liked = {r["rid"] for r in ctx["liked"]}
    forbidden = {f["ingredient"] for f in ctx["forbidden"]}
    expiring_ings = {p["ingredient"] for p in ctx["expiring"] if p["ingredient"]}
    wish = normalize(ctx["wish"])

    scored = []
    for row in rows:
        required = [n for n in row["needs"] if n.get("name") and not n.get("optional")]
        if not required:
            continue
        have = sum(1 for n in required if n["name"] in kitchen.by_ingredient or n["name"] in kitchen.staples)
        coverage = have / len(required)
        uses_expiring = sum(1 for n in row["needs"] if n.get("name") in expiring_ings)
        score = coverage * 10 + uses_expiring * 4
        if row["rid"] in recent:
            score -= 6
        if row["rid"] in liked:
            score += 2
        if any(n.get("name") in forbidden for n in required):
            score -= 1.5  # fixable, but slightly less attractive
        if wish:
            title_words = normalize(f"{row['title']} {row.get('title_ru') or ''}")
            score += 5 * sum(1 for w in set(wish.split()) if len(w) > 3 and w[:5] in title_words)
        scored.append((score, row))
    scored.sort(key=lambda x: -x[0])

    results = []
    for _score, row in scored[: count * 3]:
        recipe = _recipe_from_graph(row, kitchen, language)
        recipe, conflicts = validate_recipe(ctx, recipe)
        if conflicts:
            ok, fixes = apply_substitutions(recipe, conflicts)
            if ok:
                recipe, still = validate_recipe(ctx, recipe)
                recipe["graph"]["fixes"] = fixes
                finalize(ctx, recipe, still, original_conflicts=conflicts)
                # The fixed variant becomes the user's own recipe when cooked or saved.
                recipe["rid"] = None
                recipe["id"] = f"fix:{row['rid']}"
            else:
                finalize(ctx, recipe, conflicts)
                continue  # offline mode: skip blocked recipes, there are better ones
        results.append(recipe)
        if len(results) >= count:
            break
    return results


# ---------------------------------------------------------------- memory
def upsert_user_recipe(uid, recipe, source="ai", meals=None):
    """Store a recipe the user cooked/saved, with its NEEDS edges. Returns its rid."""
    rid = recipe.get("rid") or ""
    if rid.startswith("seed:"):
        return rid
    if not rid.startswith(f"u{uid}:"):
        rid = f"u{uid}:{uuid.uuid4().hex[:12]}"
    needs = []
    seen = set()
    for item in recipe.get("ingredients", []):
        gname = item.get("graph_name") or match_ingredient(item.get("name", ""), remember=False)
        if not gname or gname in seen:
            continue
        seen.add(gname)
        needs.append(
            {
                "name": gname,
                "amount_g": float(item.get("amount_g") or 0),
                "optional": bool(item.get("optional")),
                "label": (item.get("name") or gname)[:80],
            }
        )
    nutrition = recipe.get("nutrition_per_serving") or {}
    run_many(
        [
            (
                Q.UPSERT_RECIPE,
                {
                    "rid": rid,
                    "title": (recipe.get("title") or "Recipe")[:150],
                    "title_ru": None,
                    "steps": [str(s)[:1000] for s in (recipe.get("detailed_steps") or [])][:30],
                    "cook_time": int(recipe.get("cook_time_minutes") or 0) or None,
                    "servings": int(recipe.get("servings") or 0) or None,
                    "difficulty": recipe.get("difficulty") or "easy",
                    "kcal_per_serving": nutrition.get("calories"),
                    "source": source,
                    "owner_id": uid,
                    "short_description": (recipe.get("short_description") or "")[:300],
                    "fridge_life_days": _int_or_none(recipe.get("fridge_life_days")),
                },
            ),
            (Q.ADD_RECIPE_NEEDS, {"rid": rid, "needs": needs}),
            (Q.SET_RECIPE_MEALS, {"rid": rid, "meals": [m for m in (meals or recipe.get("meals") or []) if m in MEALS]}),
        ]
    )
    return rid


def _int_or_none(value):
    try:
        value = int(value)
    except (TypeError, ValueError):
        return None
    return value if value > 0 else None


def record_cook(uid, rid, stars=None, people=None, when=None):
    run(
        Q.RECORD_COOK,
        {
            "uid": uid, "rid": rid, "eid": uuid.uuid4().hex, "date": (when or today()).isoformat(),
            "stars": stars, "people": people or [],
        },
    )
    if stars:
        rate(uid, rid, stars)


def rate(uid, rid, stars):
    run(Q.RATE_RECIPE, {"uid": uid, "rid": rid, "stars": int(stars)})


def save(uid, rid):
    run(Q.SAVE_RECIPE, {"uid": uid, "rid": rid})


def unsave(uid, rid):
    run(Q.UNSAVE_RECIPE, {"uid": uid, "rid": rid})


def reject(uid, rid):
    run(Q.REJECT_RECIPE, {"uid": uid, "rid": rid})


def my_recipes(uid):
    return run(Q.MY_RECIPES, {"uid": uid})


def recipe_by_rid(uid, rid):
    rows = run(Q.RECIPE_BY_RID, {"uid": uid, "rid": rid})
    return rows[0] if rows and rows[0].get("rid") else None


def stats(uid=None):
    labels = run(Q.LABEL_COUNTS)
    out = {"labels": {r["label"]: r["count"] for r in labels}, "relationships": run(Q.REL_COUNT)[0]["count"]}
    if uid is not None:
        out["mine"] = run(Q.USER_GRAPH_SIZE, {"uid": uid})[0]
    return out


# ---------------------------------------------------------------- shopping
def unlock_suggestions(uid, pids, max_items=3, language="en"):
    """Buy 1-3 items to unlock the most recipes, never suggesting anything unsafe for the people."""
    forbidden = {f["ingredient"] for f in run(Q.FORBIDDEN_INGREDIENTS, {"uid": uid, "pids": pids})}
    forbidden |= {f["ingredient"] for f in run(Q.DIET_FORBIDDEN, {"uid": uid, "pids": pids})}
    rows = [r for r in run(Q.RECIPES_NEARLY_COOKABLE, {"uid": uid}) if not set(r["needs"]) & forbidden]
    candidates = sorted({m for r in rows for m in r["missing"]})
    chosen, unlocked, picks = [], set(), []
    for _ in range(max_items):
        best, best_gain = None, []
        for c in candidates:
            if c in chosen:
                continue
            have = set(chosen) | {c}
            gain = [r for r in rows if r["rid"] not in unlocked and set(r["missing"]) <= have]
            if len(gain) > len(best_gain) or (len(gain) == len(best_gain) and gain and best and c < best):
                best, best_gain = c, gain
        if not best_gain:
            # nothing unlocks alone yet: take the ingredient that appears in most 2-missing recipes
            counts = {}
            for r in rows:
                if r["rid"] in unlocked:
                    continue
                for m in r["missing"]:
                    if m not in chosen:
                        counts[m] = counts.get(m, 0) + 1
            if not counts or len(chosen) + 1 >= max_items:
                break
            best = max(sorted(counts), key=lambda k: counts[k])
            chosen.append(best)
            picks.append({"ingredient": best, "unlocks": []})
            continue
        chosen.append(best)
        unlocked |= {r["rid"] for r in best_gain}
        titles = [(r["title_ru"] if language == "ru" and r.get("title_ru") else r["title"]) for r in best_gain]
        picks.append({"ingredient": best, "unlocks": titles})
    if not unlocked:
        return {"items": [], "total_unlocked": 0}
    # Drop trailing picks that unlocked nothing; earlier ones may be needed together with later ones.
    while picks and not picks[-1]["unlocks"]:
        picks.pop()
    return {"items": picks, "total_unlocked": len(unlocked)}


# ---------------------------------------------------------------- use today
def use_today(user, language="en", count=2):
    """What expires today or tomorrow, plus 1-2 quick ideas from the graph (no AI call)."""
    ensure_user(user)
    ctx = build_context(user, [self_pid(user.id)], max_minutes=30)
    urgent = [p for p in ctx["kitchen"].products if p["days_left"] is not None and p["days_left"] <= 1]
    urgent.sort(key=lambda p: p["days_left"])
    ideas = []
    if urgent:
        urgent_ings = {p["ingredient"] for p in urgent if p["ingredient"]}
        ctx["expiring"] = [p for p in ctx["expiring"] if p["ingredient"] in urgent_ings] or ctx["expiring"]
        ideas = offline_recommendations(ctx, language=language, count=count)
    return {
        "items": [
            {"product_id": p["product_id"], "name": p["name"], "days_left": p["days_left"], "quantity": p["quantity"], "unit": p["unit"]}
            for p in urgent
        ],
        "ideas": ideas,
    }


# ---------------------------------------------------------------- servings
MAX_SERVINGS = 20


def scale_recipe(recipe, servings):
    """Scale ingredient amounts to ``servings`` from the recipe's original (base) amounts.

    Cooking time and nutrition per serving do not change. Base values are kept on the recipe so
    scaling 2 -> 5 -> 3 never accumulates rounding.
    """
    servings = max(1, min(MAX_SERVINGS, int(servings)))
    base_servings = int(recipe.get("base_servings") or recipe.get("servings") or 0) or 2
    recipe["base_servings"] = base_servings
    factor = servings / base_servings
    for item in recipe.get("ingredients", []):
        if item.get("base_amount_g") is None:
            item["base_amount_g"] = float(item.get("amount_g") or 0)
            item["base_amount"] = item.get("amount") or ""
        base = float(item["base_amount_g"] or 0)
        item["amount_g"] = round(base * factor, 1)
        item["amount"] = amount_text(item["amount_g"], item.get("piece_g")) if base else item.get("base_amount", "")
    recipe["servings"] = servings
    return recipe


def rescale(user, recipe, servings, pids):
    """Scale and re-check what is at home (no AI call). Keeps the graph fixes and status."""
    ensure_user(user)
    valid = {p["pid"] for p in list_people(user.id)}
    pids = [pid for pid in (pids or []) if pid in valid] or [self_pid(user.id)]
    ctx = build_context(user, pids)
    before = (recipe.get("graph") or {}).get("status")
    recipe = scale_recipe(recipe, servings)
    recipe, conflicts = validate_recipe(ctx, recipe)
    if not conflicts and before == "fixed":
        recipe["graph"]["status"] = "fixed"
    elif conflicts:
        finalize(ctx, recipe, conflicts)
    return recipe
