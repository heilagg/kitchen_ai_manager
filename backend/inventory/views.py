import logging
from datetime import date

from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import filters, generics, status, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework_simplejwt.tokens import RefreshToken

from .ai import estimate_expiration_date, generate_recipes
from .analytics import build_admin_metrics
from .models import AdminActionLog, AIUsageLog, Product, RecipeRecommendation, UserProfile
from .pricing import estimated_cost
from .serializers import (
    AdminProductSerializer,
    AdminUserSerializer,
    ProductSerializer,
    RegisterSerializer,
    UserProfileSerializer,
)

logger = logging.getLogger(__name__)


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
            estimated_date, note, usage = estimate_expiration_date(product.name)
            product.expiration_date = estimated_date
            product.expiration_date_is_estimated = True
            product.expiration_note = note
            product.save()
            if usage:
                AIUsageLog.objects.create(
                    user=product.user,
                    feature_name="expiration_estimate",
                    input_tokens=usage["input_tokens"],
                    output_tokens=usage["output_tokens"],
                    total_tokens=usage["total_tokens"],
                    estimated_cost=estimated_cost(usage["input_tokens"], usage["output_tokens"]),
                )


class RecipeThrottle(UserRateThrottle):
    scope = "recipes"


class RecipeViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]
    throttle_classes = [RecipeThrottle]

    def list(self, request):
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        products = Product.objects.filter(user=request.user).order_by("expiration_date")
        language = request.query_params.get("lang", "en")
        if language not in ["en", "ru"]:
            language = "en"
        try:
            recipes, usage = generate_recipes(products, profile, language)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        except Exception:
            logger.exception("Recipe generation failed for user %s", request.user.id)
            return Response(
                {"detail": "Recipe generation is temporarily unavailable."},
                status=502,
            )

        expiring_names = set(
            products.filter(
                expiration_date__isnull=False,
                expiration_date__lte=timezone.localdate() + timezone.timedelta(days=3),
            ).values_list("name", flat=True)
        )
        if usage:
            AIUsageLog.objects.create(
                user=request.user,
                feature_name="recipe_recommendation",
                input_tokens=usage["input_tokens"],
                output_tokens=usage["output_tokens"],
                total_tokens=usage["total_tokens"],
                estimated_cost=estimated_cost(usage["input_tokens"], usage["output_tokens"]),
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
    from_param = request.query_params.get("from")
    to_param = request.query_params.get("to")
    days_param = request.query_params.get("days")

    date_from = date_to = None
    days = 7

    if from_param and to_param:
        try:
            date_from = date.fromisoformat(from_param)
            date_to = date.fromisoformat(to_param)
        except ValueError:
            return Response(
                {"detail": "Invalid 'from'/'to' date format, expected YYYY-MM-DD."}, status=400
            )
        if date_from > date_to:
            return Response({"detail": "'from' date must not be after 'to' date."}, status=400)
    elif days_param:
        try:
            days = int(days_param)
        except ValueError:
            return Response({"detail": "Invalid 'days' parameter, expected an integer."}, status=400)
        if days < 1:
            return Response({"detail": "'days' must be at least 1."}, status=400)

    return Response(build_admin_metrics(days=days, date_from=date_from, date_to=date_to))


class AdminPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class AdminUserListView(generics.ListAPIView):
    queryset = User.objects.all().order_by("-date_joined")
    serializer_class = AdminUserSerializer
    permission_classes = [IsAdminUser]
    pagination_class = AdminPagination
    filter_backends = [filters.SearchFilter]
    search_fields = ["username", "email"]


class AdminProductListView(generics.ListAPIView):
    queryset = Product.objects.all().select_related("user").order_by("-created_at")
    serializer_class = AdminProductSerializer
    permission_classes = [IsAdminUser]
    pagination_class = AdminPagination
    filter_backends = [filters.SearchFilter]
    search_fields = ["name"]


def _set_user_active(request, pk, active):
    target_user = get_object_or_404(User, pk=pk)
    target_user.is_active = active
    target_user.save(update_fields=["is_active"])
    AdminActionLog.objects.create(
        actor=request.user,
        action="activate_user" if active else "deactivate_user",
        target_user=target_user,
    )
    return Response(AdminUserSerializer(target_user).data)


@api_view(["POST"])
@permission_classes([IsAdminUser])
def admin_deactivate_user(request, pk):
    return _set_user_active(request, pk, active=False)


@api_view(["POST"])
@permission_classes([IsAdminUser])
def admin_activate_user(request, pk):
    return _set_user_active(request, pk, active=True)
