"""
Employee self-service requests (أذونات / مأموريات / تصحيح بصمة / سلف / شهادات).

All request types share one model and one approval workflow; type-specific
fields are validated by the serializer and applied by services on approval.
"""

from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel
from apps.employees.models import Employee


class EmployeeRequest(TimeStampedModel):
    class RequestType(models.TextChoices):
        PERMISSION = "PERMISSION", "Permission (late arrival / early leave / short exit)"
        MISSION = "MISSION", "Business mission"
        WORK_FROM_HOME = "WORK_FROM_HOME", "Work from home"
        ATTENDANCE_CORRECTION = "ATTENDANCE_CORRECTION", "Attendance correction"
        SALARY_ADVANCE = "SALARY_ADVANCE", "Salary advance / loan"
        SALARY_INCREASE = "SALARY_INCREASE", "Salary increase"
        SALARY_CERTIFICATE = "SALARY_CERTIFICATE", "Salary certificate"
        EXPERIENCE_LETTER = "EXPERIENCE_LETTER", "Experience letter"
        OTHER = "OTHER", "Other"

    class PermissionKind(models.TextChoices):
        LATE_ARRIVAL = "LATE_ARRIVAL", "Late arrival"
        EARLY_LEAVE = "EARLY_LEAVE", "Early leave"
        MID_DAY = "MID_DAY", "Short exit during the day"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        MANAGER_APPROVED = "MANAGER_APPROVED", "Manager approved"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        CANCELLED = "CANCELLED", "Cancelled"

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="hr_requests")
    request_type = models.CharField(max_length=30, choices=RequestType.choices, db_index=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)

    # ─── Dates / times (permission, mission, WFH, correction) ─────────────
    start_date = models.DateField(null=True, blank=True, db_index=True)
    end_date = models.DateField(null=True, blank=True)
    from_time = models.TimeField(null=True, blank=True)
    to_time = models.TimeField(null=True, blank=True)
    permission_kind = models.CharField(max_length=20, choices=PermissionKind.choices, blank=True)
    duration_minutes = models.PositiveIntegerField(default=0, help_text="Computed for permissions")

    # ─── Attendance correction ────────────────────────────────────────────
    corrected_check_in = models.DateTimeField(null=True, blank=True)
    corrected_check_out = models.DateTimeField(null=True, blank=True)

    # ─── Mission ──────────────────────────────────────────────────────────
    destination = models.CharField(max_length=255, blank=True)

    # ─── Salary advance / increase (monthly increase; start_date = effective from)
    amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    installments = models.PositiveSmallIntegerField(default=1)

    # ─── Letters ──────────────────────────────────────────────────────────
    addressed_to = models.CharField(max_length=255, blank=True, help_text="e.g. the bank / embassy name")

    # ─── Common ───────────────────────────────────────────────────────────
    reason = models.TextField(blank=True)
    attachment = models.FileField(upload_to="requests/attachments/", null=True, blank=True)
    result_file = models.FileField(
        upload_to="requests/results/", null=True, blank=True,
        help_text="Generated letter / certificate delivered to the employee",
    )

    # ─── Workflow ─────────────────────────────────────────────────────────
    manager_approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="manager_approved_requests",
    )
    manager_approved_at = models.DateTimeField(null=True, blank=True)
    # how far up the manager chain the request has been escalated (apps/employees/hierarchy.py)
    escalation_level = models.PositiveSmallIntegerField(default=0)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="reviewed_requests",
    )
    review_date = models.DateTimeField(null=True, blank=True)
    review_remarks = models.TextField(blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "hr_requests_request"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["employee", "request_type", "status"])]

    def __str__(self):
        return f"{self.employee.employee_id} | {self.get_request_type_display()} | {self.status}"

    # Types approved finally by the direct manager (HR may also approve)
    MANAGER_FINAL = {RequestType.PERMISSION, RequestType.MISSION, RequestType.WORK_FROM_HOME}
    # Types that skip the manager and go straight to HR
    HR_ONLY = {RequestType.SALARY_CERTIFICATE, RequestType.EXPERIENCE_LETTER, RequestType.SALARY_ADVANCE}
