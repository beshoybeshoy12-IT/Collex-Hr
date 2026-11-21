"""
HRMS URL Configuration.

API versioning via URL prefix: /api/v1/
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.core.utils import time_format
from apps.core.views import BrandingLogoView, BrandingView, CompanyLogoView, SystemSettingsView


@extend_schema(tags=["Auth"], responses=OpenApiTypes.OBJECT)
@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    """Liveness probe + minimum app version check for the mobile client."""
    return Response({
        "status": "ok",
        "api_version": "1",
        "min_mobile_version": getattr(settings, "MIN_MOBILE_APP_VERSION", "1.0.0"),
        "server_time": timezone.now(),
        "time_zone": settings.TIME_ZONE,
        "time_format": time_format(),
    })


urlpatterns = [
    # ─── Admin ──────────────────────────────────────────────────────────────
    path("admin/", admin.site.urls),
    # ─── API v1 ─────────────────────────────────────────────────────────────
    path("api/v1/health/", health, name="health"),
    path("api/v1/settings/", SystemSettingsView.as_view(), name="system-settings"),
    path("api/v1/settings/logo/", CompanyLogoView.as_view(), name="company-logo"),
    path("api/v1/branding/", BrandingView.as_view(), name="branding"),
    path("api/v1/branding/logo/", BrandingLogoView.as_view(), name="branding-logo"),
    path("api/v1/auth/", include("apps.accounts.urls", namespace="accounts")),
    path("api/v1/me/", include("apps.selfservice.urls", namespace="selfservice")),
    path("api/v1/employees/", include("apps.employees.urls", namespace="employees")),
    path(
        "api/v1/attendance/", include("apps.attendance.urls", namespace="attendance")
    ),
    path("api/v1/payroll/", include("apps.payroll.urls", namespace="payroll")),
    path("api/v1/leaves/", include("apps.leaves.urls", namespace="leaves")),
    path("api/v1/requests/", include("apps.hr_requests.urls", namespace="hr_requests")),
    path("api/v1/assets/", include("apps.assets.urls", namespace="assets")),
    path("api/v1/notifications/", include("apps.notifications.urls", namespace="notifications")),
    path("api/v1/performance/", include("apps.performance.urls", namespace="performance")),
    path("api/v1/reports/", include("apps.reports.urls", namespace="reports")),
    path("api/v1/audit/", include("apps.audit.urls", namespace="audit")),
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

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
