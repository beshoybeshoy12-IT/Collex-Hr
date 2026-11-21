"""Serializers for the Attendance app."""
from rest_framework import serializers

from .models import (
    AttendanceBreak,
    AttendanceRecord,
    BiometricDevice,
    BiometricRawLog,
    Holiday,
    MobilePunch,
    Shift,
    ShiftAssignment,
    WorkLocation,
)


class BiometricDeviceSerializer(serializers.ModelSerializer):
    class Meta:
        model = BiometricDevice
        fields = [
            "id", "name", "ip_address", "port", "password", "device_uid", "location",
            "is_active", "punch_mode", "last_sync_time", "status", "last_error",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at", "last_sync_time", "status", "last_error"]
        extra_kwargs = {"password": {"write_only": True}}


class ShiftSerializer(serializers.ModelSerializer):
    """
    A shift, and optionally who works it as their regular shift: the whole
    company, whole units (with everything under them) or chosen employees.
    """

    APPLY_TO = ("keep", "company", "departments", "employees")

    crosses_midnight = serializers.BooleanField(read_only=True)
    duration_hours = serializers.FloatField(read_only=True)
    employee_count = serializers.SerializerMethodField()
    apply_to = serializers.ChoiceField(choices=APPLY_TO, write_only=True, required=False, default="keep")
    apply_departments = serializers.ListField(child=serializers.UUIDField(), write_only=True, required=False, default=list)
    apply_employees = serializers.ListField(child=serializers.UUIDField(), write_only=True, required=False, default=list)

    class Meta:
        model = Shift
        fields = [
            "id", "name", "start_time", "end_time", "grace_period_minutes",
            "early_exit_grace_minutes", "weekend_days", "crosses_midnight", "duration_hours",
            "employee_count", "apply_to", "apply_departments", "apply_employees",
        ]

    def get_employee_count(self, obj):
        count = getattr(obj, "employee_count", None)
        return count if count is not None else obj.employees.filter(is_active=True).count()

    def validate_weekend_days(self, value):
        if not isinstance(value, list) or any(not isinstance(d, int) or not 0 <= d <= 6 for d in value):
            raise serializers.ValidationError("A list of weekday numbers 0 (Mon) … 6 (Sun).")
        return sorted(set(value))

    def validate(self, attrs):
        mode = attrs.get("apply_to", "keep")
        if mode == "departments" and not attrs.get("apply_departments"):
            raise serializers.ValidationError({"apply_departments": "Choose at least one unit."})
        if mode == "employees" and not attrs.get("apply_employees"):
            raise serializers.ValidationError({"apply_employees": "Choose at least one employee."})
        return attrs

    def _apply(self, shift, mode, departments, employees):
        """Make `shift` the regular shift of the chosen active employees (one by one, for the audit log)."""
        from apps.employees.hierarchy import subtree_ids
        from apps.employees.models import Employee

        if mode == "keep":
            return
        qs = Employee.objects.filter(is_active=True)
        if mode == "departments":
            qs = qs.filter(department_id__in=subtree_ids(departments))
        elif mode == "employees":
            qs = qs.filter(id__in=employees)
        for employee in qs.exclude(shift=shift):
            employee.shift = shift
            employee.save(update_fields=["shift", "updated_at"])

    def _save(self, save, validated_data):
        from django.db import transaction

        apply = (
            validated_data.pop("apply_to", "keep"),
            validated_data.pop("apply_departments", []),
            validated_data.pop("apply_employees", []),
        )
        with transaction.atomic():
            shift = save(validated_data)
            self._apply(shift, *apply)
        return shift

    def create(self, validated_data):
        return self._save(super().create, validated_data)

    def update(self, instance, validated_data):
        return self._save(lambda data: super(ShiftSerializer, self).update(instance, data), validated_data)


class WorkLocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkLocation
        fields = [
            "id", "name", "address", "latitude", "longitude", "radius_meters",
            "wifi_bssids", "map_url", "is_active", "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate_latitude(self, v):
        if not -90 <= v <= 90:
            raise serializers.ValidationError("Invalid latitude.")
        return v

    def validate_longitude(self, v):
        if not -180 <= v <= 180:
            raise serializers.ValidationError("Invalid longitude.")
        return v


class ShiftAssignmentSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.user.get_full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.code", read_only=True)
    department_name = serializers.CharField(source="employee.department.display_name", read_only=True, default=None)
    shift_name = serializers.CharField(source="shift.name", read_only=True)
    shift_start = serializers.TimeField(source="shift.start_time", read_only=True)
    shift_end = serializers.TimeField(source="shift.end_time", read_only=True)

    class Meta:
        model = ShiftAssignment
        fields = [
            "id", "employee", "employee_name", "employee_code", "department_name", "shift", "shift_name",
            "shift_start", "shift_end", "start_date", "end_date", "note", "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate(self, attrs):
        start = attrs.get("start_date", getattr(self.instance, "start_date", None))
        end = attrs.get("end_date", getattr(self.instance, "end_date", None))
        if start and end and end < start:
            raise serializers.ValidationError({"end_date": "End date must be on/after the start date."})
        return attrs


class ShiftAssignmentBulkSerializer(serializers.Serializer):
    """Assign one shift to many employees (and/or whole departments) at once."""

    employees = serializers.ListField(child=serializers.UUIDField(), required=False, default=list)
    departments = serializers.ListField(child=serializers.UUIDField(), required=False, default=list)
    shift = serializers.PrimaryKeyRelatedField(queryset=Shift.objects.all())
    start_date = serializers.DateField()
    end_date = serializers.DateField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, default="")

    def validate(self, attrs):
        if not attrs["employees"] and not attrs["departments"]:
            raise serializers.ValidationError("Choose at least one employee or department.")
        if attrs.get("end_date") and attrs["end_date"] < attrs["start_date"]:
            raise serializers.ValidationError({"end_date": "End date must be on/after the start date."})
        return attrs


class HolidaySerializer(serializers.ModelSerializer):
    class Meta:
        model = Holiday
        fields = ["id", "name", "date", "end_date", "is_paid", "description"]

    def validate(self, attrs):
        start = attrs.get("date", getattr(self.instance, "date", None))
        end = attrs.get("end_date", getattr(self.instance, "end_date", None))
        if start and end and end < start:
            raise serializers.ValidationError({"end_date": "End date must be on/after the start date."})
        return attrs


class AttendanceBreakSerializer(serializers.ModelSerializer):
    class Meta:
        model = AttendanceBreak
        fields = ["id", "break_start", "break_end", "duration_minutes"]


class AttendanceRecordSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.user.get_full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.code", read_only=True)
    department_name = serializers.CharField(source="employee.department.display_name", read_only=True)
    breaks = AttendanceBreakSerializer(many=True, read_only=True)

    class Meta:
        model = AttendanceRecord
        fields = [
            "id", "employee", "employee_name", "employee_code", "department_name", "date",
            "first_check_in", "last_check_out", "check_in_source", "check_out_source",
            "total_break_minutes", "total_work_hours", "overtime_hours", "status",
            "is_late_entry", "late_entry_minutes",
            "is_early_exit", "early_exit_minutes", "excused_minutes",
            "remarks", "is_manually_adjusted", "breaks", "created_at", "updated_at",
        ]
        read_only_fields = fields


class AttendanceAdjustSerializer(serializers.ModelSerializer):
    """HR create/edit of a day's attendance; derived fields are recomputed by the service."""

    class Meta:
        model = AttendanceRecord
        fields = ["employee", "date", "first_check_in", "last_check_out", "status", "remarks"]
        extra_kwargs = {"status": {"required": False}, "remarks": {"required": False}}

    def validate(self, attrs):
        ci = attrs.get("first_check_in", getattr(self.instance, "first_check_in", None))
        co = attrs.get("last_check_out", getattr(self.instance, "last_check_out", None))
        if ci and co and co <= ci:
            raise serializers.ValidationError({"last_check_out": "Check-out must be after check-in."})
        if self.instance is None:
            if AttendanceRecord.objects.filter(employee=attrs["employee"], date=attrs["date"]).exists():
                raise serializers.ValidationError("A record already exists for this employee and date; edit it instead.")
        return attrs


class BiometricRawLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = BiometricRawLog
        fields = ["id", "biometric_id", "device_id", "log_type", "timestamp", "is_processed"]


class MobilePunchSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.user.get_full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.code", read_only=True)
    location_name = serializers.CharField(source="location.name", read_only=True, default=None)
    device_model = serializers.CharField(source="device.device_model", read_only=True, default=None)

    class Meta:
        model = MobilePunch
        fields = [
            "id", "employee", "employee_name", "employee_code", "punch_type", "timestamp",
            "result", "rejection_reason", "rejection_message",
            "latitude", "longitude", "accuracy_meters", "is_mock_location", "wifi_bssid",
            "location", "location_name", "distance_meters", "device", "device_model",
            "selfie", "attendance", "note",
        ]
        read_only_fields = fields


class PunchRequestSerializer(serializers.Serializer):
    """Body of POST /me/attendance/check-in/ and /check-out/ (multipart if a selfie is sent)."""

    device_id = serializers.CharField(max_length=128, required=False, allow_blank=True)
    latitude = serializers.FloatField(required=False, allow_null=True, min_value=-90, max_value=90)
    longitude = serializers.FloatField(required=False, allow_null=True, min_value=-180, max_value=180)
    accuracy = serializers.FloatField(required=False, allow_null=True, min_value=0)
    is_mock_location = serializers.BooleanField(required=False, default=False)
    wifi_bssid = serializers.CharField(max_length=32, required=False, allow_blank=True)
    selfie = serializers.ImageField(required=False, allow_null=True)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True)


class MonthlySummarySerializer(serializers.Serializer):
    employee_id = serializers.UUIDField()
    employee_code = serializers.CharField()
    year = serializers.IntegerField()
    month = serializers.IntegerField()
    working_days = serializers.IntegerField()
    present_days = serializers.IntegerField()
    late_days = serializers.IntegerField()
    absent_days = serializers.IntegerField()
    half_days = serializers.IntegerField()
    leave_days = serializers.IntegerField()
    paid_leave_days = serializers.IntegerField()
    unpaid_leave_days = serializers.IntegerField()
    mission_days = serializers.IntegerField()
    holiday_days = serializers.IntegerField()
    weekend_days = serializers.IntegerField()
    late_count = serializers.IntegerField()
    total_late_minutes = serializers.IntegerField()
    early_exit_count = serializers.IntegerField()
    total_early_exit_minutes = serializers.IntegerField()
    total_work_hours = serializers.FloatField()
    total_overtime_hours = serializers.FloatField()
