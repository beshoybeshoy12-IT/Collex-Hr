"""Views for Employee Management."""

from django.db.models import Count
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import viewsets

from apps.core.permissions import IsDepartmentManager, IsHRManager

from .models import Department, Designation, Employee
from .serializers import (
    DepartmentSerializer,
    DesignationSerializer,
    EmployeeDetailSerializer,
    EmployeeListSerializer,
)


@extend_schema(tags=["Employees"])
class DepartmentViewSet(viewsets.ModelViewSet):
    """CRUD operations for Departments."""

    serializer_class = DepartmentSerializer
    permission_classes = [IsHRManager]
    filterset_fields = ["is_active"]
    search_fields = ["name", "code"]

    def get_queryset(self):
        return Department.objects.annotate(
            employee_count=Count("employees")
        ).select_related("head")


@extend_schema(tags=["Employees"])
class DesignationViewSet(viewsets.ModelViewSet):
    """CRUD operations for Designations."""

    serializer_class = DesignationSerializer
    permission_classes = [IsHRManager]
    queryset = Designation.objects.all()
    search_fields = ["title"]


@extend_schema_view(
    list=extend_schema(tags=["Employees"]),
    retrieve=extend_schema(tags=["Employees"]),
    create=extend_schema(tags=["Employees"]),
    update=extend_schema(tags=["Employees"]),
    partial_update=extend_schema(tags=["Employees"]),
    destroy=extend_schema(tags=["Employees"]),
)
class EmployeeViewSet(viewsets.ModelViewSet):
    """
    Full CRUD for employee profiles.

    - List/Create: HR Managers and above
    - Retrieve: Department Managers and above (scoped to department)
    - Update/Delete: HR Managers and above
    """

    filterset_fields = [
        "department",
        "designation",
        "employment_status",
        "employment_type",
    ]
    search_fields = [
        "employee_id",
        "user__first_name",
        "user__last_name",
        "user__email",
    ]
    ordering_fields = ["employee_id", "date_of_joining", "employment_status"]

    def get_queryset(self):
        qs = Employee.objects.select_related(
            "user", "department", "designation", "reports_to__user"
        ).filter(is_active=True)

        # Department Managers can only see their department
        user = self.request.user
        if user.role == "DEPT_MANAGER":
            employee_profile = getattr(user, "employee_profile", None)
            if employee_profile:
                qs = qs.filter(department=employee_profile.department)

        return qs

    def get_serializer_class(self):
        if self.action == "list":
            return EmployeeListSerializer
        return EmployeeDetailSerializer

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsHRManager()]
        return [IsDepartmentManager()]

    def perform_destroy(self, instance):
        """Soft-delete instead of hard delete."""
        instance.soft_delete()
