"""Leave Management Models."""
from django.conf import settings
from django.db import models
from apps.core.models import TimeStampedModel
from apps.employees.models import Employee


class LeaveType(TimeStampedModel):
    """Types of leave (Annual, Sick, Maternity, etc.)."""
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=10, unique=True)
    max_days_per_year = models.PositiveIntegerField(default=21)
    is_paid = models.BooleanField(default=True)
    is_carry_forward = models.BooleanField(default=False)
    max_carry_forward_days = models.PositiveIntegerField(default=0)
    applicable_gender = models.CharField(
        max_length=10,
        choices=[("", "Everyone"), ("MALE", "Male only"), ("FEMALE", "Female only")],
        blank=True,
        default="",
        help_text="e.g. maternity leave applies to female employees only",
    )
    requires_attachment = models.BooleanField(
        default=False, help_text="e.g. sick leave needs a medical report"
    )
    min_notice_days = models.PositiveIntegerField(
        default=0, help_text="Days in advance the request must be submitted (0 = same day allowed)"
    )
    requires_substitute = models.BooleanField(
        default=False, help_text="The employee must name an acting employee (القائم بالعمل) for this leave"
    )
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "leaves_leave_type"

    def __str__(self):
        return self.name

    def applies_to(self, employee):
        return not self.applicable_gender or not employee.gender or employee.gender == self.applicable_gender

    @classmethod
    def for_employee(cls, employee, qs=None):
        """Leave types the employee is eligible for."""
        from django.db.models import Q

        qs = cls.objects.all() if qs is None else qs
        if employee is None or not employee.gender:
            return qs
        return qs.filter(Q(applicable_gender="") | Q(applicable_gender=employee.gender))


class LeaveBalance(TimeStampedModel):
    """Tracks leave balance per employee per leave type per year."""
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="leave_balances")
    leave_type = models.ForeignKey(LeaveType, on_delete=models.CASCADE)
    year = models.PositiveIntegerField()
    total_allocated = models.DecimalField(max_digits=5, decimal_places=1, default=0)
    total_used = models.DecimalField(max_digits=5, decimal_places=1, default=0)
    total_remaining = models.DecimalField(max_digits=5, decimal_places=1, default=0)
    carried_forward = models.DecimalField(max_digits=5, decimal_places=1, default=0)

    class Meta:
        db_table = "leaves_leave_balance"
        unique_together = ["employee", "leave_type", "year"]

    def __str__(self):
        return f"{self.employee.employee_id} | {self.leave_type.name} | {self.year}"


class LeaveRequest(TimeStampedModel):
    """Employee leave request with approval workflow."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        MANAGER_APPROVED = "MANAGER_APPROVED", "Manager Approved"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        CANCELLED = "CANCELLED", "Cancelled"

    class SubstituteStatus(models.TextChoices):
        NONE = "", "No acting employee"
        PENDING = "PENDING", "Waiting for their answer"
        ACCEPTED = "ACCEPTED", "Accepted"
        DECLINED = "DECLINED", "Declined"

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="leave_requests")
    # the colleague who covers the work during the leave (apps/leaves/acting.py)
    substitute = models.ForeignKey(
        Employee, on_delete=models.SET_NULL, null=True, blank=True, related_name="covering_leaves",
    )
    substitute_status = models.CharField(max_length=10, choices=SubstituteStatus.choices, blank=True, default="")
    substitute_responded_at = models.DateTimeField(null=True, blank=True)
    substitute_note = models.CharField(max_length=500, blank=True)
    leave_type = models.ForeignKey(LeaveType, on_delete=models.PROTECT)
    start_date = models.DateField()
    end_date = models.DateField()
    is_half_day = models.BooleanField(default=False, help_text="Half a day (start_date must equal end_date)")
    total_days = models.DecimalField(
        max_digits=5, decimal_places=1, help_text="Working days requested (computed by the server)"
    )
    reason = models.TextField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    manager_approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="manager_approved_leaves",
    )
    manager_approved_at = models.DateTimeField(null=True, blank=True)
    # how far up the manager chain the request has been escalated (apps/employees/hierarchy.py)
    escalation_level = models.PositiveSmallIntegerField(default=0)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="reviewed_leaves")
    review_date = models.DateTimeField(null=True, blank=True)
    review_remarks = models.TextField(blank=True)
    attachment = models.FileField(upload_to="leaves/attachments/", null=True, blank=True)

    class Meta:
        db_table = "leaves_leave_request"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.employee.employee_id} | {self.leave_type.name} | {self.start_date} to {self.end_date}"
