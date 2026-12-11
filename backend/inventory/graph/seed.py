"""Load the shared knowledge layer into the store (idempotent)."""

from . import queries as Q
from .knowledge import ALLERGENS, DIETS, INGREDIENTS, MEAL_TYPES, PAIRS, RECIPES, SUBSTITUTES, diet_violations
from .matching import reload_index
from .store import run, run_many


def seed_knowledge():
    names = {i["name"] for i in INGREDIENTS}
    problems = [f"substitute {s['alt']} > {s['original']}" for s in SUBSTITUTES if {s["alt"], s["original"]} - names]
    problems += [f"pair {a}/{b}" for a, b in PAIRS if {a, b} - names]
    for r in RECIPES:
        problems += [f"recipe {r['rid']}: {n['name']}" for n in r["needs"] if n["name"] not in names]
    if problems:
        raise ValueError("Unknown ingredients in seed data: " + ", ".join(problems))

    for statement in Q.SCHEMA:
        run(statement)
    run_many(
        [
            (Q.SEED_ALLERGENS, {"rows": [{"name": k, "keywords": v} for k, v in ALLERGENS.items()]}),
            (Q.SEED_DIETS, {"names": DIETS}),
            (Q.SEED_INGREDIENTS, {"rows": INGREDIENTS}),
            (Q.SEED_VIOLATES, {"rows": [{"name": i["name"], "diet": d} for i in INGREDIENTS for d in diet_violations(i)]}),
            (Q.SEED_SUBSTITUTES, {"rows": SUBSTITUTES}),
            (Q.SEED_PAIRS, {"rows": [{"a": a, "b": b} for a, b in PAIRS]}),
            (Q.SEED_MEAL_TYPES, {"names": MEAL_TYPES}),
        ]
    )
    for r in RECIPES:
        run_many(
            [
                (
                    Q.UPSERT_RECIPE,
                    {
                        "rid": r["rid"], "title": r["title"], "title_ru": r["title_ru"], "steps": r["steps"],
                        "cook_time": r["cook_time"], "servings": r["servings"], "difficulty": r["difficulty"],
                        "kcal_per_serving": r["kcal_per_serving"], "source": "seed", "owner_id": None,
                        "short_description": "", "fridge_life_days": r["fridge_life_days"],
                    },
                ),
                (Q.ADD_RECIPE_NEEDS, {"rid": r["rid"], "needs": [{**n, "label": n["name"]} for n in r["needs"]]}),
                (Q.SET_RECIPE_MEALS, {"rid": r["rid"], "meals": r["meals"]}),
            ]
        )
    reload_index()
    return {
        "ingredients": len(INGREDIENTS),
        "allergens": len(ALLERGENS),
        "diets": len(DIETS),
        "substitutes": len(SUBSTITUTES),
        "pairs": len(PAIRS),
        "recipes": len(RECIPES),
        "meal_types": len(MEAL_TYPES),
    }
