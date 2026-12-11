"""Shopping list: add missing ingredients, buy-to-unlock suggestions, bought -> inventory."""

from decimal import Decimal, InvalidOperation

from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .graph import service as S
from .graph_views import graph_errors
from .models import Product, ShoppingItem
from .serializers import ProductSerializer
from .views import estimate_missing_expiration


class ShoppingItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShoppingItem
        fields = ["id", "name", "quantity", "unit", "note", "created_at"]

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
    serializer.save(user=request.user)
    return Response(serializer.data, status=201)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def shopping_item(request, pk):
    ShoppingItem.objects.filter(user=request.user, pk=pk).delete()
    return Response(status=204)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def shopping_bought(request, pk):
    """Bought it: the item becomes a product (expiry estimated if no date) and leaves the list."""
    item = ShoppingItem.objects.filter(user=request.user, pk=pk).first()
    if not item:
        return Response({"detail": "Not found."}, status=404)
    quantity = request.data.get("quantity", item.quantity)
    try:
        quantity = Decimal(str(quantity)) if quantity not in (None, "") else None
    except InvalidOperation:
        return Response({"detail": "Invalid quantity."}, status=400)
    product = Product.objects.create(
        user=request.user, name=item.name, quantity=quantity, unit=item.unit,
        expiration_date=request.data.get("expiration_date") or None,
    )
    estimate_missing_expiration(product)
    item.delete()
    return Response(ProductSerializer(product).data, status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def shopping_from_recipe(request):
    """Add a recipe's missing ingredients (to buy, or not enough at home) to the list."""
    recipe = request.data.get("recipe") or {}
    existing = {name.lower() for name in ShoppingItem.objects.filter(user=request.user).values_list("name", flat=True)}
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
