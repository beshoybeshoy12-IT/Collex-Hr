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
    password = models.PositiveIntegerField(default=0, help_text="Device comm key (0 = none)")
    punch_mode = models.CharField(
        max_length=20,
        choices=[
            ("STATE", "Use the device's in/out state key"),
            ("FIRST_LAST", "First punch of the day = in, later punches = out"),
        ],
        default="FIRST_LAST",
        help_text="Many devices are installed without in/out keys; FIRST_LAST is the safe default.",
    )
    last_sync_time = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True)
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
    """
    Working shift definition.

    A shift whose end_time is earlier than its start_time crosses midnight
    (night shift, e.g. 22:00 → 06:00); the attendance day is the day it starts.
    """
    name = models.CharField(max_length=100)
    start_time = models.TimeField()
    end_time = models.TimeField()
    grace_period_minutes = models.PositiveIntegerField(
        default=15,
        help_text="Allowed late minutes without penalty"
    )
    early_exit_grace_minutes = models.PositiveIntegerField(
        default=15,
        help_text="Leaving this many minutes early (or less) is not flagged",
    )
    weekend_days = models.JSONField(
        default=list,
        blank=True,
        help_text="Python weekday numbers (Mon=0 … Sun=6). Empty = company default (Fri, Sat).",
    )

    class Meta:
        db_table = "attendance_shift"
        ordering = ["start_time"]

    def __str__(self):
        return f"{self.name} ({self.start_time} - {self.end_time})"

    @property
    def crosses_midnight(self):
        return self.end_time <= self.start_time

    @property
    def duration_hours(self):
        start = self.start_time.hour * 60 + self.start_time.minute
        end = self.end_time.hour * 60 + self.end_time.minute
        if end <= start:
            end += 24 * 60
        return (end - start) / 60


class WorkLocation(TimeStampedModel):
    """
    A physical site (branch / office / warehouse) with a GPS geofence.
    Mobile punches are accepted only inside the radius of an allowed site.
    """

    name = models.CharField(max_length=150)
    address = models.CharField(max_length=255, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    radius_meters = models.PositiveIntegerField(
        default=150, help_text="Geofence radius around the point"
    )
    wifi_bssids = models.JSONField(
        default=list,
        blank=True,
        help_text="Optional list of office Wi-Fi access-point MACs (BSSID). "
        "When set, being connected to one of them also counts as on-site.",
    )
    # the Google Maps link the point was taken from (opened from the location card)
    map_url = models.URLField(max_length=1000, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "attendance_work_location"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Holiday(TimeStampedModel):
    """Public / company holiday (one day or a range)."""

    name = models.CharField(max_length=150)
    date = models.DateField(db_index=True)
    end_date = models.DateField(
        null=True, blank=True, help_text="Last day for multi-day holidays (inclusive)"
    )
    is_paid = models.BooleanField(default=True)
    description = models.TextField(blank=True)

    class Meta:
        db_table = "attendance_holiday"
        ordering = ["date"]

    def __str__(self):
        return f"{self.name} ({self.date})"

    @property
    def last_day(self):
        return self.end_date or self.date


class ShiftAssignment(TimeStampedModel):
    """
    Assigns an employee a shift for a date range (rotations, Ramadan hours,
    temporary night duty …). Overrides `Employee.shift` on the covered days;
    when ranges overlap, the one that starts latest wins.
    """

    employee = models.ForeignKey(
        "employees.Employee", on_delete=models.CASCADE, related_name="shift_assignments"
    )
    shift = models.ForeignKey(Shift, on_delete=models.CASCADE, related_name="assignments")
    start_date = models.DateField(db_index=True)
    end_date = models.DateField(null=True, blank=True, help_text="Inclusive; empty = open-ended")
    note = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        db_table = "attendance_shift_assignment"
        ordering = ["-start_date"]
        indexes = [models.Index(fields=["employee", "start_date"])]

    def __str__(self):
        return f"{self.employee} → {self.shift.name} ({self.start_date} – {self.end_date or '…'})"

    def covers(self, d):
        return self.start_date <= d and (self.end_date is None or d <= self.end_date)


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
        PUNCH = "PUNCH", "Punch (direction decided by order)"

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
        ON_MISSION = "ON_MISSION", "On Mission"
        HOLIDAY = "HOLIDAY", "Holiday"
        WEEKEND = "WEEKEND", "Weekend"

    class Source(models.TextChoices):
        BIOMETRIC = "BIOMETRIC", "Biometric device"
        MOBILE = "MOBILE", "Mobile app"
        MANUAL = "MANUAL", "Manual (HR)"
        CORRECTION = "CORRECTION", "Approved correction request"
        SYSTEM = "SYSTEM", "System"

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

    check_in_source = models.CharField(max_length=20, choices=Source.choices, blank=True)
    check_out_source = models.CharField(max_length=20, choices=Source.choices, blank=True)
    excused_minutes = models.PositiveIntegerField(
        default=0,
        help_text="Minutes covered by approved permission requests (not penalised)",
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


class MobilePunch(TimeStampedModel):
    """
    Every check-in / check-out attempt made from the mobile app — accepted or
    rejected — with the evidence used to decide (GPS, device, selfie).
    """

    class PunchType(models.TextChoices):
        CHECK_IN = "CHECK_IN", "Check In"
        CHECK_OUT = "CHECK_OUT", "Check Out"

    class Result(models.TextChoices):
        ACCEPTED = "ACCEPTED", "Accepted"
        REJECTED = "REJECTED", "Rejected"

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="mobile_punches")
    punch_type = models.CharField(max_length=10, choices=PunchType.choices)
    timestamp = models.DateTimeField(db_index=True, help_text="Server time of the punch")
    device = models.ForeignKey(
        "accounts.MobileDevice", on_delete=models.SET_NULL, null=True, blank=True, related_name="punches"
    )
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    accuracy_meters = models.FloatField(null=True, blank=True)
    is_mock_location = models.BooleanField(default=False, help_text="Reported by the OS as a fake GPS fix")
    wifi_bssid = models.CharField(max_length=32, blank=True)
    location = models.ForeignKey(
        WorkLocation, on_delete=models.SET_NULL, null=True, blank=True, related_name="punches"
    )
    distance_meters = models.FloatField(null=True, blank=True, help_text="Distance to the matched/nearest site")
    selfie = models.ImageField(upload_to="attendance/selfies/%Y/%m/", null=True, blank=True)
    result = models.CharField(max_length=10, choices=Result.choices, db_index=True)
    rejection_reason = models.CharField(max_length=50, blank=True)
    rejection_message = models.CharField(max_length=255, blank=True)
    attendance = models.ForeignKey(
        AttendanceRecord, on_delete=models.SET_NULL, null=True, blank=True, related_name="mobile_punches"
    )
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        db_table = "attendance_mobile_punch"
        ordering = ["-timestamp"]
        indexes = [models.Index(fields=["employee", "timestamp"])]

    def __str__(self):
        return f"{self.employee.employee_id} {self.punch_type} {self.result} @ {self.timestamp}"
