"""Admin for Payroll models."""
from django.contrib import admin
from .models import (
    SalaryComponent, SalaryStructure, StructureComponent,
    EmployeeSalary, PayrollRun, Payslip, PayslipLineItem,
    PayrollPolicy, PayrollSettings, Loan, LoanInstallment,
)


@admin.register(SalaryComponent)
class SalaryComponentAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "component_type", "calculation_method", "default_amount", "is_active")
    list_filter = ("component_type", "is_active")


@admin.register(SalaryStructure)
class SalaryStructureAdmin(admin.ModelAdmin):
    list_display = ("name", "base_salary", "is_active")


@admin.register(StructureComponent)
class StructureComponentAdmin(admin.ModelAdmin):
    list_display = ("structure", "component", "override_amount", "override_percentage")


@admin.register(EmployeeSalary)
class EmployeeSalaryAdmin(admin.ModelAdmin):
    list_display = ("employee", "salary_structure", "base_salary", "effective_from", "is_current")
    list_filter = ("is_current",)


class PayslipLineItemInline(admin.TabularInline):
    model = PayslipLineItem
    extra = 0
    readonly_fields = ("component_name", "component_type", "amount")


@admin.register(PayrollRun)
class PayrollRunAdmin(admin.ModelAdmin):
    list_display = ("title", "year", "month", "status", "employee_count", "total_net")
    list_filter = ("status", "year")


@admin.register(Payslip)
class PayslipAdmin(admin.ModelAdmin):
    list_display = ("employee", "payroll_run", "gross_salary", "total_deductions", "net_salary")
    inlines = [PayslipLineItemInline]


@admin.register(PayrollPolicy)
class PayrollPolicyAdmin(admin.ModelAdmin):
    list_display = ("name", "is_default", "is_active", "late_penalty_mode", "apply_social_insurance", "apply_income_tax")
    list_filter = ("is_active",)


@admin.register(PayrollSettings)
class PayrollSettingsAdmin(admin.ModelAdmin):
    list_display = ("id", "insurance_employee_rate", "insurance_min_wage", "insurance_max_wage", "updated_at")


class LoanInstallmentInline(admin.TabularInline):
    model = LoanInstallment
    extra = 0


@admin.register(Loan)
class LoanAdmin(admin.ModelAdmin):
    list_display = ("employee", "amount", "installments_count", "start_year", "start_month", "status")
    list_filter = ("status",)
    inlines = [LoanInstallmentInline]
