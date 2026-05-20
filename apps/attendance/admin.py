"""Admin for Attendance models."""
from django.contrib import admin
from .models import AttendanceRecord, AttendanceBreak, BiometricRawLog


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
