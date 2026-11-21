"""Admin for Attendance models."""
from django.contrib import admin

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


@admin.register(BiometricRawLog)
class BiometricRawLogAdmin(admin.ModelAdmin):
    list_display = ("biometric_id", "device_id", "log_type", "timestamp", "is_processed")
    list_filter = ("log_type", "is_processed", "device_id")
    search_fields = ("biometric_id",)


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = ("employee", "date", "status", "first_check_in", "last_check_out", "total_work_hours", "is_late_entry")
    list_filter = ("status", "is_late_entry", "is_early_exit", "date")
    search_fields = ("employee__employee_id", "employee__user__email")
    date_hierarchy = "date"


@admin.register(AttendanceBreak)
class AttendanceBreakAdmin(admin.ModelAdmin):
    list_display = ("attendance", "break_start", "break_end", "duration_minutes")


@admin.register(Shift)
class ShiftAdmin(admin.ModelAdmin):
    list_display = ("name", "start_time", "end_time", "grace_period_minutes", "weekend_days")


@admin.register(WorkLocation)
class WorkLocationAdmin(admin.ModelAdmin):
    list_display = ("name", "latitude", "longitude", "radius_meters", "is_active")


@admin.register(Holiday)
class HolidayAdmin(admin.ModelAdmin):
    list_display = ("name", "date", "end_date", "is_paid")
    date_hierarchy = "date"


@admin.register(BiometricDevice)
class BiometricDeviceAdmin(admin.ModelAdmin):
    list_display = ("name", "ip_address", "port", "punch_mode", "status", "last_sync_time", "is_active")


@admin.register(MobilePunch)
class MobilePunchAdmin(admin.ModelAdmin):
    list_display = ("employee", "punch_type", "timestamp", "result", "rejection_reason", "location", "distance_meters")
    list_filter = ("result", "punch_type", "rejection_reason")
    search_fields = ("employee__employee_id", "employee__user__email")
    date_hierarchy = "timestamp"


@admin.register(ShiftAssignment)
class ShiftAssignmentAdmin(admin.ModelAdmin):
    list_display = ("employee", "shift", "start_date", "end_date", "note")
    list_filter = ("shift",)
    search_fields = ("employee__employee_id", "employee__user__first_name", "employee__user__last_name")
    raw_id_fields = ("employee",)
