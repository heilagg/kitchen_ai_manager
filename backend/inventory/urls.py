from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from . import graph_views as G
from . import shopping_views as SH
from .views import (
    ProductViewSet,
    RegisterView,
    dashboard_view,
    logout_view,
    profile_view,
)

router = DefaultRouter()
router.register("products", ProductViewSet, basename="products")

urlpatterns = [
    path("auth/register", RegisterView.as_view(), name="register"),
    path("auth/login", TokenObtainPairView.as_view(), name="login"),
    path("auth/refresh", TokenRefreshView.as_view(), name="token_refresh"),
    path("auth/logout", logout_view, name="logout"),
    path("profile/", profile_view, name="profile"),
    path("dashboard/", dashboard_view, name="dashboard"),
    path("recipes/", G.generate_view, name="recipes"),
    path("recipes/generate/", G.generate_view, name="recipes_generate"),
    path("recipes/cook/", G.cook_view, name="recipes_cook"),
    path("recipes/plan/", G.plan_view, name="recipes_plan"),
    path("recipes/scale/", G.scale_view, name="recipes_scale"),
    path("recipes/save/", G.save_view, name="recipes_save"),
    path("recipes/unsave/", G.unsave_view, name="recipes_unsave"),
    path("recipes/reject/", G.reject_view, name="recipes_reject"),
    path("recipes/rate/", G.rate_view, name="recipes_rate"),
    path("recipes/mine/", G.my_recipes_view, name="recipes_mine"),
    path("recipes/repeat/", G.repeat_view, name="recipes_repeat"),
    path("shopping/", SH.shopping_list, name="shopping"),
    path("shopping/add-text/", SH.shopping_add_text, name="shopping_add_text"),
    path("shopping/add-items/", SH.shopping_add_items, name="shopping_add_items"),
    path("shopping/bought-all/", SH.shopping_bought_all, name="shopping_bought_all"),
    path("shopping/clear-bought/", SH.shopping_clear_bought, name="shopping_clear_bought"),
    path("shopping/from-recipe/", SH.shopping_from_recipe, name="shopping_from_recipe"),
    path("shopping/unlock/", SH.shopping_unlock, name="shopping_unlock"),
    path("shopping/<int:pk>/", SH.shopping_item, name="shopping_item"),
    path("shopping/<int:pk>/bought/", SH.shopping_bought, name="shopping_bought"),
    path("people/", G.people_view, name="people"),
    path("people/<str:pid>/", G.person_view, name="person"),
    path("graph/vocab/", G.vocab_view, name="graph_vocab"),
    path("today/", G.use_today_view, name="use_today"),
    path("graph/stats/", G.graph_stats_view, name="graph_stats"),
    path("", include(router.urls)),
]

