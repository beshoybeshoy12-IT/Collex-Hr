from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import EmployeeRequestViewSet

app_name = "hr_requests"
router = DefaultRouter()
router.register(r"", EmployeeRequestViewSet, basename="request")

urlpatterns = [path("", include(router.urls))]
