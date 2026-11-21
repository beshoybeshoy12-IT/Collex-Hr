"""
Employee Management Models.

Handles employee profiles, departments, designations, and employment history.
"""

from apps.core.language import localized
import re

from django.conf import settings
from django.db import models

from apps.core.models import SoftDeleteModel, TimeStampedModel


class Company(SoftDeleteModel):
    """Company details."""
    name = models.CharField(max_length=255)
    registration_number = models.CharField(max_length=50, unique=True)
    address = models.TextField(blank=True)

    class Meta:
        db_table = "employees_company"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Department(TimeStampedModel):
    """
    A unit of the organisation tree: sector (قطاع) → directorate (إدارة) →
    department (قسم). Its head approves for the people under it; see
    apps/employees/hierarchy.py for the approval chain.
    """

    class Kind(models.TextChoices):
        SECTOR = "SECTOR", "Sector"
        DIRECTORATE = "DIRECTORATE", "Directorate"
        DEPARTMENT = "DEPARTMENT", "Department"

    # higher number = higher in the tree
    RANK = {"SECTOR": 3, "DIRECTORATE": 2, "DEPARTMENT": 1}

    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="departments",
        null=True,
        blank=True,
    )

    name = models.CharField(max_length=150, unique=True)
    name_en = models.CharField(max_length=150, blank=True, help_text="Optional English name, shown when the dashboard is in English.")
    code = models.CharField(max_length=20, unique=True, db_index=True)
    description = models.TextField(blank=True)
    head = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="headed_departments",
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sub_departments",
    )
    kind = models.CharField(max_length=12, choices=Kind.choices, default=Kind.DEPARTMENT, db_index=True)
    # late requests of the people in this unit go up the tree (SystemSettings decides how late)
    escalation_enabled = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    # No longer decides anything (web access is per account, User.web_enabled); kept for history.
    is_hr = models.BooleanField(default=False, help_text="Legacy flag, not used.")

    class Meta:
        db_table = "employees_department"
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.code})"

    @property
    def display_name(self):
        return localized(self.name, self.name_en)


class JobGrade(TimeStampedModel):
    """
    A job level the company names itself ("Top management", "Senior specialist"…).
    `rank` only orders them (1 = highest); HR moves them up and down, never types it.
    """

    name = models.CharField(max_length=100, unique=True)
    name_en = models.CharField(max_length=100, blank=True, help_text="Optional English name, shown when the dashboard is in English.")
    description = models.TextField(blank=True)
    # the pay band of the level (ISO 30414: pay is compared within a level); both optional
    salary_min = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    salary_max = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    rank = models.PositiveIntegerField(default=0, db_index=True)

    class Meta:
        db_table = "employees_job_grade"
        ordering = ["rank", "name"]

    def __str__(self):
        return self.name

    @property
    def display_name(self):
        return localized(self.name, self.name_en)


class Designation(TimeStampedModel):
    """Job title / designation."""

    title = models.CharField(max_length=150, unique=True)
    title_en = models.CharField(max_length=150, blank=True, help_text="Optional English title, shown when the dashboard is in English.")
    grade = models.ForeignKey(
        JobGrade, on_delete=models.PROTECT, null=True, blank=True, related_name="designations",
        help_text="The job level of this title (optional).",
    )
    description = models.TextField(blank=True)
    # the job description (ISO 9001 5.3 / 7.2): what the role answers for, and what it takes
    responsibilities = models.TextField(blank=True)
    qualifications = models.TextField(blank=True)

    class Meta:
        db_table = "employees_designation"
        ordering = ["grade__rank", "title"]

    def __str__(self):
        return self.title

    @property
    def display_title(self):
        return localized(self.title, self.title_en)


NUMBER_DIGITS = 5
_CODE = re.compile(r"^(?:[A-Za-z0-9_]+-)?0*(\d{1,12})$")


def employee_code(unit_code, number) -> str:
    return f"{unit_code}-{number}" if unit_code and number else (number or "")


def parse_employee_number(value):
    """"ITD-00042", "00042" or "42" → "00042" (any unit prefix, old ones too); None if it is not a code."""
    m = _CODE.match((value or "").strip())
    return m.group(1).zfill(NUMBER_DIGITS) if m else None


def next_employee_number() -> str:
    """The next free number after the highest one ever given (archived employees included)."""
    used = [int(v) for v in Employee.objects.values_list("employee_id", flat=True) if v and v.isdigit()]
    return str(max(used, default=0) + 1).zfill(NUMBER_DIGITS)


class Employee(SoftDeleteModel):
    """
    Employee profile linked to a User account.

    Contains all HR-relevant fields: personal info, employment details,
    department, designation, and salary structure reference.
    """

    class EmploymentStatus(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        ON_LEAVE = "ON_LEAVE", "On Leave"
        PROBATION = "PROBATION", "Probation"
        SUSPENDED = "SUSPENDED", "Suspended"
        TERMINATED = "TERMINATED", "Terminated"
        RESIGNED = "RESIGNED", "Resigned"

    class EmploymentType(models.TextChoices):
        FULL_TIME = "FULL_TIME", "Full Time"
        PART_TIME = "PART_TIME", "Part Time"
        CONTRACT = "CONTRACT", "Contract"
        INTERN = "INTERN", "Intern"
        FREELANCE = "FREELANCE", "Freelance"

    class Gender(models.TextChoices):
        MALE = "MALE", "Male"
        FEMALE = "FEMALE", "Female"

    # ─── Relationships ─────────────────────────────────────────────────────
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="employee_profile",
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="employees",
    )
    # empty = "no job assigned": deleting a job leaves its holders here until HR picks a new one
    designation = models.ForeignKey(
        Designation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employees",
    )
    reports_to = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="direct_reports",
    )

    # ─── Financial ─────────────────────────────────────────────────────────
    base_salary = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0.00,
        help_text="Base salary for the employee"
    )
    shift = models.ForeignKey(
        "attendance.Shift",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employees",
    )
    payroll_policy = models.ForeignKey(
        "payroll.PayrollPolicy",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employees",
        help_text="Empty = the default payroll policy",
    )

    # ─── Employee Info ─────────────────────────────────────────────────────
    # the permanent employee number (00042): given once, never changes, never reused.
    # Shown as "<unit code>-<number>" (see `code`), so a transfer changes only what is shown.
    employee_id = models.CharField(
        max_length=20,
        unique=True,
        db_index=True,
        help_text="Permanent employee number (e.g. 00042), assigned automatically",
    )
    phone_number = models.CharField(max_length=20, blank=True)
    emergency_contact = models.CharField(max_length=20, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(
        max_length=10,
        choices=Gender.choices,
        blank=True,
    )
    # null (not "") when empty, otherwise two employees without an ID collide on UNIQUE
    national_id = models.CharField(max_length=30, blank=True, null=True, unique=True)
    address = models.TextField(blank=True)
    profile_picture = models.ImageField(
        upload_to="employees/profile_pics/",
        null=True,
        blank=True,
    )

    # ─── Employment Details ────────────────────────────────────────────────
    date_of_joining = models.DateField()
    date_of_leaving = models.DateField(null=True, blank=True)
    employment_status = models.CharField(
        max_length=20,
        choices=EmploymentStatus.choices,
        default=EmploymentStatus.ACTIVE,
        db_index=True,
    )
    employment_type = models.CharField(
        max_length=20,
        choices=EmploymentType.choices,
        default=EmploymentType.FULL_TIME,
    )

    # ─── Biometric ─────────────────────────────────────────────────────────
    biometric_id = models.CharField(
        max_length=50,
        blank=True,
        unique=True,
        null=True,
        help_text="ID registered on the biometric device",
    )

    # ─── Mobile Attendance ─────────────────────────────────────────────────
    work_locations = models.ManyToManyField(
        "attendance.WorkLocation",
        blank=True,
        related_name="employees",
        help_text="Sites where this employee may punch from the mobile app. "
        "Empty = any active site.",
    )
    remote_punch_allowed = models.BooleanField(
        default=False,
        help_text="Allow mobile punches from anywhere (field staff / remote workers).",
    )
    attendance_exempt = models.BooleanField(
        default=False,
        help_text="Not required to punch (e.g. senior management). Never auto-marked absent; "
        "payroll does not deduct absences.",
    )

    # ─── Bank Details ──────────────────────────────────────────────────────
    bank_name = models.CharField(max_length=100, blank=True)
    bank_account_number = models.CharField(max_length=50, blank=True)
    bank_branch = models.CharField(max_length=100, blank=True)

    # ─── Social Insurance & Tax (Egypt) ────────────────────────────────────
    social_insurance_number = models.CharField(max_length=30, blank=True)
    is_insured = models.BooleanField(
        default=False, help_text="Subject to social insurance deductions"
    )
    insurable_wage = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Monthly insurable wage. Empty = use base salary (clamped to legal min/max).",
    )
    is_tax_exempt = models.BooleanField(default=False)

    class Meta:
        db_table = "employees_employee"
        ordering = ["employee_id"]
        indexes = [
            models.Index(fields=["employment_status", "department"]),
            models.Index(fields=["biometric_id"]),
        ]

    def __str__(self):
        return f"{self.code} - {self.user.get_full_name()}"

    @property
    def code(self) -> str:
        """The employee code as shown everywhere: the current unit's code + the permanent number (ITD-00042)."""
        return employee_code(self.department.code if self.department_id else None, self.employee_id)

    def save(self, *args, **kwargs):
        # Normalise blank unique identifiers to NULL
        if not self.national_id:
            self.national_id = None
        if not self.biometric_id:
            self.biometric_id = None
        super().save(*args, **kwargs)

    @property
    def full_name(self):
        return self.user.get_full_name()

    @property
    def email(self):
        return self.user.email

    @property
    def department_name(self):
        return self.department.display_name if self.department_id else ""

    @property
    def designation_title(self):
        return self.designation.display_title if self.designation_id else ""


class EmployeeDocument(TimeStampedModel):
    """Scanned employee document with optional expiry tracking."""

    class DocType(models.TextChoices):
        NATIONAL_ID = "NATIONAL_ID", "National ID"
        PASSPORT = "PASSPORT", "Passport"
        CONTRACT = "CONTRACT", "Employment contract"
        CERTIFICATE = "CERTIFICATE", "Certificate / Degree"
        MEDICAL = "MEDICAL", "Medical"
        DRIVING_LICENSE = "DRIVING_LICENSE", "Driving license"
        MILITARY = "MILITARY", "Military status"
        WORK_PERMIT = "WORK_PERMIT", "Work permit"
        OTHER = "OTHER", "Other"

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="documents")
    doc_type = models.CharField(max_length=20, choices=DocType.choices, default=DocType.OTHER)
    title = models.CharField(max_length=200)
    file = models.FileField(upload_to="employees/documents/", null=True, blank=True)
    document_number = models.CharField(max_length=100, blank=True)
    issue_date = models.DateField(null=True, blank=True)
    expiry_date = models.DateField(null=True, blank=True, db_index=True)
    notes = models.TextField(blank=True)
    visible_to_employee = models.BooleanField(default=True)
    expiry_notified_at = models.DateField(
        null=True, blank=True, help_text="When the upcoming-expiry warning was sent"
    )

    class Meta:
        db_table = "employees_document"
        ordering = ["expiry_date", "title"]

    def __str__(self):
        return f"{self.employee.employee_id} | {self.title}"


class EmployeeAction(TimeStampedModel):
    """
    Administrative / disciplinary action on an employee: referral to investigation,
    precautionary suspension, penalties (Egyptian labour-law scale), rewards and
    end of service. Effects (status, payroll, attendance, login) live in
    apps/employees/actions.py.
    """

    class ActionType(models.TextChoices):
        INVESTIGATION = "INVESTIGATION", "Referral to investigation"
        PRECAUTIONARY_SUSPENSION = "PRECAUTIONARY_SUSPENSION", "Precautionary suspension"
        NOTICE = "NOTICE", "Notice"
        WARNING = "WARNING", "Written warning"
        DEDUCTION = "DEDUCTION", "Pay deduction"
        SUSPENSION = "SUSPENSION", "Suspension from work"
        RAISE_POSTPONEMENT = "RAISE_POSTPONEMENT", "Annual raise postponed / reduced"
        PROMOTION_POSTPONEMENT = "PROMOTION_POSTPONEMENT", "Promotion postponed"
        REWARD = "REWARD", "Reward / bonus"
        PROMOTION = "PROMOTION", "Promotion"
        TRANSFER = "TRANSFER", "Transfer"
        DEMOTION = "DEMOTION", "Demotion to the level directly below"
        TERMINATION = "TERMINATION", "End of service"

    class Status(models.TextChoices):
        OPEN = "OPEN", "In progress"
        CLOSED = "CLOSED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    class Outcome(models.TextChoices):
        CLEARED = "CLEARED", "Cleared (case dismissed)"
        PENALIZED = "PENALIZED", "Penalty imposed"

    class TerminationReason(models.TextChoices):
        RESIGNATION = "RESIGNATION", "Resignation"
        END_OF_CONTRACT = "END_OF_CONTRACT", "End of contract"
        DISMISSAL = "DISMISSAL", "Dismissal"
        MUTUAL = "MUTUAL", "Mutual agreement"
        RETIREMENT = "RETIREMENT", "Retirement"
        DEATH = "DEATH", "Death"
        OTHER = "OTHER", "Other"

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="actions")
    action_type = models.CharField(max_length=30, choices=ActionType.choices, db_index=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.CLOSED, db_index=True)
    reference = models.CharField(max_length=20, unique=True)
    action_date = models.DateField(help_text="Date of the decision / referral")
    subject = models.CharField(max_length=255, help_text="Violation or reason")
    details = models.TextField(blank=True)
    parent = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="children",
        help_text="The investigation this suspension / penalty belongs to",
    )

    # Suspension period; for TERMINATION end_date is the last working day
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    pay_percent = models.PositiveSmallIntegerField(default=100, help_text="Pay kept during a suspension")
    # Deduction (days of pay) / reward (amount), charged in payroll_month (1st of the month)
    days = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    payroll_month = models.DateField(null=True, blank=True)

    # Investigation
    investigation_at = models.DateTimeField(null=True, blank=True)
    investigator = models.CharField(max_length=150, blank=True)
    outcome = models.CharField(max_length=20, choices=Outcome.choices, blank=True)
    outcome_notes = models.TextField(blank=True)

    # Promotion (from start_date): new job title, optionally department / basic salary
    new_designation = models.ForeignKey(
        Designation, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    new_department = models.ForeignKey(Department, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    new_salary = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    previous_designation = models.ForeignKey(
        Designation, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    previous_department = models.ForeignKey(
        Department, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    previous_salary = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    salary_record = models.ForeignKey(
        "payroll.EmployeeSalary", on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
        help_text="Salary assignment created by this promotion (removed if it is cancelled)",
    )
    role_applied = models.BooleanField(default=False, help_text="Job title / department already changed")

    # End of service
    termination_reason = models.CharField(max_length=20, choices=TerminationReason.choices, blank=True)
    disable_login = models.BooleanField(default=True)

    # Employment status to restore when a suspension ends / a termination is cancelled
    previous_status = models.CharField(max_length=20, blank=True)
    visible_to_employee = models.BooleanField(default=True)
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    closed_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.TextField(blank=True)

    class Meta:
        db_table = "employees_action"
        ordering = ["-action_date", "-created_at"]
        indexes = [models.Index(fields=["employee", "action_type", "status"])]

    def __str__(self):
        return f"{self.reference} | {self.employee.employee_id} | {self.action_type}"
