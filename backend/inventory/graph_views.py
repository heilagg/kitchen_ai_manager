"""API for graph-grounded recipes, cooking memory, people and graph stats."""

import functools
import logging
from decimal import Decimal, InvalidOperation

from django.db import transaction
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle

from .graph import GraphUnavailable
from .graph import pipeline
from .graph import planner
from .graph import service as S
from .models import AIUsageLog, Product, RecipeRecommendation
from .pricing import estimated_cost
from .serializers import ProductSerializer

logger = logging.getLogger(__name__)


class RecipeThrottle(UserRateThrottle):
    scope = "recipes"


def graph_errors(view):
    """Turn graph problems into clear JSON errors instead of a crashed page."""

    @functools.wraps(view)
    def wrapper(request, *args, **kwargs):
        try:
            return view(request, *args, **kwargs)
        except GraphUnavailable as exc:
            return Response({"detail": str(exc), "code": "graph_unavailable"}, status=503)
        except (ValueError, LookupError) as exc:
            return Response({"detail": str(exc)}, status=400)

    return wrapper


def _lang(value):
    return value if value in ("en", "ru") else "en"


def _int_or_none(value):
    try:
        value = int(value)
        return value if value > 0 else None
    except (TypeError, ValueError):
        return None


def _meal(value):
    return value if value in S.MEALS else None


def _time_range(data):
    """"20-40" -> (20, 40); "0-20" -> (None, 20). Falls back to min_minutes / max_minutes."""
    raw = str(data.get("time") or "").strip()
    if raw and "-" in raw:
        lo, _, hi = raw.partition("-")
        lo, hi = _int_or_none(lo), _int_or_none(hi)
        if hi and lo and lo > hi:
            raise ValueError("Invalid time range.")
        return lo, hi
    return _int_or_none(data.get("min_minutes")), _int_or_none(data.get("max_minutes"))


def _log_usage(user, feature, usages):
    for usage in usages:
        AIUsageLog.objects.create(
            user=user,
            feature_name=feature,
            input_tokens=usage["input_tokens"],
            output_tokens=usage["output_tokens"],
            total_tokens=usage["total_tokens"],
            estimated_cost=estimated_cost(usage["input_tokens"], usage["output_tokens"]),
        )


# ------------------------------------------------------------------ recipes
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([RecipeThrottle])
@graph_errors
def generate_view(request):
    """Graph-grounded recipe suggestions (4 by default).

    POST {people: [pid], time: "0-20"|"20-40"|"40-60"|"60-120"|"", meal: "breakfast"|"lunch"|"dinner"|"",
          exclude: ["title already shown", ...], wish: "...", lang: "en"|"ru"}
    (max_minutes / min_minutes are still accepted.)
    GET  ?lang=en  (defaults: cooking for me only)
    """
    data = request.data if request.method == "POST" else request.query_params
    people = data.get("people") or []
    if isinstance(people, str):
        people = [p for p in people.split(",") if p]
    min_minutes, max_minutes = _time_range(data)
    exclude = data.get("exclude") or []
    if not isinstance(exclude, list):
        exclude = []
    result, usages = pipeline.generate(
        request.user,
        pids=people,
        min_minutes=min_minutes,
        max_minutes=max_minutes,
        meal=_meal(data.get("meal")),
        exclude=[str(t) for t in exclude][:60],
        wish=str(data.get("wish") or ""),
        language=_lang(data.get("lang")),
    )
    _log_usage(request.user, "recipe_recommendation", usages)
    for recipe in result["recipes"]:
        RecipeRecommendation.objects.create(
            user=request.user,
            recipe_title=(recipe.get("title") or "Recipe")[:150],
            used_expiring_products_count=len(recipe["graph"]["used_expiring"]),
        )
    return Response(result)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([RecipeThrottle])
@graph_errors
def plan_view(request):
    """Meal plan. {people, days: 1-5, meals: ["breakfast"|"lunch"|"dinner"], mode: "daily"|"batch",
    exclude: [titles of earlier plans], lang} -> dishes with portions, the day grid and one shopping list.
    With {replace: index, dishes: [...current plan dishes]} only that dish is swapped."""
    data = request.data
    exclude = data.get("exclude") if isinstance(data.get("exclude"), list) else []
    common = dict(
        pids=data.get("people") or [],
        days=data.get("days") or 3,
        meals=data.get("meals") if isinstance(data.get("meals"), list) else None,
        mode=data.get("mode") or "daily",
        exclude=[str(t)[:150] for t in exclude][:80],
        language=_lang(data.get("lang")),
    )
    if data.get("replace") is not None:
        index = data.get("replace")
        if not isinstance(index, int):
            raise ValueError("replace must be a dish index.")
        result, usages = planner.replace(request.user, data.get("dishes"), index, **common)
    else:
        result, usages = planner.plan(request.user, **common)
    _log_usage(request.user, "meal_plan", usages)
    return Response(result)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@graph_errors
def scale_view(request):
    """{recipe, servings: 1-20, people} -> the recipe with scaled amounts and fresh at-home statuses."""
    recipe = request.data.get("recipe")
    if not isinstance(recipe, dict) or not isinstance(recipe.get("ingredients"), list):
        raise ValueError("recipe is required.")
    servings = _int_or_none(request.data.get("servings"))
    if not servings or servings > S.MAX_SERVINGS:
        raise ValueError(f"servings must be 1-{S.MAX_SERVINGS}.")
    return Response(S.rescale(request.user, recipe, servings, request.data.get("people") or []))


def _owned_rid(user, rid):
    if not rid or not S.recipe_by_rid(user.id, rid):
        raise LookupError("Recipe not found.")
    return rid


def _remember(user, recipe):
    """Return a rid for a recipe from the client (seed, own, or a new AI one)."""
    if not isinstance(recipe, dict):
        raise ValueError("recipe is required.")
    rid = recipe.get("rid") or ""
    if rid and S.recipe_by_rid(user.id, rid):
        return rid
    recipe = {**recipe, "rid": None}
    return S.upsert_user_recipe(user.id, recipe, source=recipe.get("source") if recipe.get("source") in ("ai", "user") else "ai")


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@graph_errors
def cook_view(request):
    """"I cooked this": deduct products in Django, remember the cooking in the graph.

    {recipe: {...}, deductions: [{product_id, amount}], stars: 1-5|null, people: [names]}
    """
    S.ensure_user(request.user)
    deductions = request.data.get("deductions") or []
    stars = _int_or_none(request.data.get("stars"))
    if stars is not None and stars > 5:
        raise ValueError("stars must be 1-5.")

    updated = []
    with transaction.atomic():
        for item in deductions:
            try:
                product = Product.objects.select_for_update().get(id=item.get("product_id"), user=request.user)
            except Product.DoesNotExist:
                continue
            raw = item.get("amount")
            if raw in (None, ""):
                continue  # products without an amount are not deducted
            try:
                amount = Decimal(str(raw))
            except InvalidOperation:
                raise ValueError("Invalid amount.")
            if amount <= 0 or product.quantity is None:
                continue
            product.quantity = max(Decimal("0"), product.quantity - amount)
            if product.quantity == 0:
                product.status = "used"
            product.save()
            updated.append(product)

    rid = _remember(request.user, request.data.get("recipe"))
    people = [str(p)[:60] for p in (request.data.get("people") or [])][:10]
    S.record_cook(request.user.id, rid, stars=stars, people=people)
    title = str((request.data.get("recipe") or {}).get("title", ""))[:150]
    last = RecipeRecommendation.objects.filter(user=request.user, recipe_title=title).order_by("-created_at").first()
    if last:
        last.was_selected = True
        last.save(update_fields=["was_selected"])
    return Response({"rid": rid, "updated_products": ProductSerializer(updated, many=True).data})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@graph_errors
def save_view(request):
    S.ensure_user(request.user)
    rid = _remember(request.user, request.data.get("recipe"))
    S.save(request.user.id, rid)
    return Response({"rid": rid, "saved": True})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@graph_errors
def unsave_view(request):
    rid = _owned_rid(request.user, request.data.get("rid"))
    S.unsave(request.user.id, rid)
    return Response({"rid": rid, "saved": False})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@graph_errors
def reject_view(request):
    S.ensure_user(request.user)
    rid = _remember(request.user, request.data.get("recipe"))
    S.reject(request.user.id, rid)
    return Response({"rid": rid, "rejected": True})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@graph_errors
def rate_view(request):
    stars = _int_or_none(request.data.get("stars"))
    if not stars or stars > 5:
        raise ValueError("stars must be 1-5.")
    rid = _owned_rid(request.user, request.data.get("rid"))
    S.rate(request.user.id, rid, stars)
    return Response({"rid": rid, "stars": stars})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@graph_errors
def my_recipes_view(request):
    S.ensure_user(request.user)
    return Response(S.my_recipes(request.user.id))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@graph_errors
def repeat_view(request):
    """Cook a remembered recipe again: re-check it against today's kitchen."""
    rid = request.data.get("rid")
    row = S.recipe_by_rid(request.user.id, rid) if rid else None
    if not row:
        raise LookupError("Recipe not found.")
    recipe = pipeline.recheck(request.user, row, pids=request.data.get("people") or [], language=_lang(request.data.get("lang")))
    return Response(recipe)


# ------------------------------------------------------------------ people
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@graph_errors
def people_view(request):
    S.ensure_user(request.user)
    if request.method == "GET":
        return Response(S.list_people(request.user.id))
    person, unmatched = S.save_person(request.user.id, request.data)
    return Response({"person": person, "unmatched": unmatched}, status=201)


@api_view(["PUT", "DELETE"])
@permission_classes([IsAuthenticated])
@graph_errors
def person_view(request, pid):
    S.ensure_user(request.user)
    if not pid.startswith(f"u{request.user.id}:"):
        return Response({"detail": "Not found."}, status=404)
    if request.method == "DELETE":
        S.delete_person(request.user.id, pid)
        return Response(status=204)
    person, unmatched = S.save_person(request.user.id, request.data, pid=pid)
    return Response({"person": person, "unmatched": unmatched})


# ------------------------------------------------------------------ graph
@api_view(["GET"])
@permission_classes([IsAuthenticated])
@graph_errors
def vocab_view(request):
    return Response(S.vocab())


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@graph_errors
def graph_stats_view(request):
    S.ensure_user(request.user)
    return Response(S.stats(request.user.id))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@graph_errors
def use_today_view(request):
    return Response(S.use_today(request.user, language=_lang(request.query_params.get("lang"))))
