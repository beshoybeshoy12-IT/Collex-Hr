"""URL configuration for the Employees app."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

app_name = "employees"

router = DefaultRouter()
router.register(r"departments", views.DepartmentViewSet, basename="department")
router.register(r"designations", views.DesignationViewSet, basename="designation")
router.register(r"", views.EmployeeViewSet, basename="employee")

urlpatterns = [
    path("", include(router.urls)),
]
