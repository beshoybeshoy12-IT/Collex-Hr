"""
Employee Management Models.

Handles employee profiles, departments, designations, and employment history.
"""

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
    """Company department/division."""

    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="departments",
        null=True,
        blank=True,
    )

    name = models.CharField(max_length=150, unique=True)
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
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "employees_department"
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.code})"


class Designation(TimeStampedModel):
    """Job title / designation."""

    title = models.CharField(max_length=150, unique=True)
    level = models.PositiveIntegerField(
        help_text="Hierarchy level (1 = highest)",
        default=5,
    )
    description = models.TextField(blank=True)

    class Meta:
        db_table = "employees_designation"
        ordering = ["level", "title"]

    def __str__(self):
        return self.title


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
    designation = models.ForeignKey(
        Designation,
        on_delete=models.PROTECT,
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

    # ─── Employee Info ─────────────────────────────────────────────────────
    employee_id = models.CharField(
        max_length=20,
        unique=True,
        db_index=True,
        help_text="Company-assigned employee ID (e.g., EMP-0001)",
    )
    phone_number = models.CharField(max_length=20, blank=True)
    emergency_contact = models.CharField(max_length=20, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(
        max_length=10,
        choices=Gender.choices,
        blank=True,
    )
    national_id = models.CharField(max_length=30, blank=True, unique=True)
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

    # ─── Bank Details ──────────────────────────────────────────────────────
    bank_name = models.CharField(max_length=100, blank=True)
    bank_account_number = models.CharField(max_length=50, blank=True)
    bank_branch = models.CharField(max_length=100, blank=True)

    class Meta:
        db_table = "employees_employee"
        ordering = ["employee_id"]
        indexes = [
            models.Index(fields=["employment_status", "department"]),
            models.Index(fields=["biometric_id"]),
        ]

    def __str__(self):
        return f"{self.employee_id} - {self.user.get_full_name()}"

    @property
    def full_name(self):
        return self.user.get_full_name()

    @property
    def email(self):
        return self.user.email
