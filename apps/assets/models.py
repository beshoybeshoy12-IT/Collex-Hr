"""Asset Management Models — tracking company assets assigned to employees."""
from django.conf import settings
from django.db import models
from apps.core.models import TimeStampedModel
from apps.employees.models import Employee


class AssetCategory(TimeStampedModel):
    """Category of asset (Laptop, Phone, Vehicle, etc.)."""
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        db_table = "assets_category"
        verbose_name_plural = "Asset Categories"

    def __str__(self):
        return self.name


class Asset(TimeStampedModel):
    """Individual company asset."""

    class Condition(models.TextChoices):
        NEW = "NEW", "New"
        GOOD = "GOOD", "Good"
        FAIR = "FAIR", "Fair"
        DAMAGED = "DAMAGED", "Damaged"
        DISPOSED = "DISPOSED", "Disposed"

    class Status(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Available"
        ASSIGNED = "ASSIGNED", "Assigned"
        IN_MAINTENANCE = "IN_MAINTENANCE", "In Maintenance"
        RETIRED = "RETIRED", "Retired"

    name = models.CharField(max_length=200)
    asset_tag = models.CharField(max_length=50, unique=True, db_index=True)
    category = models.ForeignKey(AssetCategory, on_delete=models.PROTECT, related_name="assets")
    serial_number = models.CharField(max_length=100, blank=True, unique=True, null=True)
    purchase_date = models.DateField(null=True, blank=True)
    purchase_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    condition = models.CharField(max_length=20, choices=Condition.choices, default=Condition.NEW)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.AVAILABLE, db_index=True)
    description = models.TextField(blank=True)

    class Meta:
        db_table = "assets_asset"

    def __str__(self):
        return f"{self.asset_tag} - {self.name}"


class AssetAssignment(TimeStampedModel):
    """Tracks asset assignments to employees."""
    asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="assignments")
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="asset_assignments")
    assigned_date = models.DateField()
    returned_date = models.DateField(null=True, blank=True)
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    notes = models.TextField(blank=True)
    is_current = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "assets_assignment"
        ordering = ["-assigned_date"]

    def __str__(self):
        return f"{self.asset.asset_tag} → {self.employee.employee_id}"
