"""URL configuration for the Attendance app."""
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from . import views

app_name = "attendance"
router = DefaultRouter()
router.register(r"devices", views.BiometricDeviceViewSet, basename="biometric-device")
router.register(r"", views.AttendanceViewSet, basename="attendance")

urlpatterns = [
    path("", include(router.urls)),
]
