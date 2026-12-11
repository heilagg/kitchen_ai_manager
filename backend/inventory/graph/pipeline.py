"""Context -> AI -> Validation -> (repair) -> response. Falls back to the graph alone."""

import logging
import uuid

from django.conf import settings

from .. import ai
from . import service as S
from .matching import vocabulary

logger = logging.getLogger(__name__)


def generate(user, pids=None, max_minutes=None, wish="", language="en", count=4, min_minutes=None, meal=None,
             exclude=None, exclude_rids=None):
    """Exactly ``count`` recipes when possible: AI ideas + one graph classic, all inside the hard filters
    (time range, meal type), never repeating ``exclude`` (titles already shown in this series)."""
    S.ensure_user(user)
    people = S.list_people(user.id)
    valid = {p["pid"] for p in people}
    pids = [pid for pid in (pids or []) if pid in valid] or [S.self_pid(user.id)]

    ctx = S.build_context(user, pids, max_minutes=max_minutes, wish=wish, min_minutes=min_minutes, meal=meal, exclude=exclude)
    ctx["exclude_rids"] = list(exclude_rids or [])
    summary = S.context_summary(ctx)
    usage_total = []
    notice = ""
    mode = "ai"

    # One familiar recipe straight from the graph (same filters), next to the AI ideas.
    classic = S.offline_recommendations(ctx, language=language, count=1)
    recipes = []
    if settings.OPENAI_API_KEY and ctx["kitchen"].products:
        try:
            recipes = _ai_recipes(ctx, count - len(classic), [r["title"] for r in classic], language, usage_total)
        except Exception:
            logger.exception("AI recipe generation failed; using the graph only")
            recipes = []
            notice = "ai_failed"
    elif not settings.OPENAI_API_KEY:
        notice = "no_key"

    if not recipes:
        mode = "offline"
    recipes += classic
    if len(recipes) < count:
        # Graph fallback with the same filters, skipping everything already chosen.
        base_exclude = list(ctx["exclude"])
        ctx["exclude"] = base_exclude + [r["title"] for r in recipes]
        ctx["exclude_rids"] = list(exclude_rids or []) + [r["rid"] for r in recipes if r.get("rid")]
        recipes += S.offline_recommendations(ctx, language=language, count=count - len(recipes))
        ctx["exclude"] = base_exclude

    # Blocked recipes go last; otherwise keep the AI's order with the graph classic at the end.
    recipes.sort(key=lambda r: r["graph"]["status"] == "blocked")
    return {
        "mode": mode,
        "notice": notice,
        "context": summary,
        "people": [p for p in people if p["pid"] in pids],
        "recipes": recipes[:count],
        "requested": count,
        "fewer": len(recipes) < count,
        "filters": {"min_minutes": ctx.get("min_minutes"), "max_minutes": ctx["max_minutes"], "meal": ctx.get("meal")},
    }, [u for u in usage_total if u]


def _title_key(title):
    return " ".join((title or "").lower().split())


def _ai_recipes(ctx, want, also_exclude, language, usage_total):
    """Ask the AI for ``want`` recipes; drop any outside the time range or already shown; retry once."""
    if want <= 0:
        return []
    vocab = vocabulary()
    base_exclude = list(ctx["exclude"])
    ctx["exclude"] = base_exclude + list(also_exclude)
    text = S.context_text(ctx)
    ctx["exclude"] = base_exclude
    seen = [S.title_stems(t) for t in base_exclude + list(also_exclude)]
    lo, hi = ctx.get("min_minutes"), ctx["max_minutes"]
    main_meal = ctx.get("meal") in ("lunch", "dinner") or ctx.get("main_meal")

    def accept(raw, rejected):
        out = []
        for item in raw:
            stems = S.title_stems(item.get("title"))
            if any(S.similar_titles(stems, other) for other in seen):
                rejected.append(f"{item.get('title')} (already shown)")
                continue
            if main_meal and S.looks_like_breakfast(item.get("title")):
                rejected.append(f"{item.get('title')} (a breakfast dish, not lunch or dinner)")
                continue
            if not S.fits_time(item, lo, hi):
                rejected.append(f"{item.get('title')} ({item.get('cook_time_minutes')} min)")
                continue
            seen.append(stems)
            out.append(item)
        return out

    rejected = []
    raw, usage = ai.generate_recipes(text, vocab, language=language, count=want)
    usage_total.append(usage)
    chosen = accept(raw, rejected)[:want]
    if len(chosen) < want:
        span = S.time_range_text(lo, hi)
        retry_text = (
            text
            + "\nYOUR PREVIOUS ANSWER WAS REJECTED FOR: " + ("; ".join(rejected) or "too few recipes")
            + (f". Every recipe must take {span} in total, including preparation." if span else ".")
            + " Do not repeat: " + "; ".join([c["title"] for c in chosen] + base_exclude + list(also_exclude))
        )
        try:
            raw, usage = ai.generate_recipes(retry_text, vocab, language=language, count=want - len(chosen))
            usage_total.append(usage)
            chosen += accept(raw, [])[: want - len(chosen)]
        except Exception:
            logger.warning("AI retry failed; the graph fills the gap", exc_info=True)
    results = []
    for item in chosen:
        if ctx.get("meal"):
            item["meals"] = [ctx["meal"]]
        results.append(_check_ai_recipe(ctx, item, text, vocab, language, usage_total))
    return results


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
        fixed.update({"id": recipe["id"], "rid": None, "source": "ai", "meals": recipe.get("meals", [])})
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
