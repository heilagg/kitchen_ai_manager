"""Shopping list: add missing ingredients, buy-to-unlock suggestions, bought -> inventory."""

import logging
import math
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.db import transaction
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .graph import service as S
from .graph_views import graph_errors
from .models import Product, ShoppingItem
from .serializers import ProductSerializer
from .ai import estimate_expiration_date
from .quick_add import enrich, parse_text_ai, parse_text_rules
from .views import _log_ai, estimate_missing_expiration

logger = logging.getLogger(__name__)


class ShoppingItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShoppingItem
        fields = ["id", "name", "quantity", "unit", "note", "bought", "created_at"]
        read_only_fields = ["bought"]

    def validate_unit(self, value):
        return value or "none"


def _grams_to_unit(grams):
    if not grams:
        return None, "none"
    if grams >= 1000:
        return round(grams / 1000, 2), "kg"
    return round(grams), "g"


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def shopping_list(request):
    if request.method == "GET":
        return Response(ShoppingItemSerializer(ShoppingItem.objects.filter(user=request.user), many=True).data)
    serializer = ShoppingItemSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    existing = _open_item(request.user, serializer.validated_data["name"])
    if existing:  # "Add to shopping list" twice keeps one line
        return Response(ShoppingItemSerializer(existing).data, status=200)
    serializer.save(user=request.user)
    return Response(serializer.data, status=201)


def _open_item(user, name):
    # compared in Python: SQLite's iexact is ASCII-only ("Молоко" vs "молоко")
    key = (name or "").strip().casefold()
    return next((i for i in ShoppingItem.objects.filter(user=user, bought=False) if i.name.strip().casefold() == key), None)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def shopping_add_text(request):
    """Add anything by one line of text: "молоко 1 л, 10 яиц" (same parser as quick add)."""
    text = str(request.data.get("text") or "")[:2000]
    language = request.data.get("lang") if request.data.get("lang") in ("en", "ru") else "en"
    if not text.strip():
        return Response({"detail": "Text is required."}, status=400)
    drafts, mode = None, "rules"
    if settings.OPENAI_API_KEY:
        try:
            drafts, usage = parse_text_ai(text, language)
            mode = "ai"
            _log_ai(request.user, "shopping_add", usage)
        except Exception:
            logger.warning("AI shopping parse failed, using rules", exc_info=True)
    if drafts is None:
        drafts = parse_text_rules(text)
    added = []
    for draft in enrich(drafts, language, canonical_single_words=mode == "rules")[:60]:
        name = draft["name"][:100]
        quantity = draft.get("quantity")
        unit = draft.get("unit") or "none"
        item = _open_item(request.user, name)
        if item and quantity is not None and item.quantity is None:
            item.quantity, item.unit = Decimal(str(quantity)), unit
            item.save(update_fields=["quantity", "unit"])
        elif item and quantity is not None and item.unit == unit:
            item.quantity += Decimal(str(quantity))
            item.save(update_fields=["quantity"])
        elif item and quantity is None:
            pass  # already on the list
        else:
            item = ShoppingItem.objects.create(
                user=request.user, name=name, unit=unit,
                quantity=Decimal(str(quantity)) if quantity is not None else None,
            )
        added.append(item)
    return Response({"mode": mode, "items": ShoppingItemSerializer(added, many=True).data}, status=201)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def shopping_item(request, pk):
    ShoppingItem.objects.filter(user=request.user, pk=pk).delete()
    return Response(status=204)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def shopping_bought(request, pk):
    """Bought it: the item becomes a product (expiry estimated if no date) and stays ticked in the list."""
    item = ShoppingItem.objects.filter(user=request.user, pk=pk, bought=False).first()
    if not item:
        return Response({"detail": "Not found."}, status=404)
    quantity = request.data.get("quantity", item.quantity)
    try:
        quantity = Decimal(str(quantity)) if quantity not in (None, "") else None
    except InvalidOperation:
        return Response({"detail": "Invalid quantity."}, status=400)
    product = _to_inventory(request.user, item, quantity, request.data.get("expiration_date") or None)
    item.bought = True
    item.save(update_fields=["bought"])
    return Response(ProductSerializer(product).data, status=201)


def _to_inventory(user, item, quantity, expiration_date=None):
    product = Product.objects.create(
        user=user, name=item.name, quantity=quantity, unit=item.unit, expiration_date=expiration_date,
    )
    estimate_missing_expiration(product)
    return product


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def shopping_bought_all(request):
    """Bought everything: every open item goes into the inventory, then the whole list is cleared."""
    items = list(ShoppingItem.objects.filter(user=request.user))
    todo = [item for item in items if not item.bought]
    # Shelf-life estimates (one AI call each) run in parallel; the database writes stay on this thread.
    with ThreadPoolExecutor(max_workers=6) as pool:
        estimates = list(pool.map(lambda item: estimate_expiration_date(item.name), todo))
    created = []
    with transaction.atomic():
        for item, (expires, note, usage) in zip(todo, estimates):
            created.append(Product.objects.create(
                user=request.user, name=item.name, quantity=item.quantity, unit=item.unit,
                expiration_date=expires, expiration_date_is_estimated=True, expiration_note=note,
            ))
            _log_ai(request.user, "expiration_estimate", usage)
        ShoppingItem.objects.filter(id__in=[i.id for i in items]).delete()
    return Response({"products": ProductSerializer(created, many=True).data, "count": len(created)}, status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def shopping_clear_bought(request):
    """Remove the ticked (already bought) lines."""
    deleted, _ = ShoppingItem.objects.filter(user=request.user, bought=True).delete()
    return Response({"deleted": deleted})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def shopping_from_recipe(request):
    """Add a recipe's missing ingredients (to buy, or not enough at home) to the list."""
    recipe = request.data.get("recipe") or {}
    existing = {name.lower() for name in ShoppingItem.objects.filter(user=request.user, bought=False).values_list("name", flat=True)}
    added = []
    for item in recipe.get("ingredients") or []:
        if item.get("availability") not in ("buy", "low") or item.get("optional"):
            continue
        name = str(item.get("name") or "")[:100]
        if not name or name.lower() in existing:
            continue
        need = float(item.get("amount_g") or 0)
        if item.get("availability") == "low" and item.get("have_g") is not None:
            need = max(0, need - float(item["have_g"]))
        quantity, unit = _grams_to_unit(need)
        added.append(ShoppingItem.objects.create(
            user=request.user, name=name, quantity=quantity, unit=unit,
            note=str(recipe.get("title") or "")[:150],
        ))
        existing.add(name.lower())
    return Response(ShoppingItemSerializer(added, many=True).data, status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def shopping_add_items(request):
    """Add a ready list (e.g. the plan's combined list): [{name, amount_g, note}]. Same names are merged."""
    rows = request.data.get("items") or []
    if not isinstance(rows, list) or len(rows) > 100:
        return Response({"detail": "Send up to 100 items."}, status=400)
    added = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        name = str(row.get("name") or "").strip()[:100]
        if not name:
            continue
        try:
            grams = float(row.get("amount_g") or 0)
            piece_g = float(row.get("piece_g") or 0)
        except (TypeError, ValueError):
            grams, piece_g = 0, 0
        if grams and piece_g >= 30:  # eggs, onions, lemons: buy whole pieces
            quantity, unit = max(1, math.ceil(grams / piece_g - 0.2)), "pcs"
        else:
            quantity, unit = _grams_to_unit(grams)
        item = _open_item(request.user, name)
        if item and quantity is not None and item.unit == unit and item.quantity is not None:
            item.quantity += Decimal(str(quantity))
            item.save(update_fields=["quantity"])
        elif item and quantity is not None and item.quantity is None:
            item.quantity, item.unit = Decimal(str(quantity)), unit
            item.save(update_fields=["quantity", "unit"])
        elif not item:
            item = ShoppingItem.objects.create(
                user=request.user, name=name, unit=unit, note=str(row.get("note") or "")[:150],
                quantity=Decimal(str(quantity)) if quantity is not None else None,
            )
        added.append(item)
    return Response(ShoppingItemSerializer(added, many=True).data, status=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@graph_errors
def shopping_unlock(request):
    """Buy 1-3 items to unlock the most recipes (safe for the selected people)."""
    S.ensure_user(request.user)
    valid = {p["pid"] for p in S.list_people(request.user.id)}
    pids = [p for p in request.query_params.get("people", "").split(",") if p in valid] or [S.self_pid(request.user.id)]
    language = request.query_params.get("lang", "en")
    return Response(S.unlock_suggestions(request.user.id, pids, language=language))
