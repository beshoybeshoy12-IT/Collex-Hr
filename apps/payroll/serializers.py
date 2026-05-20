"""Serializers for the Payroll app."""
from rest_framework import serializers
from .models import (
    SalaryComponent, SalaryStructure, StructureComponent,
    EmployeeSalary, PayrollRun, Payslip, PayslipLineItem,
)


class SalaryComponentSerializer(serializers.ModelSerializer):
    class Meta:
        model = SalaryComponent
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at"]


class StructureComponentSerializer(serializers.ModelSerializer):
    component_name = serializers.CharField(source="component.name", read_only=True)

    class Meta:
        model = StructureComponent
        fields = ["id", "component", "component_name", "override_amount", "override_percentage"]


class SalaryStructureSerializer(serializers.ModelSerializer):
    structure_components = StructureComponentSerializer(many=True, read_only=True)

    class Meta:
        model = SalaryStructure
        fields = ["id", "name", "description", "base_salary", "is_active", "structure_components", "created_at"]
        read_only_fields = ["id", "created_at"]


class EmployeeSalarySerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.user.get_full_name", read_only=True)
    structure_name = serializers.CharField(source="salary_structure.name", read_only=True)

    class Meta:
        model = EmployeeSalary
        fields = ["id", "employee", "employee_name", "salary_structure", "structure_name",
                  "base_salary", "effective_from", "effective_to", "is_current", "created_at"]
        read_only_fields = ["id", "created_at"]


class PayslipLineItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = PayslipLineItem
        fields = ["id", "component_name", "component_type", "amount"]


class PayslipSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.user.get_full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.employee_id", read_only=True)
    line_items = PayslipLineItemSerializer(many=True, read_only=True)

    class Meta:
        model = Payslip
        fields = [
            "id", "payroll_run", "employee", "employee_name", "employee_code",
            "base_salary", "gross_salary", "total_deductions", "total_tax", "net_salary",
            "working_days", "present_days", "absent_days",
            "overtime_hours", "overtime_pay", "line_items", "created_at",
        ]


class PayrollRunSerializer(serializers.ModelSerializer):
    processed_by_name = serializers.CharField(source="processed_by.get_full_name", read_only=True)

    class Meta:
        model = PayrollRun
        fields = [
            "id", "title", "year", "month", "status",
            "total_gross", "total_deductions", "total_net",
            "employee_count", "processed_by", "processed_by_name",
            "approved_by", "notes", "created_at",
        ]
        read_only_fields = ["id", "created_at", "total_gross", "total_deductions", "total_net", "employee_count"]


class GeneratePayrollSerializer(serializers.Serializer):
    year = serializers.IntegerField(min_value=2020, max_value=2099)
    month = serializers.IntegerField(min_value=1, max_value=12)
