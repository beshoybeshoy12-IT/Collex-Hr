"""URL configuration for the Attendance app."""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

app_name = "attendance"
router = DefaultRouter()
router.register(r"devices", views.BiometricDeviceViewSet, basename="biometric-device")
router.register(r"shifts", views.ShiftViewSet, basename="shift")
router.register(r"shift-assignments", views.ShiftAssignmentViewSet, basename="shift-assignment")
router.register(r"locations", views.WorkLocationViewSet, basename="work-location")
router.register(r"holidays", views.HolidayViewSet, basename="holiday")
router.register(r"mobile-punches", views.MobilePunchViewSet, basename="mobile-punch")
router.register(r"", views.AttendanceViewSet, basename="attendance")

urlpatterns = [
    path("", include(router.urls)),
]
