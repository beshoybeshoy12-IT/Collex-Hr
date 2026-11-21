"""
Custody (العهد): company items and cash handed to employees.

A category (set up by HR) says what kind of custody it is — an item (device,
furniture, car …) or cash — its code prefix, whether a serial number is
required, and its own specification fields. Each custody gets a code from its
category (PC-0001, PC-0002 …) that is never reused. A handover gives it to an
employee from a date; an item comes back with a return and can go to someone
else, cash is issued once to one employee and closed for good by its
settlement (spent + handed back; the rest is a shortage or is owed to them) —
a settled cash custody stays, unchanged, as the record of that advance.
"""
from decimal import Decimal

from django.conf import settings
from django.db import models, transaction

from apps.core.models import TimeStampedModel
from apps.employees.models import Employee


class AssetStore(TimeStampedModel):
    """
    A company store (مخزن) holding the items that are not with an employee: new
    items are added into one, a returned item goes back into one.
    """

    name = models.CharField(max_length=100, unique=True)
    location = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "assets_store"
        ordering = ["name"]

    def __str__(self):
        return self.name


class AssetCategory(TimeStampedModel):
    """A kind of custody, with the details every custody of that kind carries."""

    class Kind(models.TextChoices):
        ITEM = "ITEM", "Item"
        CASH = "CASH", "Cash"

    class FieldType(models.TextChoices):
        TEXT = "text", "Text"
        NUMBER = "number", "Number"
        DATE = "date", "Date"

    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.ITEM)
    code_prefix = models.CharField(max_length=10, unique=True, help_text="PC → PC-0001, PC-0002 …")
    requires_serial = models.BooleanField(default=False, help_text="Every item needs its serial number")
    # specification fields: [{"key": "ram", "label": "RAM", "type": "text", "required": false}, …]
    fields = models.JSONField(default=list, blank=True)
    next_number = models.PositiveIntegerField(default=1, editable=False)

    class Meta:
        db_table = "assets_category"
        verbose_name_plural = "Asset Categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Asset(TimeStampedModel):
    """One custody: an item, or a cash fund (its value is the usual amount handed over)."""

    class Condition(models.TextChoices):
        NEW = "NEW", "New"
        USED = "USED", "Used"
        GOOD = "GOOD", "Good"
        FAIR = "FAIR", "Fair"
        DAMAGED = "DAMAGED", "Damaged"
        DISPOSED = "DISPOSED", "Disposed"

    class Status(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Available"
        ASSIGNED = "ASSIGNED", "Assigned"
        IN_MAINTENANCE = "IN_MAINTENANCE", "In Maintenance"
        RETIRED = "RETIRED", "Retired"
        SETTLED = "SETTLED", "Settled"  # cash, closed for good

    name = models.CharField(max_length=200)
    asset_tag = models.CharField(max_length=50, unique=True, db_index=True, editable=False)
    category = models.ForeignKey(AssetCategory, on_delete=models.PROTECT, related_name="assets")
    serial_number = models.CharField(max_length=100, blank=True, unique=True, null=True)
    specs = models.JSONField(default=dict, blank=True)
    purchase_date = models.DateField(null=True, blank=True)
    purchase_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    condition = models.CharField(max_length=20, choices=Condition.choices, default=Condition.NEW)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.AVAILABLE, db_index=True)
    # items: the store it sits in (none while with an employee); cash: none
    store = models.ForeignKey(AssetStore, on_delete=models.PROTECT, null=True, blank=True, related_name="assets")
    description = models.TextField(blank=True)

    class Meta:
        db_table = "assets_asset"
        ordering = ["asset_tag"]

    def __str__(self):
        return f"{self.asset_tag} - {self.name}"

    def save(self, *args, **kwargs):
        if not self.asset_tag:
            with transaction.atomic():
                category = AssetCategory.objects.select_for_update().get(pk=self.category_id)
                number = category.next_number
                while Asset.objects.filter(asset_tag=f"{category.code_prefix}-{number:04d}").exists():
                    number += 1
                self.asset_tag = f"{category.code_prefix}-{number:04d}"
                category.next_number = number + 1
                category.save(update_fields=["next_number", "updated_at"])
                return super().save(*args, **kwargs)
        return super().save(*args, **kwargs)


class AssetAssignment(TimeStampedModel):
    """A handover of a custody to an employee, until it is returned (item) or settled (cash)."""

    class State(models.TextChoices):
        ACTIVE = "ACTIVE", "With the employee"
        RETURNED = "RETURNED", "Returned"
        SETTLED = "SETTLED", "Settled"

    class Resolution(models.TextChoices):
        """How a cash shortage was closed."""
        SALARY_DEDUCTION = "SALARY_DEDUCTION", "Deducted from salary"
        TASK_REWARD = "TASK_REWARD", "Covered as a task-completion reward"
        ACCOUNTS = "ACCOUNTS", "Settled with the accounts department"
        OTHER = "OTHER", "Other"

    asset = models.ForeignKey(Asset, on_delete=models.PROTECT, related_name="assignments")
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="asset_assignments")
    assigned_date = models.DateField()
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    notes = models.TextField(blank=True)
    handover_condition = models.CharField(max_length=20, choices=Asset.Condition.choices, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, help_text="Cash handed over")

    state = models.CharField(max_length=10, choices=State.choices, default=State.ACTIVE, db_index=True)
    is_current = models.BooleanField(default=True, db_index=True)
    returned_date = models.DateField(null=True, blank=True, help_text="Returned or settled on")
    closed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                  related_name="+")
    return_condition = models.CharField(max_length=20, choices=Asset.Condition.choices, blank=True)
    return_store = models.ForeignKey(AssetStore, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    spent_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    returned_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    close_notes = models.TextField(blank=True)
    shortage_resolution = models.CharField(max_length=20, choices=Resolution.choices, blank=True)
    shortage_reason = models.TextField(blank=True)
    # salary deduction: the payroll schedule (same mechanism as an advance) that recovers it
    shortage_loan = models.ForeignKey("payroll.Loan", on_delete=models.SET_NULL, null=True, blank=True,
                                      related_name="+")

    class Meta:
        db_table = "assets_assignment"
        ordering = ["-assigned_date", "-created_at"]

    def __str__(self):
        return f"{self.asset.asset_tag} → {self.employee.employee_id}"

    @property
    def balance(self):
        """Cash after settlement: > 0 the employee still owes it (shortage), < 0 the company owes them."""
        if self.amount is None or self.state != self.State.SETTLED:
            return None
        return self.amount - (self.spent_amount or Decimal(0)) - (self.returned_amount or Decimal(0))


class AssetAttachment(TimeStampedModel):
    """A file kept with a handover: a receipt / invoice of a settlement, or the signed acknowledgment."""

    class Kind(models.TextChoices):
        RECEIPT = "RECEIPT", "Receipt or invoice"
        SIGNED_ACK = "SIGNED_ACK", "Signed receipt acknowledgment"

    assignment = models.ForeignKey(AssetAssignment, on_delete=models.CASCADE, related_name="attachments")
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.RECEIPT)
    file = models.FileField(upload_to="custody/%Y/%m/")
    name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=50)
    size = models.PositiveIntegerField()

    class Meta:
        db_table = "assets_attachment"
        ordering = ["created_at"]

    def __str__(self):
        return self.name
