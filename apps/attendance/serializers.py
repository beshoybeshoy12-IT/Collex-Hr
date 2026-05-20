"""Serializers for the Attendance app."""
from rest_framework import serializers
from .models import AttendanceRecord, AttendanceBreak, BiometricRawLog, BiometricDevice


class BiometricDeviceSerializer(serializers.ModelSerializer):
    class Meta:
        model = BiometricDevice
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at", "last_sync_time", "status"]



class AttendanceRecordSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.user.get_full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.employee_id", read_only=True)

    class Meta:
        model = AttendanceRecord
        fields = [
            "id", "employee", "employee_name", "employee_code", "date",
            "first_check_in", "last_check_out", "total_break_minutes",
            "total_work_hours", "overtime_hours", "status",
            "is_late_entry", "late_entry_minutes",
            "is_early_exit", "early_exit_minutes",
            "remarks", "is_manually_adjusted", "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class AttendanceBreakSerializer(serializers.ModelSerializer):
    class Meta:
        model = AttendanceBreak
        fields = ["id", "attendance", "break_start", "break_end", "duration_minutes"]


class BiometricRawLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = BiometricRawLog
        fields = ["id", "biometric_id", "device_id", "log_type", "timestamp", "is_processed"]


class MonthlySummarySerializer(serializers.Serializer):
    employee_id = serializers.UUIDField()
    employee_code = serializers.CharField()
    year = serializers.IntegerField()
    month = serializers.IntegerField()
    present_days = serializers.IntegerField()
    absent_days = serializers.IntegerField()
    half_days = serializers.IntegerField()
    leave_days = serializers.IntegerField()
    late_count = serializers.IntegerField()
    total_work_hours = serializers.FloatField()
    total_overtime_hours = serializers.FloatField()
