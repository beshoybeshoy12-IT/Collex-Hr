"""Serializers for the Employees app."""

from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Department, Designation, Employee

User = get_user_model()


class DepartmentSerializer(serializers.ModelSerializer):
    head_name = serializers.CharField(source="head.get_full_name", read_only=True)
    employee_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Department
        fields = [
            "id", "name", "code", "description", "head", "head_name",
            "parent", "is_active", "employee_count", "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class DesignationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Designation
        fields = ["id", "title", "level", "description", "created_at"]
        read_only_fields = ["id", "created_at"]


class EmployeeListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for list views."""
    full_name = serializers.CharField(source="user.get_full_name", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)
    designation_title = serializers.CharField(source="designation.title", read_only=True)

    class Meta:
        model = Employee
        fields = [
            "id", "employee_id", "full_name", "email",
            "department_name", "designation_title",
            "employment_status", "employment_type",
            "date_of_joining", "phone_number",
        ]


class EmployeeDetailSerializer(serializers.ModelSerializer):
    """Full detail serializer for retrieve/create/update."""
    full_name = serializers.CharField(source="user.get_full_name", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    role = serializers.CharField(source="user.role", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)
    designation_title = serializers.CharField(source="designation.title", read_only=True)
    reports_to_name = serializers.CharField(
        source="reports_to.user.get_full_name", read_only=True
    )

    class Meta:
        model = Employee
        fields = [
            "id", "user", "employee_id", "full_name", "email", "role",
            "department", "department_name",
            "designation", "designation_title",
            "reports_to", "reports_to_name",
            "phone_number", "emergency_contact",
            "date_of_birth", "gender", "national_id", "address",
            "profile_picture",
            "date_of_joining", "date_of_leaving",
            "employment_status", "employment_type",
            "biometric_id",
            "bank_name", "bank_account_number", "bank_branch",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
