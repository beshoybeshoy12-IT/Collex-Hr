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
from decimal import Decimal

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
    approved_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    total_employer_cost = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, help_text="Gross + employer insurance share"
    )
    errors = models.JSONField(default=list, blank=True, help_text="Employees skipped during generation")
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
    overtime_hours = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    overtime_pay = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    contract_salary = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, help_text="Full monthly base before attendance deductions"
    )
    unpaid_days = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    absence_deduction = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    late_deduction = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    loan_deduction = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    insurance_employee = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    insurance_employer = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    late_minutes = models.PositiveIntegerField(default=0)
    policy = models.ForeignKey(
        "payroll.PayrollPolicy", on_delete=models.SET_NULL, null=True, blank=True, related_name="payslips"
    )
    policy_name = models.CharField(max_length=150, blank=True)
    rest_day_overtime_hours = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    paid_leave_days = models.DecimalField(max_digits=5, decimal_places=1, default=0)
    unpaid_leave_days = models.DecimalField(max_digits=5, decimal_places=1, default=0)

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


class PayrollPolicy(TimeStampedModel):
    """
    لائحة الأجور — the company rules for a group of employees: how a day / hour
    is valued, overtime rates, absence and lateness penalties, and whether
    insurance and salary tax apply. Each employee follows one policy
    (Employee.payroll_policy); employees without one follow the default policy.

    Statutory numbers that are the same for everyone (insurance rates and wage
    limits, tax brackets) live in PayrollSettings.
    """

    class RateBase(models.TextChoices):
        BASIC = "BASIC", "Basic salary"
        TOTAL = "TOTAL", "Total salary (basic + fixed allowances)"

    class LatePenaltyMode(models.TextChoices):
        NONE = "NONE", "No deduction"
        HALF_DAY_OVER_LIMIT = "HALF_DAY_OVER_LIMIT", "Fixed days when monthly late minutes exceed the allowance"
        PER_MINUTE = "PER_MINUTE", "Every late/early minute beyond the allowance"
        TIERED = "TIERED", "Per late day, by tiers (Egyptian penalty schedule)"

    DEFAULT_LATE_TIERS = [
        {"from_minutes": 15, "days": 0.25},
        {"from_minutes": 30, "days": 0.5},
        {"from_minutes": 60, "days": 1},
    ]

    name = models.CharField(max_length=150, unique=True)
    description = models.TextField(blank=True)
    is_default = models.BooleanField(default=False, help_text="Applies to employees without a policy")
    is_active = models.BooleanField(default=True)

    # Wage value of a day / hour
    rate_base = models.CharField(max_length=10, choices=RateBase.choices, default=RateBase.BASIC)
    daily_rate_divisor = models.DecimalField(
        max_digits=5, decimal_places=2, default=30, help_text="Daily wage = monthly wage / this (Egypt: 30)"
    )
    hourly_rate_divisor = models.DecimalField(
        max_digits=6, decimal_places=2, default=240, help_text="Hourly wage = monthly wage / this (30 × 8)"
    )

    # Overtime (Labour Law 12/2003 art. 85: ≥ 35 % by day, ≥ 70 % by night, double on rest days)
    overtime_multiplier = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal("1.35"))
    rest_day_multiplier = models.DecimalField(
        max_digits=4, decimal_places=2, default=Decimal("2.00"), help_text="Work on a weekly rest day or holiday"
    )

    # Absence
    deduct_absences = models.BooleanField(default=True)
    absence_penalty_days = models.DecimalField(
        max_digits=4, decimal_places=2, default=1, help_text="Days deducted for each unexcused absence day"
    )

    # Lateness
    late_penalty_mode = models.CharField(
        max_length=30, choices=LatePenaltyMode.choices, default=LatePenaltyMode.TIERED
    )
    late_allowance_minutes = models.PositiveIntegerField(
        default=120, help_text="Late + early-exit minutes tolerated per month (fixed / per-minute modes)"
    )
    late_penalty_days = models.DecimalField(
        max_digits=4, decimal_places=2, default=Decimal("0.5"), help_text="Days deducted in fixed mode"
    )
    late_tiers = models.JSONField(
        default=list, blank=True,
        help_text='Tiered mode: [{"from_minutes": 15, "days": 0.25}, …] — the highest matching tier applies per day',
    )
    late_forgiven_times = models.PositiveSmallIntegerField(
        default=0, help_text="Tiered mode: first N late days of the month are not penalised"
    )

    # Statutory items this group is subject to
    apply_social_insurance = models.BooleanField(default=True, help_text="Only for employees flagged is_insured")
    apply_income_tax = models.BooleanField(
        default=False, help_text="Egyptian salary tax. Review the statutory brackets before enabling."
    )

    class Meta:
        db_table = "payroll_policy"
        ordering = ["-is_default", "name"]
        verbose_name_plural = "Payroll policies"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.is_default:
            PayrollPolicy.objects.exclude(pk=self.pk).filter(is_default=True).update(is_default=False)

    @classmethod
    def default(cls):
        policy = cls.objects.filter(is_default=True).first() or cls.objects.order_by("created_at").first()
        if policy is None:
            policy = cls.objects.create(name="General policy", is_default=True, late_tiers=cls.DEFAULT_LATE_TIERS)
            policy.refresh_from_db()
        return policy

    @classmethod
    def for_employee(cls, employee, default=None):
        policy = getattr(employee, "payroll_policy", None)
        if policy is not None and policy.is_active:
            return policy
        return default or cls.default()


class PayrollSettings(TimeStampedModel):
    """
    Statutory payroll figures, the same for every employee (single row — use
    PayrollSettings.load()). They change yearly in Egypt — review every January.
    Company rules per employee group live in PayrollPolicy.
    """

    # Social insurance (Law 148/2019)
    insurance_employee_rate = models.DecimalField(max_digits=5, decimal_places=2, default=11)
    insurance_employer_rate = models.DecimalField(max_digits=5, decimal_places=2, default=18.75)
    insurance_min_wage = models.DecimalField(max_digits=12, decimal_places=2, default=2300)
    insurance_max_wage = models.DecimalField(max_digits=12, decimal_places=2, default=14500)

    # Income tax (Law 91/2005 as amended)
    personal_exemption_annual = models.DecimalField(max_digits=12, decimal_places=2, default=20000)
    tax_brackets = models.JSONField(
        default=list,
        blank=True,
        help_text='Annual brackets: [{"up_to": 40000, "rate": 0}, …, {"up_to": null, "rate": 27.5}]',
    )

    class Meta:
        db_table = "payroll_settings"
        verbose_name = "Statutory payroll settings"
        verbose_name_plural = "Statutory payroll settings"

    DEFAULT_BRACKETS = [
        {"up_to": 40000, "rate": 0},
        {"up_to": 55000, "rate": 10},
        {"up_to": 70000, "rate": 15},
        {"up_to": 200000, "rate": 20},
        {"up_to": 400000, "rate": 22.5},
        {"up_to": 1200000, "rate": 25},
        {"up_to": None, "rate": 27.5},
    ]

    @classmethod
    def load(cls):
        obj = cls.objects.order_by("created_at").first()
        if obj is None:
            obj = cls.objects.create(tax_brackets=cls.DEFAULT_BRACKETS)
            obj.refresh_from_db()  # turn float defaults into Decimals
        return obj


class Loan(TimeStampedModel):
    """Salary advance / loan repaid by monthly payroll deductions."""

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        PAID = "PAID", "Fully repaid"
        CANCELLED = "CANCELLED", "Cancelled"

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="loans")
    request = models.OneToOneField(
        "hr_requests.EmployeeRequest", on_delete=models.SET_NULL, null=True, blank=True, related_name="loan"
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    installments_count = models.PositiveSmallIntegerField(default=1)
    start_year = models.PositiveIntegerField()
    start_month = models.PositiveIntegerField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    notes = models.TextField(blank=True)

    class Meta:
        db_table = "payroll_loan"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.employee.employee_id} loan {self.amount} ({self.status})"

    @property
    def paid_amount(self):
        return sum((i.amount for i in self.installment_set.filter(is_paid=True)), 0)

    @property
    def remaining_amount(self):
        return self.amount - self.paid_amount


class LoanInstallment(TimeStampedModel):
    loan = models.ForeignKey(Loan, on_delete=models.CASCADE, related_query_name="installment",
                             related_name="installment_set")
    year = models.PositiveIntegerField()
    month = models.PositiveIntegerField()
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    is_paid = models.BooleanField(default=False)
    payslip = models.ForeignKey(Payslip, on_delete=models.SET_NULL, null=True, blank=True, related_name="loan_installments")

    class Meta:
        db_table = "payroll_loan_installment"
        ordering = ["year", "month"]
        unique_together = ["loan", "year", "month"]
