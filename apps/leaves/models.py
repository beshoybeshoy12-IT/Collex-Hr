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
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "leaves_leave_type"

    def __str__(self):
        return self.name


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

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="leave_requests")
    leave_type = models.ForeignKey(LeaveType, on_delete=models.PROTECT)
    start_date = models.DateField()
    end_date = models.DateField()
    total_days = models.DecimalField(max_digits=5, decimal_places=1)
    reason = models.TextField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="reviewed_leaves")
    review_date = models.DateTimeField(null=True, blank=True)
    review_remarks = models.TextField(blank=True)
    attachment = models.FileField(upload_to="leaves/attachments/", null=True, blank=True)

    class Meta:
        db_table = "leaves_leave_request"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.employee.employee_id} | {self.leave_type.name} | {self.start_date} to {self.end_date}"
