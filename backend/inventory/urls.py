from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .views import (
    ProductViewSet,
    RecipeViewSet,
    RegisterView,
    dashboard_view,
    logout_view,
    profile_view,
)

router = DefaultRouter()
router.register("products", ProductViewSet, basename="products")
router.register("recipes", RecipeViewSet, basename="recipes")

urlpatterns = [
    path("auth/register", RegisterView.as_view(), name="register"),
    path("auth/login", TokenObtainPairView.as_view(), name="login"),
    path("auth/refresh", TokenRefreshView.as_view(), name="token_refresh"),
    path("auth/logout", logout_view, name="logout"),
    path("profile/", profile_view, name="profile"),
    path("dashboard/", dashboard_view, name="dashboard"),
    path("", include(router.urls)),
]

