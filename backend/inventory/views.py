from django.contrib.auth.models import User
from django.db.models import Count, Sum
from django.utils import timezone
from rest_framework import generics, status, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

from .ai import estimate_expiration_date, generate_recipes
from .models import AIUsageLog, Notification, Product, RecipeRecommendation, UserProfile
from .serializers import (
    ProductSerializer,
    RegisterSerializer,
    UserProfileSerializer,
)

INPUT_TOKEN_PRICE = 0.0005
OUTPUT_TOKEN_PRICE = 0.0015


class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]


class ProductViewSet(viewsets.ModelViewSet):
    serializer_class = ProductSerializer

    def get_queryset(self):
        return Product.objects.filter(user=self.request.user).order_by("expiration_date")

    def perform_create(self, serializer):
        product = serializer.save(user=self.request.user)
        self._estimate_missing_expiration(product)

    def perform_update(self, serializer):
        product = serializer.save()
        if self.request.data.get("expiration_date"):
            product.expiration_date_is_estimated = False
            product.expiration_note = ""
            product.save()
        self._estimate_missing_expiration(product)

    def _estimate_missing_expiration(self, product):
        if not product.expiration_date:
            estimated_date, note = estimate_expiration_date(product.name)
            product.expiration_date = estimated_date
            product.expiration_date_is_estimated = True
            product.expiration_note = note
            product.save()


class RecipeViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

    def list(self, request):
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        products = Product.objects.filter(user=request.user).order_by("expiration_date")
        language = request.query_params.get("lang", "en")
        if language not in ["en", "ru"]:
            language = "en"
        try:
            recipes = generate_recipes(products, profile, language)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        except Exception as exc:
            return Response({"detail": f"AI recipe generation failed: {exc}"}, status=502)

        expiring_names = set(
            products.filter(
                expiration_date__isnull=False,
                expiration_date__lte=timezone.localdate() + timezone.timedelta(days=3),
            ).values_list("name", flat=True)
        )
        input_tokens = sum(len(product.name) for product in products) * 3 + 300
        output_tokens = sum(len(str(recipe)) for recipe in recipes) // 4
        total_tokens = input_tokens + output_tokens
        AIUsageLog.objects.create(
            user=request.user,
            feature_name="recipe_recommendation",
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            estimated_cost=_estimated_cost(input_tokens, output_tokens),
        )
        for recipe in recipes:
            ingredient_names = [item.get("name", "").lower() for item in recipe.get("ingredients", [])]
            used_expiring_count = sum(
                1 for name in expiring_names if any(name.lower() in ingredient for ingredient in ingredient_names)
            )
            RecipeRecommendation.objects.create(
                user=request.user,
                recipe_title=recipe.get("title", "AI Recipe")[:150],
                used_expiring_products_count=used_expiring_count,
                was_selected=False,
            )

        return Response(recipes)


@api_view(["GET", "PUT"])
@permission_classes([IsAuthenticated])
def profile_view(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == "GET":
        return Response(UserProfileSerializer(profile).data)

    serializer = UserProfileSerializer(profile, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout_view(request):
    refresh_token = request.data.get("refresh")
    if not refresh_token:
        return Response({"detail": "Refresh token is required."}, status=400)

    try:
        token = RefreshToken(refresh_token)
        token.blacklist()
    except Exception:
        return Response({"detail": "Token could not be blacklisted."}, status=400)

    return Response({"detail": "Logged out successfully."}, status=status.HTTP_200_OK)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def dashboard_view(request):
    today = timezone.localdate()
    soon = today + timezone.timedelta(days=3)
    products = Product.objects.filter(user=request.user)
    expiring_products = products.filter(
        expiration_date__isnull=False,
        expiration_date__lte=soon,
    ).order_by("expiration_date")

    return Response(
        {
            "total_products": products.count(),
            "expiring_count": expiring_products.count(),
            "expired_count": products.filter(expiration_date__lt=today).count(),
            "expiring_products": ProductSerializer(expiring_products, many=True).data,
            "use_first": ProductSerializer(expiring_products[:5], many=True).data,
            "suggested_meals": [],
            "warning": "Some products are expiring soon." if expiring_products.exists() else "",
        }
    )


@api_view(["GET"])
@permission_classes([IsAdminUser])
def admin_dashboard_metrics(request):
    today = timezone.localdate()
    now = timezone.now()
    month_start = today.replace(day=1)
    soon = today + timezone.timedelta(days=3)

    users = User.objects.all()
    products = Product.objects.all()
    total_products = products.count()
    expired_products = products.filter(expiration_date__lt=today).count()
    expiring_soon = products.filter(
        expiration_date__isnull=False,
        expiration_date__gte=today,
        expiration_date__lte=soon,
        status="active",
    ).count()

    total_users = users.count()
    total_recommendations = RecipeRecommendation.objects.count()
    selected_recommendations = RecipeRecommendation.objects.filter(was_selected=True).count()
    expiration_alerts = Notification.objects.filter(type="expiration")
    expiration_alerts_count = expiration_alerts.count()
    products_used_after_alert = expiration_alerts.filter(product_used_after_alert=True).count()
    ai_logs = AIUsageLog.objects.all()
    ai_totals = ai_logs.aggregate(
        input_tokens=Sum("input_tokens"),
        output_tokens=Sum("output_tokens"),
        total_tokens=Sum("total_tokens"),
    )
    input_tokens = ai_totals["input_tokens"] or 0
    output_tokens = ai_totals["output_tokens"] or 0
    total_tokens = ai_totals["total_tokens"] or 0
    total_ai_requests = ai_logs.count()

    return Response(
        {
            "users": {
                "total_users": total_users,
                "active_users_last_7_days": users.filter(last_login__gte=now - timezone.timedelta(days=7)).count(),
                "new_users_this_month": users.filter(date_joined__date__gte=month_start).count(),
            },
            "inventory": {
                "total_products": total_products,
                "expiring_soon": expiring_soon,
                "expired_products": expired_products,
                "average_products_per_user": round(total_products / total_users, 1) if total_users else 0,
                "most_added_products": _top_counts(products, "name"),
            },
            "food_waste": {
                "expired_products_rate": _percent(expired_products, total_products),
                "products_saved_from_expiration": products.filter(status="used", expiration_date__gte=today).count(),
            },
            "recommendations": {
                "total_recommendations": total_recommendations,
                "recipes_using_expiring_products": RecipeRecommendation.objects.filter(
                    used_expiring_products_count__gt=0
                ).count(),
                "recommendation_success_rate": _percent(selected_recommendations, total_recommendations),
                "most_recommended_recipes": _top_counts(RecipeRecommendation.objects.all(), "recipe_title", "name"),
            },
            "notifications": {
                "expiration_alerts_shown": expiration_alerts_count,
                "products_used_after_alert": products_used_after_alert,
                "alert_effectiveness_rate": _percent(products_used_after_alert, expiration_alerts_count),
            },
            "ai_usage": {
                "total_ai_requests": total_ai_requests,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_tokens": total_tokens,
                "average_tokens_per_request": round(total_tokens / total_ai_requests, 1) if total_ai_requests else 0,
                "estimated_cost": float(_estimated_cost(input_tokens, output_tokens)),
            },
            "ai_usage_over_time": list(
                ai_logs.extra(select={"day": "date(created_at)"})
                .values("day")
                .annotate(total_tokens=Sum("total_tokens"))
                .order_by("day")
            ),
        }
    )


def _top_counts(queryset, field, output_name="name", limit=5):
    return [
        {output_name: item[field], "count": item["count"]}
        for item in queryset.values(field).annotate(count=Count("id")).order_by("-count", field)[:limit]
    ]


def _percent(part, whole):
    return round((part / whole) * 100, 1) if whole else 0


def _estimated_cost(input_tokens, output_tokens):
    return round((input_tokens / 1000 * INPUT_TOKEN_PRICE) + (output_tokens / 1000 * OUTPUT_TOKEN_PRICE), 6)
