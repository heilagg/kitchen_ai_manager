from django.contrib import admin
from django.urls import include, path
from inventory.views import (
    AdminProductListView,
    AdminUserListView,
    admin_activate_user,
    admin_dashboard_metrics,
    admin_deactivate_user,
)

urlpatterns = [
    path("admin/dashboard/metrics", admin_dashboard_metrics, name="admin_dashboard_metrics"),
    path("admin/users/", AdminUserListView.as_view(), name="admin_users"),
    path("admin/users/<int:pk>/deactivate/", admin_deactivate_user, name="admin_deactivate_user"),
    path("admin/users/<int:pk>/activate/", admin_activate_user, name="admin_activate_user"),
    path("admin/products/", AdminProductListView.as_view(), name="admin_products"),
    path("admin/", admin.site.urls),
    path("", include("inventory.urls")),
]
