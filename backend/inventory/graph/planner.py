"""Meal planner: N days x the chosen meals, cooking every day or batch cooking.

The plan is built day by day against a simulated stock of what is at home:

* a product is only used on days before it expires (Day 1 = today), the soonest-expiring
  products are pushed to the earliest days, and two dishes never take more of a product
  than there is (the rest goes to the shopping list);
* in batch mode one cooking covers several meals; a dish is never planned for a meal later
  than ``cook_day + fridge_life_days``;
* every dish goes through the same graph check as normal suggestions (allergies, diets,
  dislikes, meal type), AI ideas included.
"""

import copy
import logging
from concurrent.futures import ThreadPoolExecutor

from django.conf import settings

from . import pipeline as P
from . import service as S

logger = logging.getLogger(__name__)

MEAL_ORDER = ["breakfast", "lunch", "dinner"]
MODES = ("daily", "batch")
MAX_COVERS = 4  # one cooking covers at most 4 meals
DEFAULT_FRIDGE_DAYS = 1

PLAN_RULES = {
    "breakfast": S.MEAL_RULES["breakfast"],
    "main": (
        "LUNCH AND DINNER: filling main dishes good for lunch or dinner (soups, meat / fish / chicken with "
        "a side, plov, pasta, stews, casseroles). No porridges, pancakes or sweet breakfast dishes."
    ),
}
MODE_RULES = {
    "daily": "Cooking every day: different dishes, the products that expire first go into the first days.",
    "batch": (
        "Batch cooking: each dish is cooked once and eaten over 2-3 meals, so prefer dishes that keep "
        "well in the fridge and reheat well (soups, stews, plov, casseroles). Set fridge_life_days honestly."
    ),
}


def group_of(meal):
    return "breakfast" if meal == "breakfast" else "main"


# Sanity caps for the AI's fridge_life_days (cooked dish in the fridge), by the kind of dish.
_FRIDGE_CAPS = [
    (1, ("omelet", "omelette", "scrambl", "fried egg", "sunny", "омлет", "яичниц", "глазун", "болтун",
         "salad", "салат", "pancake", "блин", "оладь", "toast", "тост", "sandwich", "бутерброд", "сэндвич")),
    (2, ("fish", "salmon", "cod", "shrimp", "рыб", "лосос", "сёмг", "семг", "треск", "кревет")),
]


def _fridge_days(recipe):
    try:
        days = int(recipe.get("fridge_life_days") or 0)
    except (TypeError, ValueError):
        days = 0
    days = max(0, days) if days else DEFAULT_FRIDGE_DAYS
    if recipe.get("source") == "ai":
        title = (recipe.get("title") or "").lower()
        days = min(days, 3)
        for cap, words in _FRIDGE_CAPS:
            if any(w in title for w in words):
                days = min(days, cap)
                break
    return days


# ---------------------------------------------------------------- stock simulation
class Stock:
    """What is at home, as the planned dishes take from it day by day."""

    def __init__(self, kitchen):
        self.kitchen = kitchen
        self.lots = {ing: [dict(p) for p in items] for ing, items in kitchen.by_ingredient.items()}
        self.by_id = {p["product_id"]: p for lots in self.lots.values() for p in lots}

    @staticmethod
    def usable(product, day):
        """Still good on ``day`` (1 = today) and not used up."""
        fresh = product["days_left"] is None or product["days_left"] >= day - 1
        return fresh and (product["grams"] is None or product["grams"] > 0.5)

    def view(self, day):
        """A Kitchen-like object with only what can be used on ``day``."""
        view = copy.copy(self.kitchen)
        view.by_ingredient = {}
        for ing, lots in self.lots.items():
            usable = [p for p in lots if self.usable(p, day)]
            if usable:
                view.by_ingredient[ing] = usable
        view.products = [p for lots in view.by_ingredient.values() for p in lots]
        return view

    def consume(self, recipe):
        """Take exactly what the dish's deduction plan takes (in grams)."""
        for item in recipe.get("ingredients", []):
            for d in item.get("deduct") or []:
                lot = self.by_id.get(d.get("product_id"))
                if lot is None or lot["grams"] is None or d.get("amount") is None:
                    continue
                grams = S.to_grams(d["amount"], lot["unit"], lot["piece_g"]) or 0
                lot["grams"] = max(0.0, lot["grams"] - grams)


def _score(candidate, view, day, servings, ctx):
    """Cheap ranking before the real graph check: what is at home, what must be used now."""
    base = int(candidate.get("base_servings") or candidate.get("servings") or 2) or 2
    factor = servings / base
    required = [i for i in candidate["ingredients"] if i.get("graph_name") and not i.get("optional")]
    if not required:
        return -99
    have, urgent, missing = 0.0, 0, 0
    for item in required:
        g = item["graph_name"]
        if g in view.staples:
            have += 1
            continue
        lots = view.by_ingredient.get(g)
        need = float(item.get("base_amount_g", item.get("amount_g")) or 0) * factor
        if not lots:
            missing += 1
            continue
        known = [p["grams"] for p in lots if p["grams"] is not None]
        total = float("inf") if len(known) < len(lots) else sum(known)
        have += 1 if not need else min(1.0, total / need)
        # expires on this day or the next one: cook it now, not later
        if any(p["days_left"] is not None and p["days_left"] <= day for p in lots):
            urgent += 1
    score = have / len(required) * 10 + urgent * 5 - missing * 1.5
    if candidate.get("source") == "ai":
        score += 3
    if candidate.get("rid") and candidate["rid"] in {r["rid"] for r in ctx["recent"]}:
        score -= 6
    if candidate.get("rid") and candidate["rid"] in {r["rid"] for r in ctx["liked"]}:
        score += 2
    return score


# ---------------------------------------------------------------- candidates
def _graph_pool(ctx, meals, language):
    """Graph recipes for the chosen meals, checked once against everyone at the table."""
    pool = []
    for row in S.candidate_rows({**ctx, "meal": None}):
        if not set(row.get("meals") or []) & set(meals):
            continue
        recipe = S._recipe_from_graph(row, ctx["kitchen"], language)
        recipe, conflicts = S.validate_recipe(ctx, recipe)
        if conflicts:
            ok, fixes = S.apply_substitutions(recipe, conflicts)
            if not ok:
                continue
            recipe, still = S.validate_recipe(ctx, recipe)
            if still:
                continue
            recipe["graph"]["fixes"] = fixes
            S.finalize(ctx, recipe, still, original_conflicts=conflicts)
            recipe["rid"] = None
            recipe["id"] = f"fix:{row['rid']}"
        pool.append(recipe)
    return pool


def _ai_pool(ctx, groups, mode, days, language, usage_total):
    """A few AI ideas per meal group (in parallel), with the plan rules as hard requirements."""
    if not settings.OPENAI_API_KEY or not ctx["kitchen"].products:
        return [], ""
    jobs = []
    for group, (meals, want) in groups.items():
        sub = dict(ctx)
        sub["meal"] = None
        sub["main_meal"] = group == "main"
        sub["exclude"] = list(ctx["exclude"])
        sub["wish"] = f"A {days}-day meal plan. {PLAN_RULES[group]} {MODE_RULES[mode]}"
        jobs.append((group, meals, want, sub))

    def run(job):
        group, meals, want, sub = job
        usage = []
        recipes = P._ai_recipes(sub, want, [], language, usage)
        for r in recipes:
            r["meals"] = list(meals)
        return recipes, usage

    pool, notice = [], ""
    with ThreadPoolExecutor(max_workers=len(jobs) or 1) as executor:
        futures = [executor.submit(run, job) for job in jobs]
        for future in futures:
            try:
                recipes, usage = future.result()
                pool += [r for r in recipes if r["graph"]["status"] != "blocked"]
                usage_total += usage
            except Exception:
                logger.exception("AI plan ideas failed; the graph fills the plan")
                notice = "ai_failed"
    return pool, notice


# ---------------------------------------------------------------- building
def _place(ctx, stock, candidate, cook_day, covers, people_n):
    """Scale the candidate for its meals, check it against the stock of that day, take the products."""
    servings = max(1, min(S.MAX_SERVINGS, people_n * len(covers)))
    recipe = copy.deepcopy(candidate)
    status, fixes = recipe["graph"]["status"], recipe["graph"].get("fixes", [])
    S.scale_recipe(recipe, servings)
    recipe, conflicts = S.validate_recipe({**ctx, "kitchen": stock.view(cook_day)}, recipe)
    if conflicts:
        return None
    if status == "fixed":
        recipe["graph"]["status"] = "fixed"
    recipe["graph"]["fixes"] = fixes
    stock.consume(recipe)
    fridge = _fridge_days(recipe)
    recipe["fridge_life_days"] = fridge
    recipe["plan"] = {
        "cook_day": cook_day,
        "covers": [{"day": d, "meal": m} for d, m in covers],
        "servings": servings,
        "keeps_until": cook_day + fridge,
        "fridge_life_days": fridge,
    }
    return recipe


def _pattern(unassigned, s0, mode, meals_in_group):
    """The meals one cooking on s0's day may cover (before the fridge-life limit)."""
    if mode == "daily":
        return [s0]
    group = group_of(s0[1])
    order = [m for m in MEAL_ORDER if m in meals_in_group]
    m = len(order)
    lane = order.index(s0[1]) % m
    # Diagonal lanes: with lunch + dinner, dish A is lunch 1, dinner 2, lunch 3 and dish B the opposite,
    # so the same day never has the same dish twice.
    return [
        s for s in unassigned
        if group_of(s[1]) == group and s[0] >= s0[0] and (s[0] - s0[0] + order.index(s[1])) % m == lane
    ][:MAX_COVERS]


def _covers_for(candidate, pattern, cook_day, people_n):
    fridge = _fridge_days(candidate)
    covers = [s for s in pattern if s[0] <= cook_day + fridge]
    return covers[: max(1, S.MAX_SERVINGS // max(1, people_n))]


def _eligible(candidate, covers, used):
    """Suits every meal it covers and is not (nearly) the same dish as one already in the plan."""
    if not {m for _, m in covers} <= set(candidate.get("meals") or []):
        return False
    stems = S.title_stems(candidate["title"])
    return not any(S.similar_titles(stems, other) for other in used)


def _choose(ctx, stock, pool, used, s0, pattern, people_n):
    """Best candidate for a cooking on s0's day (meal fits, keeps long enough, uses what must go)."""
    cook_day = s0[0]
    view = stock.view(cook_day)
    ranked = []
    for candidate in pool:
        covers = _covers_for(candidate, pattern, cook_day, people_n)
        if s0 not in covers or not _eligible(candidate, covers, used):
            continue
        score = _score(candidate, view, cook_day, people_n * len(covers), ctx) + len(covers) * 0.5
        ranked.append((score, candidate, covers))
    ranked.sort(key=lambda x: -x[0])
    for _score_value, candidate, covers in ranked:
        placed = _place(ctx, stock, candidate, cook_day, covers, people_n)
        if placed:
            return placed
    return None


def build(ctx, pool, days, meals, mode, people_n):
    slots = [(d, m) for d in range(1, days + 1) for m in MEAL_ORDER if m in meals]
    unassigned = list(slots)
    stock = Stock(ctx["kitchen"])
    used = [S.title_stems(t) for t in ctx["exclude"]]
    dishes, empty = [], []
    while unassigned:
        s0 = unassigned[0]
        in_group = [m for m in meals if group_of(m) == group_of(s0[1])]
        pattern = _pattern(unassigned, s0, mode, in_group)
        recipe = _choose(ctx, stock, pool, used, s0, pattern, people_n)
        if recipe is None:
            empty.append(s0)
            unassigned.remove(s0)
            continue
        used.append(S.title_stems(recipe["title"]))
        for cover in recipe["plan"]["covers"]:
            unassigned.remove((cover["day"], cover["meal"]))
        dishes.append(recipe)
    return dishes, empty


def rebuild(ctx, dishes, people_n):
    """Re-run the stock simulation over fixed dishes (after a replacement)."""
    stock = Stock(ctx["kitchen"])
    out = []
    for recipe in sorted(dishes, key=lambda r: r["plan"]["cook_day"]):
        covers = [(c["day"], c["meal"]) for c in recipe["plan"]["covers"]]
        placed = _place(ctx, stock, recipe, recipe["plan"]["cook_day"], covers, people_n)
        out.append(placed or recipe)
    return out


# ---------------------------------------------------------------- output
def shopping_list(dishes, kitchen=None, language="en"):
    """One combined list: what the scaled dishes need beyond what the stock gave them."""
    shopping = {}
    known = kitchen.ingredients if kitchen is not None else {}
    for recipe in dishes:
        for item in recipe["ingredients"]:
            if item.get("availability") not in ("buy", "low") or item.get("optional"):
                continue
            need = float(item.get("amount_g") or 0)
            if item.get("availability") == "low" and item.get("have_g") is not None:
                need = max(0.0, need - float(item["have_g"]))
                if need < max(20.0, 0.15 * float(item.get("amount_g") or 0)):
                    continue  # nearly enough at home: not worth a trip to the shop
            if not need and not item.get("graph_name"):
                continue  # "spices to taste": nothing to buy
            key = item.get("graph_name") or item.get("name")
            info = known.get(item.get("graph_name") or "") or {}
            name = item.get("name") or key
            if info:  # the ingredient's own name in the user's language, not whatever the recipe called it
                name = S.ru_name(key, info.get("synonyms")) if language == "ru" else key
            entry = shopping.setdefault(
                key,
                {"name": name[:1].upper() + name[1:], "ingredient": item.get("graph_name"), "amount_g": 0.0,
                 "piece_g": info.get("piece_g"), "for": []},
            )
            entry["amount_g"] = round(entry["amount_g"] + need, 1)
            if recipe["title"] not in entry["for"]:
                entry["for"].append(recipe["title"])
    return sorted(shopping.values(), key=lambda e: (e["name"] or "").lower())


def day_grid(dishes, days, meals):
    by_slot = {}
    for index, recipe in enumerate(dishes):
        for cover in recipe["plan"]["covers"]:
            by_slot[(cover["day"], cover["meal"])] = (index, recipe)
    grid = []
    for day in range(1, days + 1):
        row = []
        for meal in [m for m in MEAL_ORDER if m in meals]:
            hit = by_slot.get((day, meal))
            row.append(
                {
                    "meal": meal,
                    "dish": hit[0] if hit else None,
                    "title": hit[1]["title"] if hit else None,
                    "cook_now": bool(hit and hit[1]["plan"]["cook_day"] == day),
                }
            )
        grid.append({"day": day, "meals": row})
    return grid


def _result(ctx, dishes, empty, settings_used, mode_used, notice, summary, language="en"):
    dishes = sorted(dishes, key=lambda r: (r["plan"]["cook_day"], MEAL_ORDER.index(r["plan"]["covers"][0]["meal"])))
    for index, recipe in enumerate(dishes):
        recipe["plan"]["index"] = index
    return {
        "mode": mode_used,
        "notice": notice,
        "context": summary,
        "settings": settings_used,
        "dishes": dishes,
        "days": day_grid(dishes, settings_used["days"], settings_used["meals"]),
        "empty": [{"day": d, "meal": m} for d, m in empty],
        "shopping": shopping_list(dishes, ctx["kitchen"], language),
    }


def _setup(user, pids, exclude):
    S.ensure_user(user)
    people = S.list_people(user.id)
    valid = {p["pid"] for p in people}
    pids = [pid for pid in (pids or []) if pid in valid] or [S.self_pid(user.id)]
    ctx = S.build_context(user, pids, exclude=exclude)
    return ctx, pids


def clean_settings(days=3, meals=None, mode="daily"):
    meals = [m for m in MEAL_ORDER if m in (meals or [])] or ["lunch", "dinner"]
    try:
        days = int(days or 3)
    except (TypeError, ValueError):
        days = 3
    return {"days": max(1, min(5, days)), "meals": meals, "mode": mode if mode in MODES else "daily"}


def plan(user, pids=None, days=3, meals=None, mode="daily", exclude=None, language="en"):
    cfg = clean_settings(days, meals, mode)
    ctx, pids = _setup(user, pids, exclude)
    people_n = len(pids)
    groups = {}
    for group in ("breakfast", "main"):
        in_group = [m for m in cfg["meals"] if group_of(m) == group]
        if not in_group:
            continue
        slots = cfg["days"] * len(in_group)
        want = min(4, slots if cfg["mode"] == "daily" else len(in_group) + 1)
        groups[group] = (in_group, want)
    usage_total = []
    ai_pool, notice = _ai_pool(ctx, groups, cfg["mode"], cfg["days"], language, usage_total)
    if not settings.OPENAI_API_KEY:
        notice = "no_key"
    pool = ai_pool + _graph_pool(ctx, cfg["meals"], language)
    dishes, empty = build(ctx, pool, cfg["days"], cfg["meals"], cfg["mode"], people_n)
    mode_used = "ai" if any(d.get("source") == "ai" for d in dishes) else "offline"
    return _result(ctx, dishes, empty, {**cfg, "people": pids}, mode_used, notice, S.context_summary(ctx), language), [u for u in usage_total if u]


def replace(user, dishes, index, pids=None, days=3, meals=None, mode="daily", exclude=None, language="en"):
    """Swap one dish for another that fits the same meals and keeps long enough; re-run the stock."""
    cfg = clean_settings(days, meals, mode)
    if not isinstance(dishes, list) or not 0 <= index < len(dishes):
        raise ValueError("Unknown dish.")
    current = [d for d in dishes if isinstance(d, dict) and isinstance(d.get("plan"), dict) and d.get("ingredients")]
    if len(current) != len(dishes):
        raise ValueError("Invalid plan.")
    titles = [d.get("title") for d in current]
    ctx, pids = _setup(user, pids, list(exclude or []) + titles)
    people_n = len(pids)
    target = current[index]
    covers = [(int(c["day"]), c["meal"]) for c in target["plan"]["covers"] if c.get("meal") in MEAL_ORDER]
    cook_day = int(target["plan"]["cook_day"])
    if not covers:
        raise ValueError("Invalid plan.")
    in_group = sorted({m for _, m in covers}, key=MEAL_ORDER.index)
    usage_total = []
    ai_pool, notice = _ai_pool(ctx, {group_of(in_group[0]): (in_group, 2)}, cfg["mode"], cfg["days"], language, usage_total)
    pool = ai_pool + _graph_pool(ctx, in_group, language)

    # Simulate the stock up to the replaced dish's day with the other dishes, then pick.
    others = [d for i, d in enumerate(current) if i != index]
    stock = Stock(ctx["kitchen"])
    for other in sorted(others, key=lambda r: r["plan"]["cook_day"]):
        if int(other["plan"]["cook_day"]) <= cook_day:
            _place(ctx, stock, other, int(other["plan"]["cook_day"]), [(c["day"], c["meal"]) for c in other["plan"]["covers"]], people_n)
    used = [S.title_stems(t) for t in ctx["exclude"]]
    choice = None
    view_ranked = []
    for candidate in pool:
        # it must keep in the fridge for every meal it covers, and suit every one of them
        if cook_day + _fridge_days(candidate) < max(d for d, _ in covers) or not _eligible(candidate, covers, used):
            continue
        view_ranked.append((_score(candidate, stock.view(cook_day), cook_day, people_n * len(covers), ctx), candidate))
    view_ranked.sort(key=lambda x: -x[0])
    for _s, candidate in view_ranked:
        trial = _place(ctx, Stock(ctx["kitchen"]), candidate, cook_day, covers, people_n)
        if trial:
            choice = trial
            break
    if choice is None:
        raise LookupError("No other dish fits these meals. Try a new plan.")
    new_dishes = rebuild(ctx, others + [choice], people_n)
    mode_used = "ai" if any(d.get("source") == "ai" for d in new_dishes) else "offline"
    if not settings.OPENAI_API_KEY:
        notice = "no_key"
    return _result(ctx, new_dishes, [], {**cfg, "people": pids}, mode_used, notice, S.context_summary(ctx), language), [u for u in usage_total if u]
