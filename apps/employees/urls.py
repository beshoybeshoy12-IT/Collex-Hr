"""URL configuration for the Employees app."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

app_name = "employees"

router = DefaultRouter()
router.register(r"companies", views.CompanyViewSet, basename="company")
router.register(r"departments", views.DepartmentViewSet, basename="department")
router.register(r"designations", views.DesignationViewSet, basename="designation")
router.register(r"grades", views.JobGradeViewSet, basename="job-grade")
router.register(r"documents", views.EmployeeDocumentViewSet, basename="document")
router.register(r"actions", views.EmployeeActionViewSet, basename="employee-action")
router.register(r"", views.EmployeeViewSet, basename="employee")

urlpatterns = [
    path("", include(router.urls)),
]
