"""
Payroll Engine Models.

Architecture: Net Salary = Base + Allowances - Deductions - Taxes

Models:
  - SalaryStructure: Template defining components for a designation/level
  - SalaryComponent: Individual allowance/deduction definitions
  - EmployeeSalary: Employee-specific salary assignment
  - PayrollRun: Monthly payroll batch
  - Payslip: Individual employee payslip with line items
"""
from django.conf import settings
from django.db import models
from apps.core.models import TimeStampedModel
from apps.employees.models import Employee


class SalaryComponent(TimeStampedModel):
    """A named salary component (e.g., HRA, Transport, Tax, Insurance)."""

    class ComponentType(models.TextChoices):
        EARNING = "EARNING", "Earning / Allowance"
        DEDUCTION = "DEDUCTION", "Deduction"
        TAX = "TAX", "Tax"

    class CalculationMethod(models.TextChoices):
        FIXED = "FIXED", "Fixed Amount"
        PERCENTAGE = "PERCENTAGE", "Percentage of Base"

    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=20, unique=True, db_index=True)
    component_type = models.CharField(max_length=20, choices=ComponentType.choices)
    calculation_method = models.CharField(max_length=20, choices=CalculationMethod.choices, default=CalculationMethod.FIXED)
    default_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    percentage_of_base = models.DecimalField(max_digits=5, decimal_places=2, default=0, help_text="Used when calculation_method is PERCENTAGE")
    is_taxable = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    description = models.TextField(blank=True)

    class Meta:
        db_table = "payroll_salary_component"
        ordering = ["component_type", "name"]

    def __str__(self):
        return f"{self.name} ({self.code}) - {self.component_type}"


class SalaryStructure(TimeStampedModel):
    """Template that groups salary components for a level/designation."""

    name = models.CharField(max_length=150, unique=True)
    description = models.TextField(blank=True)
    base_salary = models.DecimalField(max_digits=12, decimal_places=2)
    components = models.ManyToManyField(SalaryComponent, through="StructureComponent", related_name="structures")
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "payroll_salary_structure"

    def __str__(self):
        return self.name


class StructureComponent(TimeStampedModel):
    """Links a component to a structure with overridden amounts."""

    structure = models.ForeignKey(SalaryStructure, on_delete=models.CASCADE, related_name="structure_components")
    component = models.ForeignKey(SalaryComponent, on_delete=models.CASCADE)
    override_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, help_text="Override the default. Leave blank to use component default or percentage.")
    override_percentage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)

    class Meta:
        db_table = "payroll_structure_component"
        unique_together = ["structure", "component"]

    def __str__(self):
        return f"{self.structure.name} → {self.component.name}"


class EmployeeSalary(TimeStampedModel):
    """Assigns a salary structure to an employee with effective dates."""

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="salary_assignments")
    salary_structure = models.ForeignKey(SalaryStructure, on_delete=models.PROTECT)
    base_salary = models.DecimalField(max_digits=12, decimal_places=2, help_text="Employee-specific base (can override structure)")
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)
    is_current = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "payroll_employee_salary"
        ordering = ["-effective_from"]

    def __str__(self):
        return f"{self.employee.employee_id} → {self.salary_structure.name}"


class PayrollRun(TimeStampedModel):
    """Monthly payroll batch execution."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PROCESSING = "PROCESSING", "Processing"
        COMPLETED = "COMPLETED", "Completed"
        APPROVED = "APPROVED", "Approved"
        PAID = "PAID", "Paid"
        CANCELLED = "CANCELLED", "Cancelled"

    title = models.CharField(max_length=200)
    year = models.PositiveIntegerField()
    month = models.PositiveIntegerField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT, db_index=True)
    total_gross = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_deductions = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_net = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    employee_count = models.PositiveIntegerField(default=0)
    processed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="approved_payrolls")
    notes = models.TextField(blank=True)

    class Meta:
        db_table = "payroll_run"
        unique_together = ["year", "month"]
        ordering = ["-year", "-month"]

    def __str__(self):
        return f"Payroll {self.year}-{self.month:02d} ({self.status})"


class Payslip(TimeStampedModel):
    """Individual employee payslip within a payroll run."""

    payroll_run = models.ForeignKey(PayrollRun, on_delete=models.CASCADE, related_name="payslips")
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="payslips")
    salary_structure = models.ForeignKey(SalaryStructure, on_delete=models.SET_NULL, null=True)
    base_salary = models.DecimalField(max_digits=12, decimal_places=2)
    gross_salary = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_deductions = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_tax = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    net_salary = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    working_days = models.PositiveIntegerField(default=0)
    present_days = models.PositiveIntegerField(default=0)
    absent_days = models.PositiveIntegerField(default=0)
    overtime_hours = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    overtime_pay = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    class Meta:
        db_table = "payroll_payslip"
        unique_together = ["payroll_run", "employee"]

    def __str__(self):
        return f"Payslip: {self.employee.employee_id} | {self.payroll_run}"


class PayslipLineItem(TimeStampedModel):
    """Individual line item (earning/deduction) on a payslip."""

    payslip = models.ForeignKey(Payslip, on_delete=models.CASCADE, related_name="line_items")
    component = models.ForeignKey(SalaryComponent, on_delete=models.SET_NULL, null=True)
    component_name = models.CharField(max_length=100)
    component_type = models.CharField(max_length=20)
    amount = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        db_table = "payroll_payslip_line_item"

    def __str__(self):
        return f"{self.component_name}: {self.amount}"
