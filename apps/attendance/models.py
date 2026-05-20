"""
Attendance Models — Biometric Integration Ready.

Designed to handle raw logs from biometric devices including:
  - Check-in / Check-out / Break Start / Break End
  - Late-entry and early-exit detection
  - Overtime calculation
  - Daily attendance summaries
"""

from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel
from apps.employees.models import Employee


class BiometricDevice(TimeStampedModel):
    """Configuration for physical biometric devices (ZKteco, etc.)"""

    name = models.CharField(max_length=100, help_text="e.g. Main Entrance")
    ip_address = models.GenericIPAddressField(help_text="IP Address of the device")
    port = models.PositiveIntegerField(default=4370)
    device_uid = models.CharField(max_length=50, blank=True, help_text="Internal ID of device")
    location = models.CharField(max_length=200, blank=True)
    is_active = models.BooleanField(default=True)
    last_sync_time = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=[
            ("ONLINE", "Online"),
            ("OFFLINE", "Offline"),
            ("SYNCING", "Syncing"),
            ("ERROR", "Error"),
        ],
        default="OFFLINE",
    )

    class Meta:
        db_table = "attendance_biometric_device"
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.ip_address})"


class Shift(TimeStampedModel):
    """Working shift definition."""
    name = models.CharField(max_length=100)
    start_time = models.TimeField()
    end_time = models.TimeField()
    grace_period_minutes = models.PositiveIntegerField(
        default=15, 
        help_text="Allowed late minutes without penalty"
    )

    class Meta:
        db_table = "attendance_shift"
        ordering = ["start_time"]

    def __str__(self):
        return f"{self.name} ({self.start_time} - {self.end_time})"


class BiometricRawLog(TimeStampedModel):
    """
    Raw log entry from a biometric device.

    This is the unprocessed data synced directly from the device.
    The AttendanceService processes these into AttendanceRecord entries.
    """

    class LogType(models.TextChoices):
        CHECK_IN = "CHECK_IN", "Check In"
        CHECK_OUT = "CHECK_OUT", "Check Out"
        BREAK_START = "BREAK_START", "Break Start"
        BREAK_END = "BREAK_END", "Break End"

    biometric_id = models.CharField(
        max_length=50,
        db_index=True,
        help_text="The biometric device's internal user ID",
    )
    device_id = models.CharField(
        max_length=50,
        help_text="Identifier of the biometric device",
    )
    log_type = models.CharField(
        max_length=20,
        choices=LogType.choices,
    )
    timestamp = models.DateTimeField(
        db_index=True,
        help_text="Exact timestamp from the biometric device",
    )
    is_processed = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether this log has been processed into an AttendanceRecord",
    )

    class Meta:
        db_table = "attendance_biometric_raw_log"
        ordering = ["-timestamp"]
        indexes = [
            models.Index(fields=["biometric_id", "timestamp"]),
            models.Index(fields=["is_processed", "timestamp"]),
        ]
        unique_together = ["biometric_id", "timestamp", "log_type"]

    def __str__(self):
        return f"[{self.log_type}] {self.biometric_id} @ {self.timestamp}"


class AttendanceRecord(TimeStampedModel):
    """
    Processed daily attendance record for an employee.

    Created by the AttendanceService from BiometricRawLog entries.
    One record per employee per day.
    """

    class Status(models.TextChoices):
        PRESENT = "PRESENT", "Present"
        ABSENT = "ABSENT", "Absent"
        LATE = "LATE", "Late"
        HALF_DAY = "HALF_DAY", "Half Day"
        ON_LEAVE = "ON_LEAVE", "On Leave"
        HOLIDAY = "HOLIDAY", "Holiday"
        WEEKEND = "WEEKEND", "Weekend"

    employee = models.ForeignKey(
        Employee,
        on_delete=models.CASCADE,
        related_name="attendance_records",
    )
    shift = models.ForeignKey(
        Shift,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="attendance_records",
    )
    date = models.DateField(db_index=True)

    # ─── Time Tracking ─────────────────────────────────────────────────────
    first_check_in = models.DateTimeField(null=True, blank=True)
    last_check_out = models.DateTimeField(null=True, blank=True)
    total_break_minutes = models.PositiveIntegerField(
        default=0,
        help_text="Total break duration in minutes",
    )

    # ─── Calculated Fields ─────────────────────────────────────────────────
    total_work_hours = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        help_text="Net working hours (excluding breaks)",
    )
    overtime_hours = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ABSENT,
        db_index=True,
    )

    # ─── Policy Flags ──────────────────────────────────────────────────────
    is_late_entry = models.BooleanField(
        default=False,
        help_text="Arrived after work start time + grace period",
    )
    late_entry_minutes = models.PositiveIntegerField(
        default=0,
        help_text="How many minutes late",
    )
    is_early_exit = models.BooleanField(
        default=False,
        help_text="Left before work end time - grace period",
    )
    early_exit_minutes = models.PositiveIntegerField(
        default=0,
        help_text="How many minutes early",
    )

    # ─── Remarks ───────────────────────────────────────────────────────────
    remarks = models.TextField(
        blank=True,
        help_text="HR notes or auto-generated remarks",
    )
    is_manually_adjusted = models.BooleanField(
        default=False,
        help_text="True if HR manually modified this record",
    )
    adjusted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="adjusted_attendance_records",
    )

    class Meta:
        db_table = "attendance_record"
        ordering = ["-date"]
        unique_together = ["employee", "date"]
        indexes = [
            models.Index(fields=["employee", "date"]),
            models.Index(fields=["date", "status"]),
        ]

    def __str__(self):
        return f"{self.employee.employee_id} | {self.date} | {self.status}"


class AttendanceBreak(TimeStampedModel):
    """Individual break entries within a workday."""

    attendance = models.ForeignKey(
        AttendanceRecord,
        on_delete=models.CASCADE,
        related_name="breaks",
    )
    break_start = models.DateTimeField()
    break_end = models.DateTimeField(null=True, blank=True)
    duration_minutes = models.PositiveIntegerField(
        default=0,
        help_text="Calculated break duration in minutes",
    )

    class Meta:
        db_table = "attendance_break"
        ordering = ["break_start"]

    def __str__(self):
        return f"Break: {self.break_start} - {self.break_end or 'ongoing'}"
