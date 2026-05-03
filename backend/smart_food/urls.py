from django.contrib import admin
from django.urls import include, path
from inventory.views import admin_dashboard_metrics

urlpatterns = [
    path("admin/dashboard/metrics", admin_dashboard_metrics, name="admin_dashboard_metrics"),
    path("admin/", admin.site.urls),
    path("", include("inventory.urls")),
]
