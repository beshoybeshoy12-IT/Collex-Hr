"""
Attendance Service Layer.

All business logic lives HERE — not in views or serializers.
This service processes biometric raw logs into structured AttendanceRecords,
handles late-entry/early-exit detection, overtime calculation, and
daily attendance summaries.

Architecture:
    View → Serializer → Service → Model
    (Views are thin; Services are fat)
"""

import logging
from datetime import datetime, time, timedelta
from decimal import Decimal
from typing import Optional

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.core.exceptions import AttendanceValidationError
from apps.employees.models import Employee

from .models import AttendanceBreak, AttendanceRecord, BiometricRawLog

logger = logging.getLogger(__name__)

# Load attendance rules from settings
RULES = settings.ATTENDANCE_RULES


class AttendanceService:
    """
    Service class encapsulating all attendance business logic.

    Usage:
        service = AttendanceService()
        record = service.process_check_in(employee, timestamp)
        service.process_raw_logs()  # Batch process biometric logs
    """

    # ─── Parse Business Hours from Settings ────────────────────────────────
    WORK_START = time(*map(int, RULES["WORK_START_TIME"].split(":")))
    WORK_END = time(*map(int, RULES["WORK_END_TIME"].split(":")))
    LATE_THRESHOLD = timedelta(minutes=RULES["LATE_THRESHOLD_MINUTES"])
    EARLY_EXIT_THRESHOLD = timedelta(minutes=RULES["EARLY_EXIT_THRESHOLD_MINUTES"])
    MIN_WORK_HOURS = RULES["MIN_WORK_HOURS"]
    OVERTIME_MULTIPLIER = RULES["OVERTIME_MULTIPLIER"]

    # ─── ZKTeco Biometric Fetch Simulation ─────────────────────────────────

    def fetch_zkteco_logs(self, device_ip="192.168.1.201", port=4370):
        """
        Simulate fetching logs from a ZKTeco device.
        In production, use `from zk import ZK` to connect.
        """
        logger.info(f"Connecting to ZKTeco device at {device_ip}:{port}...")
        
        # Simulated raw data from device
        simulated_logs = [
            {"user_id": "EMP-001", "timestamp": timezone.now(), "punch": 0}, # 0=CheckIn
            {"user_id": "EMP-002", "timestamp": timezone.now(), "punch": 1}, # 1=CheckOut
        ]
        
        new_logs = 0
        for log in simulated_logs:
            try:
                employee = Employee.objects.get(biometric_id=log["user_id"])
                
                # Map punch to LogType
                log_type = BiometricRawLog.LogType.CHECK_IN if log["punch"] == 0 else BiometricRawLog.LogType.CHECK_OUT
                
                # Handle Duplicates: get_or_create ensures we don't save the same log twice
                obj, created = BiometricRawLog.objects.get_or_create(
                    biometric_id=employee.biometric_id,
                    timestamp=log["timestamp"],
                    log_type=log_type,
                    defaults={"device_id": device_ip}
                )
                if created:
                    new_logs += 1
            except Employee.DoesNotExist:
                logger.warning(f"ZKTeco sync: User {log['user_id']} not found in our system.")
        
        logger.info(f"ZKTeco sync complete: fetched {new_logs} new logs.")
        return new_logs

    # ─── Check-In Processing ──────────────────────────────────────────────

    def process_check_in(
        self,
        employee: Employee,
        timestamp: datetime,
    ) -> AttendanceRecord:
        """
        Process an employee check-in event.

        Creates or updates the daily AttendanceRecord.
        Evaluates late-entry based on business rules.
        """
        date = timestamp.date()

        record, created = AttendanceRecord.objects.get_or_create(
            employee=employee,
            date=date,
            defaults={
                "first_check_in": timestamp,
                "status": AttendanceRecord.Status.PRESENT,
            },
        )

        if created:
            # Evaluate late entry using the employee's assigned shift
            late_info = self._evaluate_late_entry(employee, timestamp)
            record.is_late_entry = late_info["is_late"]
            record.late_entry_minutes = late_info["minutes_late"]
            if late_info["is_late"]:
                record.status = AttendanceRecord.Status.LATE
                record.remarks = f"Late arrival: {late_info['minutes_late']} minutes after grace period."
            record.save()
        else:
            # Already checked in today — update only if this is earlier
            if record.first_check_in and timestamp < record.first_check_in:
                record.first_check_in = timestamp
                late_info = self._evaluate_late_entry(employee, timestamp)
                record.is_late_entry = late_info["is_late"]
                record.late_entry_minutes = late_info["minutes_late"]
                record.save()

        return record

    # ─── Check-Out Processing ─────────────────────────────────────────────

    def process_check_out(
        self,
        employee: Employee,
        timestamp: datetime,
    ) -> AttendanceRecord:
        """
        Process an employee check-out event.

        Updates the daily AttendanceRecord with:
          - last_check_out time
          - total_work_hours calculation
          - overtime detection
          - early-exit evaluation
        """
        date = timestamp.date()

        try:
            record = AttendanceRecord.objects.get(employee=employee, date=date)
        except AttendanceRecord.DoesNotExist:
            raise AttendanceValidationError(
                f"No check-in found for {employee.employee_id} on {date}. "
                "Cannot process check-out without a prior check-in."
            )

        record.last_check_out = timestamp

        # Evaluate early exit
        early_info = self._evaluate_early_exit(employee, timestamp)
        record.is_early_exit = early_info["is_early"]
        record.early_exit_minutes = early_info["minutes_early"]

        # Calculate work hours
        if record.first_check_in:
            work_duration = timestamp - record.first_check_in
            net_minutes = work_duration.total_seconds() / 60 - record.total_break_minutes
            record.total_work_hours = Decimal(str(round(max(net_minutes / 60, 0), 2)))

            # Shift-based Overtime calculation
            shift_hours = self.MIN_WORK_HOURS
            if employee.shift:
                # calculate shift hours
                s_delta = datetime.combine(date, employee.shift.end_time) - datetime.combine(date, employee.shift.start_time)
                shift_hours = s_delta.total_seconds() / 3600

            if record.total_work_hours > shift_hours:
                record.overtime_hours = record.total_work_hours - Decimal(str(shift_hours))

            # Half-day detection
            if record.total_work_hours < Decimal(str(shift_hours)) / 2:
                record.status = AttendanceRecord.Status.HALF_DAY

        if early_info["is_early"]:
            record.remarks += (
                f" Early exit: {early_info['minutes_early']} minutes before end time."
            )

        record.save()
        logger.info(
            "Check-out recorded: %s at %s (hours=%.2f, overtime=%.2f)",
            employee.employee_id,
            timestamp,
            record.total_work_hours,
            record.overtime_hours,
        )

        return record

    # ─── Break Processing ─────────────────────────────────────────────────

    def process_break_start(
        self,
        employee: Employee,
        timestamp: datetime,
    ) -> AttendanceBreak:
        """Record the start of a break."""
        date = timestamp.date()

        try:
            record = AttendanceRecord.objects.get(employee=employee, date=date)
        except AttendanceRecord.DoesNotExist:
            raise AttendanceValidationError(
                f"No attendance record found for {employee.employee_id} on {date}."
            )

        break_entry = AttendanceBreak.objects.create(
            attendance=record,
            break_start=timestamp,
        )
        logger.info("Break started: %s at %s", employee.employee_id, timestamp)
        return break_entry

    def process_break_end(
        self,
        employee: Employee,
        timestamp: datetime,
    ) -> Optional[AttendanceBreak]:
        """Record the end of a break and calculate duration."""
        date = timestamp.date()

        try:
            record = AttendanceRecord.objects.get(employee=employee, date=date)
        except AttendanceRecord.DoesNotExist:
            raise AttendanceValidationError(
                f"No attendance record found for {employee.employee_id} on {date}."
            )

        # Find the latest open break
        open_break = (
            AttendanceBreak.objects.filter(
                attendance=record,
                break_end__isnull=True,
            )
            .order_by("-break_start")
            .first()
        )

        if not open_break:
            logger.warning(
                "Break end without break start: %s at %s",
                employee.employee_id,
                timestamp,
            )
            return None

        open_break.break_end = timestamp
        duration = (timestamp - open_break.break_start).total_seconds() / 60
        open_break.duration_minutes = int(duration)
        open_break.save()

        # Update total break minutes on the attendance record
        total_breaks = (
            AttendanceBreak.objects.filter(attendance=record)
            .exclude(break_end__isnull=True)
            .values_list("duration_minutes", flat=True)
        )
        record.total_break_minutes = sum(total_breaks)
        record.save(update_fields=["total_break_minutes", "updated_at"])

        logger.info(
            "Break ended: %s at %s (duration=%d min)",
            employee.employee_id,
            timestamp,
            open_break.duration_minutes,
        )

        return open_break

    # ─── Batch Processing (for Celery tasks) ──────────────────────────────

    @transaction.atomic
    def process_raw_logs(self, batch_size: int = 500) -> dict:
        """
        Process unprocessed BiometricRawLog entries in bulk.

        Called by the Celery periodic task to convert raw device
        logs into structured AttendanceRecords.

        Returns:
            dict with counts of processed logs by type.
        """
        unprocessed = BiometricRawLog.objects.filter(
            is_processed=False
        ).order_by("timestamp")[:batch_size]

        stats = {"check_in": 0, "check_out": 0, "break_start": 0, "break_end": 0}

        for log in unprocessed:
            try:
                employee = Employee.objects.get(biometric_id=log.biometric_id)
            except Employee.DoesNotExist:
                logger.warning(
                    "Unknown biometric_id: %s (skipping log %s)",
                    log.biometric_id,
                    log.id,
                )
                log.is_processed = True  # Mark to avoid reprocessing
                log.save(update_fields=["is_processed"])
                continue

            try:
                if log.log_type == BiometricRawLog.LogType.CHECK_IN:
                    self.process_check_in(employee, log.timestamp)
                    stats["check_in"] += 1
                elif log.log_type == BiometricRawLog.LogType.CHECK_OUT:
                    self.process_check_out(employee, log.timestamp)
                    stats["check_out"] += 1
                elif log.log_type == BiometricRawLog.LogType.BREAK_START:
                    self.process_break_start(employee, log.timestamp)
                    stats["break_start"] += 1
                elif log.log_type == BiometricRawLog.LogType.BREAK_END:
                    self.process_break_end(employee, log.timestamp)
                    stats["break_end"] += 1

                log.is_processed = True
                log.save(update_fields=["is_processed"])

            except Exception as e:
                logger.error(
                    "Error processing log %s: %s", log.id, str(e), exc_info=True
                )

        logger.info("Batch processing complete: %s", stats)
        return stats

    def mark_absent_employees(self, date=None) -> int:
        """
        Mark employees who have no attendance record for a given day
        as ABSENT. Called by the daily Celery task.
        """
        if date is None:
            date = timezone.now().date()

        active_employees = Employee.objects.filter(
            employment_status="ACTIVE",
            is_active=True,
        )

        employees_with_records = AttendanceRecord.objects.filter(
            date=date
        ).values_list("employee_id", flat=True)

        absent_employees = active_employees.exclude(id__in=employees_with_records)

        records = []
        for emp in absent_employees:
            records.append(
                AttendanceRecord(
                    employee=emp,
                    date=date,
                    status=AttendanceRecord.Status.ABSENT,
                    remarks="Auto-marked absent (no biometric log)",
                )
            )

        created = AttendanceRecord.objects.bulk_create(records, ignore_conflicts=True)
        count = len(created)
        logger.info("Marked %d employees as absent for %s", count, date)
        return count

    # ─── Private Helpers ──────────────────────────────────────────────────

    def _evaluate_late_entry(self, employee: Employee, timestamp: datetime) -> dict:
        """Evaluate if a check-in timestamp is considered late using Shift."""
        check_in_time = timestamp.time()
        start_time = employee.shift.start_time if employee.shift else self.WORK_START
        grace_mins = employee.shift.grace_period_minutes if employee.shift else RULES["LATE_THRESHOLD_MINUTES"]

        work_start_dt = datetime.combine(timestamp.date(), start_time)
        grace_dt = work_start_dt + timedelta(minutes=grace_mins)
        grace_time = grace_dt.time()

        is_late = check_in_time > grace_time
        minutes_late = 0

        if is_late:
            actual_dt = datetime.combine(timestamp.date(), check_in_time)
            delta = actual_dt - work_start_dt
            minutes_late = int(delta.total_seconds() / 60)

        return {"is_late": is_late, "minutes_late": minutes_late}

    def _evaluate_early_exit(self, employee: Employee, timestamp: datetime) -> dict:
        """Evaluate if a check-out timestamp is considered early using Shift."""
        check_out_time = timestamp.time()
        end_time = employee.shift.end_time if employee.shift else self.WORK_END

        work_end_dt = datetime.combine(timestamp.date(), end_time)
        early_dt = work_end_dt - self.EARLY_EXIT_THRESHOLD
        early_time = early_dt.time()

        is_early = check_out_time < early_time
        minutes_early = 0

        if is_early:
            actual_dt = datetime.combine(timestamp.date(), check_out_time)
            delta = work_end_dt - actual_dt
            minutes_early = int(delta.total_seconds() / 60)

        return {"is_early": is_early, "minutes_early": minutes_early}

    def get_employee_monthly_summary(
        self,
        employee: Employee,
        year: int,
        month: int,
    ) -> dict:
        """
        Generate a monthly attendance summary for payroll integration.

        Returns:
            dict with present_days, absent_days, late_count,
            total_work_hours, total_overtime_hours, etc.
        """
        records = AttendanceRecord.objects.filter(
            employee=employee,
            date__year=year,
            date__month=month,
        )

        present = records.filter(
            status__in=[
                AttendanceRecord.Status.PRESENT,
                AttendanceRecord.Status.LATE,
            ]
        )
        absent = records.filter(status=AttendanceRecord.Status.ABSENT)
        half_days = records.filter(status=AttendanceRecord.Status.HALF_DAY)
        on_leave = records.filter(status=AttendanceRecord.Status.ON_LEAVE)

        from django.db.models import Sum

        work_hours = present.aggregate(total=Sum("total_work_hours"))["total"] or 0
        overtime = present.aggregate(total=Sum("overtime_hours"))["total"] or 0
        late_count = records.filter(is_late_entry=True).count()
        total_late_mins = records.aggregate(total=Sum("late_entry_minutes"))["total"] or 0

        return {
            "employee_id": str(employee.id),
            "employee_code": employee.employee_id,
            "year": year,
            "month": month,
            "present_days": present.count(),
            "absent_days": absent.count(),
            "half_days": half_days.count(),
            "leave_days": on_leave.count(),
            "late_count": late_count,
            "total_late_minutes": int(total_late_mins),
            "total_work_hours": float(work_hours),
            "total_overtime_hours": float(overtime),
        }


class BiometricService:
    """Service to handle communication with physical biometric devices."""

    def sync_device(self, device: BiometricDevice) -> dict:
        """
        Synchronize logs from a single device.
        In a real scenario, this would use a library like zkpython.
        """
        device.status = "SYNCING"
        device.save(update_fields=["status"])

        try:
            logger.info(f"Syncing device {device.name} at {device.ip_address}...")
            
            # Simulate network delay
            import time as time_lib
            # time_lib.sleep(1) # We won't actually sleep in the agent thread

            # Mocked data from device
            # In production: 
            # zk = ZK(device.ip_address, port=device.port)
            # conn = zk.connect()
            # logs = conn.get_attendance()
            
            # For demonstration, we'll create some random logs for existing employees
            active_employees = Employee.objects.filter(is_active=True)[:5]
            new_logs_count = 0
            
            now = timezone.now()
            
            for emp in active_employees:
                # Mock a Check-In if it doesn't exist
                log_time = now.replace(hour=8, minute=0, second=0, microsecond=0)
                obj, created = BiometricRawLog.objects.get_or_create(
                    biometric_id=emp.biometric_id or emp.employee_id,
                    timestamp=log_time,
                    log_type=BiometricRawLog.LogType.CHECK_IN,
                    defaults={"device_id": device.ip_address}
                )
                if created:
                    new_logs_count += 1
            
            device.status = "ONLINE"
            device.last_sync_time = now
            device.save(update_fields=["status", "last_sync_time"])
            
            return {
                "success": True,
                "message": f"Successfully synced {new_logs_count} new logs from {device.name}",
                "new_logs": new_logs_count
            }

        except Exception as e:
            logger.error(f"Failed to sync device {device.name}: {str(e)}")
            device.status = "ERROR"
            device.save(update_fields=["status"])
            return {"success": False, "error": str(e)}

    def sync_all_devices(self) -> dict:
        """Sync all active devices."""
        devices = BiometricDevice.objects.filter(is_active=True)
        results = []
        total_new_logs = 0
        
        for device in devices:
            res = self.sync_device(device)
            results.append({"device": device.name, "result": res})
            if res.get("success"):
                total_new_logs += res.get("new_logs", 0)
        
        return {
            "success": True,
            "total_devices": devices.count(),
            "total_new_logs": total_new_logs,
            "details": results
        }
