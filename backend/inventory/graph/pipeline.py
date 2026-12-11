"""Context -> AI -> Validation -> (repair) -> response. Falls back to the graph alone."""

import logging
import uuid

from django.conf import settings

from .. import ai
from . import service as S
from .matching import vocabulary

logger = logging.getLogger(__name__)


def generate(user, pids=None, max_minutes=None, wish="", language="en", count=3):
    S.ensure_user(user)
    people = S.list_people(user.id)
    valid = {p["pid"] for p in people}
    pids = [pid for pid in (pids or []) if pid in valid] or [S.self_pid(user.id)]

    ctx = S.build_context(user, pids, max_minutes=max_minutes, wish=wish)
    summary = S.context_summary(ctx)
    usage_total = []
    notice = ""
    mode = "ai"

    recipes = []
    if settings.OPENAI_API_KEY and ctx["kitchen"].products:
        try:
            text = S.context_text(ctx)
            vocab = vocabulary()
            raw, usage = ai.generate_recipes(text, vocab, language=language, count=count)
            usage_total.append(usage)
            for item in raw:
                recipes.append(_check_ai_recipe(ctx, item, text, vocab, language, usage_total))
        except Exception:
            logger.exception("AI recipe generation failed; using the graph only")
            recipes = []
            notice = "ai_failed"
    elif not settings.OPENAI_API_KEY:
        notice = "no_key"

    if not recipes:
        mode = "offline"
        recipes = S.offline_recommendations(ctx, language=language, count=count)
    else:
        # Add one familiar recipe straight from the graph next to the AI ideas.
        ai_titles = {r.get("title", "").lower() for r in recipes}
        for extra in S.offline_recommendations(ctx, language=language, count=2):
            if extra["title"].lower() not in ai_titles:
                recipes.append(extra)
                break

    # Blocked recipes go last; otherwise keep the AI's order with the graph classic at the end.
    recipes.sort(key=lambda r: r["graph"]["status"] == "blocked")
    return {
        "mode": mode,
        "notice": notice,
        "context": summary,
        "people": [p for p in people if p["pid"] in pids],
        "recipes": recipes,
    }, [u for u in usage_total if u]


def _check_ai_recipe(ctx, recipe, context_text, vocab, language, usage_total):
    recipe["id"] = f"ai:{uuid.uuid4().hex[:10]}"
    recipe["rid"] = None
    recipe["source"] = "ai"
    recipe, conflicts = S.validate_recipe(ctx, recipe)
    if not conflicts:
        return recipe

    # 1) one repair round with the AI, explaining the graph path
    try:
        fixed, usage = ai.repair_recipe(recipe, S.conflict_explanation(conflicts), context_text, vocab, language)
        usage_total.append(usage)
        fixed.update({"id": recipe["id"], "rid": None, "source": "ai"})
        fixed, still = S.validate_recipe(ctx, fixed)
        if not still:
            return S.finalize(ctx, fixed, still, repaired_by="ai", original_conflicts=conflicts)
        recipe, conflicts = fixed, still
    except Exception:
        logger.warning("AI repair failed; trying graph substitution", exc_info=True)

    # 2) deterministic substitution through SUBSTITUTE_FOR
    ok, fixes = S.apply_substitutions(recipe, conflicts)
    if ok:
        recipe, still = S.validate_recipe(ctx, recipe)
        recipe["graph"]["fixes"] = fixes
        return S.finalize(ctx, recipe, still, original_conflicts=conflicts)

    # 3) blocked with a clear reason
    return S.finalize(ctx, recipe, conflicts)


def recheck(user, recipe_row, pids=None, language="en"):
    """Re-validate a remembered recipe against what is at home now ("cook again")."""
    S.ensure_user(user)
    valid = {p["pid"] for p in S.list_people(user.id)}
    pids = [pid for pid in (pids or []) if pid in valid] or [S.self_pid(user.id)]
    ctx = S.build_context(user, pids)
    recipe = S._recipe_from_graph(recipe_row, ctx["kitchen"], language)
    recipe, conflicts = S.validate_recipe(ctx, recipe)
    if conflicts:
        ok, fixes = S.apply_substitutions(recipe, conflicts)
        if ok:
            recipe, still = S.validate_recipe(ctx, recipe)
            recipe["graph"]["fixes"] = fixes
            recipe["rid"] = None
            return S.finalize(ctx, recipe, still, original_conflicts=conflicts)
        return S.finalize(ctx, recipe, conflicts)
    return recipe
