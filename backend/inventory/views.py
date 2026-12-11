import logging
from datetime import date

from django.conf import settings
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import filters, generics, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.parsers import MultiPartParser
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

from .ai import estimate_expiration_date
from .analytics import build_admin_metrics
from .models import AdminActionLog, AIUsageLog, Product, RecipeRecommendation, UserProfile
from .pricing import estimated_cost
from .quick_add import enrich, parse_photo_ai, parse_text_ai, parse_text_rules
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
        estimate_missing_expiration(product)

    @action(detail=False, methods=["post"], url_path="parse")
    def parse(self, request):
        """Quick add: one line of text -> product drafts for a preview (nothing is saved)."""
        text = str(request.data.get("text") or "")[:2000]
        language = request.data.get("lang") if request.data.get("lang") in ("en", "ru") else "en"
        if not text.strip():
            return Response({"detail": "Text is required."}, status=400)
        mode = "rules"
        drafts = None
        if settings.OPENAI_API_KEY:
            try:
                drafts, usage = parse_text_ai(text, language)
                mode = "ai"
                _log_ai(request.user, "quick_add", usage)
            except Exception:
                logger.warning("AI quick add failed, using rules", exc_info=True)
        if drafts is None:
            drafts = parse_text_rules(text)
        return Response({"mode": mode, "items": enrich(drafts, language, canonical_single_words=mode == "rules")})

    @action(detail=False, methods=["post"], url_path="parse-photo", parser_classes=[MultiPartParser])
    def parse_photo(self, request):
        """Add by photo: a receipt or the inside of the fridge -> product drafts (needs an OpenAI key)."""
        image = request.FILES.get("image")
        if not image:
            return Response({"detail": "Image is required."}, status=400)
        if image.size > 8 * 1024 * 1024 or not (image.content_type or "").startswith("image/"):
            return Response({"detail": "Please upload an image up to 8 MB."}, status=400)
        if not settings.OPENAI_API_KEY:
            return Response({"detail": "Adding by photo needs OPENAI_API_KEY on the backend."}, status=400)
        language = request.data.get("lang") if request.data.get("lang") in ("en", "ru") else "en"
        try:
            drafts, usage = parse_photo_ai(image.read(), image.content_type, language)
        except Exception:
            logger.exception("Photo parsing failed")
            return Response({"detail": "Could not read the photo. Try again or type the products."}, status=502)
        _log_ai(request.user, "photo_add", usage)
        return Response({"mode": "ai", "items": enrich(drafts, language)})

    @action(detail=False, methods=["post"], url_path="bulk")
    def bulk(self, request):
        """Save the confirmed drafts from quick add / photo add."""
        items = request.data.get("items") or []
        if not isinstance(items, list) or not items or len(items) > 60:
            return Response({"detail": "Send 1-60 items."}, status=400)
        serializers = [ProductSerializer(data={**item, "unit": item.get("unit") or "none"}) for item in items]
        errors = {i: s.errors for i, s in enumerate(serializers) if not s.is_valid()}
        if errors:
            return Response({"detail": "Some items are invalid.", "errors": errors}, status=400)
        created = []
        for serializer in serializers:
            product = serializer.save(user=request.user)
            estimate_missing_expiration(product)
            created.append(product)
        return Response(ProductSerializer(created, many=True).data, status=201)


def _log_ai(user, feature, usage):
    if usage:
        AIUsageLog.objects.create(
            user=user,
            feature_name=feature,
            input_tokens=usage["input_tokens"],
            output_tokens=usage["output_tokens"],
            total_tokens=usage["total_tokens"],
            estimated_cost=estimated_cost(usage["input_tokens"], usage["output_tokens"]),
        )


def estimate_missing_expiration(product):
    if not product.expiration_date:
        estimated_date, note, usage = estimate_expiration_date(product.name)
        product.expiration_date = estimated_date
        product.expiration_date_is_estimated = True
        product.expiration_note = note
        product.save()
        _log_ai(product.user, "expiration_estimate", usage)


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
    products = Product.objects.filter(user=request.user).exclude(status="used")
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
