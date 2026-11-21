"""Serializers for the Assets (custody) app."""
import re
from datetime import date
from decimal import Decimal, InvalidOperation

from rest_framework import serializers

from apps.employees.models import Employee

from apps.core.utils import local_today

from .models import Asset, AssetAssignment, AssetAttachment, AssetCategory, AssetStore

FIELD_KEY = re.compile(r"^[a-z][a-z0-9_]{0,39}$")


def not_future(day):
    """Handovers, returns and settlements are recorded after they happen."""
    if day > local_today():
        raise serializers.ValidationError("The date can't be in the future.")
    return day


class AssetStoreSerializer(serializers.ModelSerializer):
    item_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = AssetStore
        fields = ["id", "name", "location", "description", "is_active", "item_count", "created_at"]
        read_only_fields = ["id", "created_at"]


class AssetCategorySerializer(serializers.ModelSerializer):
    asset_count = serializers.IntegerField(read_only=True, default=0)
    next_code = serializers.SerializerMethodField()

    class Meta:
        model = AssetCategory
        fields = ["id", "name", "description", "kind", "code_prefix", "requires_serial", "fields",
                  "asset_count", "next_code", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_next_code(self, obj) -> str:
        return f"{obj.code_prefix}-{obj.next_number:04d}"

    def validate_code_prefix(self, value):
        value = value.strip().upper()
        if not re.fullmatch(r"[A-Z0-9]{1,10}", value):
            raise serializers.ValidationError("Letters and digits only (e.g. PC), up to 10.")
        return value

    def validate_fields(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError("A list of fields.")
        seen, clean = set(), []
        for f in value:
            if not isinstance(f, dict) or not str(f.get("label", "")).strip():
                raise serializers.ValidationError("Every field needs a name.")
            key = str(f.get("key", ""))
            if not FIELD_KEY.match(key) or key in seen:
                raise serializers.ValidationError("Every field needs its own key.")
            if f.get("type", "text") not in AssetCategory.FieldType.values:
                raise serializers.ValidationError("Field type must be text, number or date.")
            seen.add(key)
            clean.append({"key": key, "label": str(f["label"]).strip()[:60],
                          "type": f.get("type", "text"), "required": bool(f.get("required"))})
        return clean

    def validate(self, attrs):
        if attrs.get("kind", getattr(self.instance, "kind", None)) == AssetCategory.Kind.CASH:
            attrs["requires_serial"] = False
        if self.instance is not None and "kind" in attrs and attrs["kind"] != self.instance.kind \
                and self.instance.assets.exists():
            raise serializers.ValidationError({"kind": "This category already has custody; its kind can't change."})
        if self.instance is not None and "code_prefix" in attrs and attrs["code_prefix"] != self.instance.code_prefix \
                and self.instance.assets.exists():
            raise serializers.ValidationError({"code_prefix": "Codes were already issued with this prefix."})
        return attrs


def _user_name(user) -> str | None:
    """The dashboard user who did it: full name, else email."""
    return (user.get_full_name() or user.email) if user else None


class _HolderSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.code", read_only=True)
    assigned_by_name = serializers.SerializerMethodField()

    class Meta:
        model = AssetAssignment
        fields = ["id", "employee", "employee_name", "employee_code", "assigned_date", "amount", "signed", "assigned_by_name"]

    def get_assigned_by_name(self, obj) -> str | None:
        return _user_name(obj.assigned_by)

    signed = serializers.SerializerMethodField()

    def get_signed(self, obj) -> bool:
        return any(f.kind == AssetAttachment.Kind.SIGNED_ACK for f in obj.attachments.all())


class AssetSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    kind = serializers.CharField(source="category.kind", read_only=True)
    store_name = serializers.CharField(source="store.name", read_only=True, default=None)
    holder = serializers.SerializerMethodField()
    last = serializers.SerializerMethodField()
    handovers = serializers.SerializerMethodField()
    locked = serializers.SerializerMethodField()

    class Meta:
        model = Asset
        fields = ["id", "name", "asset_tag", "category", "category_name", "kind",
                  "serial_number", "specs", "purchase_date", "purchase_cost",
                  "condition", "status", "store", "store_name", "description", "holder", "last", "handovers",
                  "locked", "created_at"]
        read_only_fields = ["id", "asset_tag", "status", "created_at"]

    def validate_purchase_date(self, value):
        return not_future(value) if value else value

    def get_holder(self, obj):
        current = [a for a in obj.assignments.all() if a.is_current]
        return _HolderSerializer(current[0]).data if current else None

    def get_last(self, obj):
        """The latest handover in full (for cash: the advance and its settlement)."""
        rows = sorted(obj.assignments.all(), key=lambda a: (a.assigned_date, a.created_at), reverse=True)
        return AssetAssignmentSerializer(rows[0]).data if rows else None

    def get_handovers(self, obj) -> int:
        return len(obj.assignments.all())

    def get_locked(self, obj) -> bool:
        """Cash is fixed once issued (it is the record of the advance); a retired item too."""
        return (obj.category.kind == AssetCategory.Kind.CASH and len(obj.assignments.all()) > 0) \
            or obj.status in (Asset.Status.SETTLED, Asset.Status.RETIRED)

    def validate(self, attrs):
        category = attrs.get("category", getattr(self.instance, "category", None))
        if self.instance is not None and "category" in attrs and attrs["category"] != self.instance.category:
            raise serializers.ValidationError({"category": "The category can't change once the code is issued."})
        serial = attrs.get("serial_number", getattr(self.instance, "serial_number", None))
        serial = (serial or "").strip() or None
        if "serial_number" in attrs:
            attrs["serial_number"] = serial
        if category.kind == AssetCategory.Kind.CASH:
            attrs["serial_number"] = None
            attrs["store"] = None
        elif getattr(self.instance, "status", None) == Asset.Status.ASSIGNED:
            attrs.pop("store", None)  # with an employee: in no store until it is returned
        elif not attrs.get("store", getattr(self.instance, "store", None)):
            raise serializers.ValidationError({"store": "Choose the store this item is kept in."})
        elif category.requires_serial and not serial:
            raise serializers.ValidationError({"serial_number": "This category needs the serial number."})
        if "specs" in attrs or self.instance is None:
            attrs["specs"] = self._clean_specs(category, attrs.get("specs") or {})
        return attrs

    @staticmethod
    def _clean_specs(category, specs):
        if not isinstance(specs, dict):
            raise serializers.ValidationError({"specs": "Expected the category's fields."})
        clean, errors = {}, {}
        for f in category.fields:
            raw = specs.get(f["key"])
            value = str(raw).strip() if raw is not None else ""
            if not value:
                if f.get("required"):
                    errors[f["key"]] = f"{f['label']} is required."
                continue
            if f["type"] == "number":
                try:
                    Decimal(value)
                except InvalidOperation:
                    errors[f["key"]] = f"{f['label']} must be a number."
            elif f["type"] == "date":
                try:
                    date.fromisoformat(value)
                except ValueError:
                    errors[f["key"]] = f"{f['label']} must be a date."
            clean[f["key"]] = value
        if errors:
            raise serializers.ValidationError({"specs": errors})
        return clean


class AssetAttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = AssetAttachment
        fields = ["id", "kind", "name", "content_type", "size", "created_at"]


class AssetAssignmentSerializer(serializers.ModelSerializer):
    """A handover: create = give the custody to an employee."""

    asset_name = serializers.CharField(source="asset.name", read_only=True)
    asset_tag = serializers.CharField(source="asset.asset_tag", read_only=True)
    kind = serializers.CharField(source="asset.category.kind", read_only=True)
    category_name = serializers.CharField(source="asset.category.name", read_only=True)
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.code", read_only=True)
    assigned_by_name = serializers.SerializerMethodField()
    closed_by_name = serializers.CharField(source="closed_by.get_full_name", read_only=True, default=None)
    return_store_name = serializers.CharField(source="return_store.name", read_only=True, default=None)
    balance = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    attachments = AssetAttachmentSerializer(many=True, read_only=True)
    shortage_installments = serializers.IntegerField(source="shortage_loan.installments_count", read_only=True, default=None)
    shortage_start = serializers.SerializerMethodField()

    class Meta:
        model = AssetAssignment
        fields = ["id", "asset", "asset_name", "asset_tag", "kind", "category_name",
                  "employee", "employee_name", "employee_code",
                  "assigned_date", "assigned_by", "assigned_by_name", "notes", "handover_condition", "amount",
                  "state", "is_current", "returned_date", "closed_by_name", "return_condition", "return_store_name",
                  "spent_amount", "returned_amount", "balance", "close_notes",
                  "shortage_resolution", "shortage_reason", "shortage_installments", "shortage_start",
                  "attachments", "created_at"]
        read_only_fields = ["id", "assigned_by", "state", "is_current", "returned_date", "return_condition",
                            "spent_amount", "returned_amount", "close_notes",
                            "shortage_resolution", "shortage_reason", "created_at"]

    def get_assigned_by_name(self, obj) -> str | None:
        return _user_name(obj.assigned_by)

    def get_shortage_start(self, obj) -> str | None:
        """First payroll month of a salary deduction, as YYYY-MM."""
        loan = obj.shortage_loan
        return f"{loan.start_year}-{loan.start_month:02d}" if loan else None

    def validate_assigned_date(self, value):
        return not_future(value)

    def validate(self, attrs):
        asset, employee = attrs["asset"], attrs["employee"]
        if not employee.is_active:
            raise serializers.ValidationError({"employee": "This employee is archived."})
        if employee.employment_status in ("TERMINATED", "RESIGNED"):
            raise serializers.ValidationError({"employee": "This employee has left the company."})
        if asset.category.kind == AssetCategory.Kind.CASH:
            amount = attrs.get("amount") or asset.purchase_cost
            if not amount or amount <= 0:
                raise serializers.ValidationError({"amount": "Enter the amount handed over."})
            attrs["amount"] = amount
            attrs["handover_condition"] = ""
        else:
            attrs["amount"] = None
            attrs["handover_condition"] = attrs.get("handover_condition") or asset.condition
        return attrs


class CashIssueSerializer(serializers.Serializer):
    """Issue cash custody: the custody and its one handover in one step."""

    category = serializers.PrimaryKeyRelatedField(queryset=AssetCategory.objects.filter(kind=AssetCategory.Kind.CASH))
    name = serializers.CharField(max_length=200)
    employee = serializers.PrimaryKeyRelatedField(queryset=Employee.objects.all())
    assigned_date = serializers.DateField(validators=[not_future])
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
    specs = serializers.DictField(required=False, default=dict)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class ReturnSerializer(serializers.Serializer):
    returned_date = serializers.DateField(validators=[not_future])
    # the store it goes back into (required when the company has more than one)
    store = serializers.PrimaryKeyRelatedField(queryset=AssetStore.objects.filter(is_active=True), required=False)
    condition = serializers.ChoiceField(choices=Asset.Condition.choices, required=False)
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class SettleSerializer(serializers.Serializer):
    """
    Close cash custody. A shortage (handed over − spent − handed back > 0) needs
    a resolution; OTHER needs the reason; a salary deduction can be spread over
    `deduction_installments` payroll months. Receipts go in `files` (multipart).
    """

    settled_date = serializers.DateField(validators=[not_future])
    spent_amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal(0))
    returned_amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal(0))
    shortage_resolution = serializers.ChoiceField(choices=AssetAssignment.Resolution.choices, required=False, allow_blank=True)
    shortage_reason = serializers.CharField(required=False, allow_blank=True, default="", max_length=1000)
    deduction_installments = serializers.IntegerField(required=False, default=1, min_value=1, max_value=12)
    notes = serializers.CharField(required=False, allow_blank=True, default="")

    def validate(self, attrs):
        amount = self.context["amount"]
        shortage = amount - attrs["spent_amount"] - attrs["returned_amount"]
        attrs["shortage"] = shortage
        if shortage <= 0:
            attrs["shortage_resolution"], attrs["shortage_reason"] = "", ""
            return attrs
        resolution = attrs.get("shortage_resolution")
        if not resolution:
            raise serializers.ValidationError({"shortage_resolution": "Choose how the shortage is closed."})
        if resolution == AssetAssignment.Resolution.OTHER and not attrs["shortage_reason"].strip():
            raise serializers.ValidationError({"shortage_reason": "Write the reason."})
        return attrs


class StockSerializer(serializers.Serializer):
    """Inside the stores: move an item to another store and/or set it available, in maintenance or retired."""

    store = serializers.PrimaryKeyRelatedField(queryset=AssetStore.objects.filter(is_active=True), required=False)
    status = serializers.ChoiceField(choices=[Asset.Status.AVAILABLE, Asset.Status.IN_MAINTENANCE, Asset.Status.RETIRED],
                                     required=False)
