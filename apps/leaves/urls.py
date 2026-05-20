"""URL configuration for the Leaves app."""
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from . import views

app_name = "leaves"
router = DefaultRouter()
router.register(r"types", views.LeaveTypeViewSet, basename="leave-type")
router.register(r"balances", views.LeaveBalanceViewSet, basename="leave-balance")
router.register(r"requests", views.LeaveRequestViewSet, basename="leave-request")

urlpatterns = [
    path("", include(router.urls)),
]
