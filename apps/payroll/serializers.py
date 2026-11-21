"""Serializers for the Payroll app."""
from rest_framework import serializers

from .models import (
    EmployeeSalary,
    Loan,
    LoanInstallment,
    PayrollPolicy,
    PayrollRun,
    PayrollSettings,
    Payslip,
    PayslipLineItem,
    SalaryComponent,
    SalaryStructure,
    StructureComponent,
)


class SalaryComponentSerializer(serializers.ModelSerializer):
    class Meta:
        model = SalaryComponent
        fields = [
            "id", "name", "code", "component_type", "calculation_method", "default_amount",
            "percentage_of_base", "is_taxable", "is_active", "description", "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class StructureComponentSerializer(serializers.ModelSerializer):
    component_name = serializers.CharField(source="component.name", read_only=True)
    component_type = serializers.CharField(source="component.component_type", read_only=True)

    class Meta:
        model = StructureComponent
        fields = ["id", "component", "component_name", "component_type", "override_amount", "override_percentage"]


class SalaryStructureSerializer(serializers.ModelSerializer):
    structure_components = StructureComponentSerializer(many=True, required=False)
    employee_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = SalaryStructure
        fields = ["id", "name", "description", "base_salary", "is_active", "structure_components",
                  "employee_count", "created_at"]
        read_only_fields = ["id", "created_at"]

    def _save_components(self, structure, components):
        if components is None:
            return
        structure.structure_components.all().delete()
        for comp in components:
            StructureComponent.objects.create(structure=structure, **comp)

    def create(self, validated_data):
        components = validated_data.pop("structure_components", None)
        structure = super().create(validated_data)
        self._save_components(structure, components)
        return structure

    def update(self, instance, validated_data):
        components = validated_data.pop("structure_components", None)
        structure = super().update(instance, validated_data)
        self._save_components(structure, components)
        return structure


class EmployeeSalarySerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.user.get_full_name", read_only=True)
    structure_name = serializers.CharField(source="salary_structure.name", read_only=True)

    class Meta:
        model = EmployeeSalary
        fields = ["id", "employee", "employee_name", "salary_structure", "structure_name",
                  "base_salary", "effective_from", "effective_to", "is_current", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate(self, attrs):
        start = attrs.get("effective_from", getattr(self.instance, "effective_from", None))
        end = attrs.get("effective_to", getattr(self.instance, "effective_to", None))
        if start and end and end < start:
            raise serializers.ValidationError({"effective_to": "Must be after effective_from."})
        return attrs


class PayslipLineItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = PayslipLineItem
        fields = ["id", "component_name", "component_type", "amount"]


class PayslipSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.user.get_full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.code", read_only=True)
    year = serializers.IntegerField(source="payroll_run.year", read_only=True)
    month = serializers.IntegerField(source="payroll_run.month", read_only=True)
    run_status = serializers.CharField(source="payroll_run.status", read_only=True)
    line_items = PayslipLineItemSerializer(many=True, read_only=True)

    class Meta:
        model = Payslip
        fields = [
            "id", "payroll_run", "year", "month", "run_status",
            "employee", "employee_name", "employee_code",
            "contract_salary", "base_salary", "gross_salary", "total_deductions", "total_tax", "net_salary",
            "working_days", "present_days", "absent_days", "unpaid_days",
            "paid_leave_days", "unpaid_leave_days", "late_minutes",
            "overtime_hours", "overtime_pay", "absence_deduction", "late_deduction",
            "loan_deduction", "insurance_employee", "insurance_employer",
            "policy", "policy_name", "rest_day_overtime_hours",
            "line_items", "created_at",
        ]


class PayrollRunSerializer(serializers.ModelSerializer):
    processed_by_name = serializers.CharField(source="processed_by.get_full_name", read_only=True, default=None)
    approved_by_name = serializers.CharField(source="approved_by.get_full_name", read_only=True, default=None)

    class Meta:
        model = PayrollRun
        fields = [
            "id", "title", "year", "month", "status",
            "total_gross", "total_deductions", "total_net", "total_employer_cost",
            "employee_count", "processed_by", "processed_by_name",
            "approved_by", "approved_by_name", "approved_at", "paid_at",
            "errors", "notes", "created_at",
        ]
        read_only_fields = [
            "id", "status", "created_at", "total_gross", "total_deductions", "total_net",
            "total_employer_cost", "employee_count", "processed_by", "approved_by",
            "approved_at", "paid_at", "errors",
        ]


class GeneratePayrollSerializer(serializers.Serializer):
    year = serializers.IntegerField(min_value=2020, max_value=2099)
    month = serializers.IntegerField(min_value=1, max_value=12)
    regenerate = serializers.BooleanField(required=False, default=False)


class PayrollSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = PayrollSettings
        exclude = ["created_by", "updated_by"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_tax_brackets(self, value):
        if not isinstance(value, list) or not value:
            raise serializers.ValidationError("Provide a non-empty list of brackets.")
        last = 0
        for i, b in enumerate(value):
            if "rate" not in b or "up_to" not in b:
                raise serializers.ValidationError("Each bracket needs 'up_to' and 'rate'.")
            if b["up_to"] is None and i != len(value) - 1:
                raise serializers.ValidationError("Only the last bracket may have up_to = null.")
            if b["up_to"] is not None:
                if b["up_to"] <= last:
                    raise serializers.ValidationError("Brackets must be in increasing order.")
                last = b["up_to"]
        return value


class PayrollPolicySerializer(serializers.ModelSerializer):
    employee_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = PayrollPolicy
        exclude = ["created_by", "updated_by"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_late_tiers(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError("A list of tiers.")
        seen = set()
        for tier in value:
            if not isinstance(tier, dict) or "from_minutes" not in tier or "days" not in tier:
                raise serializers.ValidationError("Each tier needs 'from_minutes' and 'days'.")
            try:
                minutes, days = int(tier["from_minutes"]), float(tier["days"])
            except (TypeError, ValueError):
                raise serializers.ValidationError("Tier values must be numbers.")
            if minutes <= 0 or days < 0 or minutes in seen:
                raise serializers.ValidationError("Minutes must be positive and unique; days ≥ 0.")
            seen.add(minutes)
        return sorted(({"from_minutes": int(t["from_minutes"]), "days": float(t["days"])} for t in value),
                      key=lambda t: t["from_minutes"])

    def validate(self, attrs):
        for field in ("daily_rate_divisor", "hourly_rate_divisor"):
            if field in attrs and attrs[field] <= 0:
                raise serializers.ValidationError({field: "Must be greater than zero."})
        is_default = attrs.get("is_default", getattr(self.instance, "is_default", False))
        is_active = attrs.get("is_active", getattr(self.instance, "is_active", True))
        if is_default and not is_active:
            raise serializers.ValidationError({"is_active": "The default policy cannot be inactive."})
        if self.instance is not None and self.instance.is_default and attrs.get("is_default") is False:
            raise serializers.ValidationError({"is_default": "Make another policy the default instead."})
        return attrs


class StructureAssignSerializer(serializers.Serializer):
    employees = serializers.ListField(child=serializers.UUIDField(), required=False, default=list)
    departments = serializers.ListField(child=serializers.UUIDField(), required=False, default=list)
    effective_from = serializers.DateField()

    def validate(self, attrs):
        if not attrs["employees"] and not attrs["departments"]:
            raise serializers.ValidationError("Choose at least one employee or department.")
        return attrs


class PolicyAssignSerializer(serializers.Serializer):
    employees = serializers.ListField(child=serializers.UUIDField(), required=False, default=list)
    departments = serializers.ListField(child=serializers.UUIDField(), required=False, default=list)

    def validate(self, attrs):
        if not attrs["employees"] and not attrs["departments"]:
            raise serializers.ValidationError("Choose at least one employee or department.")
        return attrs


class LoanInstallmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = LoanInstallment
        fields = ["id", "year", "month", "amount", "is_paid", "payslip"]


class LoanSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.user.get_full_name", read_only=True)
    installments = LoanInstallmentSerializer(source="installment_set", many=True, read_only=True)
    paid_amount = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    remaining_amount = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = Loan
        fields = [
            "id", "employee", "employee_name", "request", "amount", "installments_count",
            "start_year", "start_month", "status", "notes", "paid_amount", "remaining_amount",
            "installments", "created_at",
        ]
        read_only_fields = ["id", "request", "status", "created_at"]
