"""
HRMS URL Configuration.

API versioning via URL prefix: /api/v1/
"""

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

urlpatterns = [
    # ─── Admin ──────────────────────────────────────────────────────────────
    path("admin/", admin.site.urls),
    # ─── API v1 ─────────────────────────────────────────────────────────────
    path("api/v1/auth/", include("apps.accounts.urls", namespace="accounts")),
    path("api/v1/employees/", include("apps.employees.urls", namespace="employees")),
    path(
        "api/v1/attendance/", include("apps.attendance.urls", namespace="attendance")
    ),
    path("api/v1/payroll/", include("apps.payroll.urls", namespace="payroll")),
    path("api/v1/leaves/", include("apps.leaves.urls", namespace="leaves")),
    path("api/v1/assets/", include("apps.assets.urls", namespace="assets")),
    path("api/v1/notifications/", include("apps.notifications.urls", namespace="notifications")),
    # ─── API Documentation (Swagger / ReDoc) ────────────────────────────────
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path(
        "api/redoc/",
        SpectacularRedocView.as_view(url_name="schema"),
        name="redoc",
    ),
]
