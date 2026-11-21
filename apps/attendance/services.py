"""
Attendance Service Layer.

All business logic lives HERE — not in views or serializers.
This service turns punches (biometric device, mobile app, HR edits) into
structured AttendanceRecords: late-entry / early-exit detection, breaks,
overtime, night shifts, auto-absence and monthly summaries.

All time comparisons are done in the project timezone (settings.TIME_ZONE),
never on raw UTC values.

Architecture:
    View → Serializer → Service → Model
    (Views are thin; Services are fat)
"""

import logging
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from apps.core.exceptions import AttendanceValidationError, BiometricSyncError
from apps.core.utils import aware, daterange, local_today, month_bounds, to_local
from apps.employees.models import Employee

from .calendar import WorkCalendar, approved_leave_on, approved_mission_on, shift_for
from .models import AttendanceBreak, AttendanceRecord, BiometricDevice, BiometricRawLog

_UNSET = object()

logger = logging.getLogger(__name__)

# Load attendance rules from settings
RULES = settings.ATTENDANCE_RULES

# A check-out more than this long after the check-in is not paired with it.
MAX_SHIFT_SPAN = timedelta(hours=20)

Status = AttendanceRecord.Status
Source = AttendanceRecord.Source


def _minutes(delta: timedelta) -> int:
    return int(delta.total_seconds() // 60)


class AttendanceService:
    """
    Service class encapsulating all attendance business logic.

    Usage:
        service = AttendanceService()
        record = service.check_in(employee, timestamp, source=Source.MOBILE)
        service.process_raw_logs()  # Batch process biometric logs
    """

    # ─── Parse Business Hours from Settings ────────────────────────────────
    WORK_START = time(*map(int, RULES["WORK_START_TIME"].split(":")))
    WORK_END = time(*map(int, RULES["WORK_END_TIME"].split(":")))
    LATE_THRESHOLD_MINUTES = RULES["LATE_THRESHOLD_MINUTES"]
    EARLY_EXIT_THRESHOLD_MINUTES = RULES["EARLY_EXIT_THRESHOLD_MINUTES"]
    MIN_WORK_HOURS = RULES["MIN_WORK_HOURS"]
    OVERTIME_MULTIPLIER = RULES["OVERTIME_MULTIPLIER"]

    # ─── Shift helpers ────────────────────────────────────────────────────

    def shift_window(self, employee: Employee, day, shift=_UNSET):
        """Aware (start, end) datetimes of the employee's shift for an attendance day."""
        if shift is _UNSET:
            shift = shift_for(employee, day)
        start_t = shift.start_time if shift else self.WORK_START
        end_t = shift.end_time if shift else self.WORK_END
        start = aware(day, start_t)
        end = aware(day, end_t)
        if end <= start:  # night shift → ends the next day
            end += timedelta(days=1)
        return start, end

    def attendance_date_for(self, employee: Employee, timestamp: datetime):
        """
        The attendance day a punch belongs to. For a night shift, a punch in
        the early morning (before the shift end) belongs to the previous day.
        """
        local = to_local(timestamp)
        day = local.date()
        previous = shift_for(employee, day - timedelta(days=1))
        if previous is not None and previous.crosses_midnight and local.time() < previous.end_time:
            day -= timedelta(days=1)
        return day

    def open_record(self, employee: Employee, timestamp: datetime):
        """The most recent record whose check-in can be paired with a check-out at `timestamp`."""
        return (
            AttendanceRecord.objects.filter(
                employee=employee,
                first_check_in__isnull=False,
                first_check_in__lte=timestamp,
                first_check_in__gte=timestamp - MAX_SHIFT_SPAN,
            )
            .order_by("-first_check_in")
            .first()
        )

    # ─── Check-In Processing ──────────────────────────────────────────────

    @transaction.atomic
    def check_in(self, employee: Employee, timestamp: datetime, source=Source.BIOMETRIC, strict=False):
        """
        Record a check-in.

        * first check-in of the day → sets first_check_in
        * check-in after a check-out (left and came back) → the gap becomes a break
        * an earlier punch arriving late from a device → moves first_check_in back
        * strict=True (mobile) raises if the employee is already checked in
        """
        day = self.attendance_date_for(employee, timestamp)
        record, _ = AttendanceRecord.objects.select_for_update().get_or_create(
            employee=employee, date=day, defaults={"status": Status.ABSENT}
        )

        if record.first_check_in is None:
            record.first_check_in = timestamp
            record.check_in_source = source
        elif record.last_check_out and timestamp > record.last_check_out:
            gap = AttendanceBreak.objects.create(
                attendance=record,
                break_start=record.last_check_out,
                break_end=timestamp,
                duration_minutes=_minutes(timestamp - record.last_check_out),
            )
            logger.info("Re-entry for %s: %s min gap recorded as break", employee.employee_id, gap.duration_minutes)
            record.last_check_out = None
            record.check_out_source = ""
            self._sum_breaks(record)
        elif timestamp < record.first_check_in:
            record.first_check_in = timestamp
            record.check_in_source = source
        elif strict:
            raise AttendanceValidationError("You are already checked in.", code="ALREADY_CHECKED_IN")

        self.recalculate(record)
        return record

    # Backwards-compatible name
    def process_check_in(self, employee, timestamp):
        return self.check_in(employee, timestamp)

    # ─── Check-Out Processing ─────────────────────────────────────────────

    @transaction.atomic
    def check_out(self, employee: Employee, timestamp: datetime, source=Source.BIOMETRIC, strict=False):
        """
        Record a check-out against the open check-in (handles night shifts).
        A later check-out overrides an earlier one (last punch wins).
        """
        record = self.open_record(employee, timestamp)
        if record is None:
            raise AttendanceValidationError(
                "No check-in found. You must check in before checking out.",
                code="NO_CHECK_IN",
            )
        record = AttendanceRecord.objects.select_for_update().get(pk=record.pk)
        if record.last_check_out is not None and strict:
            raise AttendanceValidationError("You are already checked out.", code="ALREADY_CHECKED_OUT")

        # Close a break that was never ended
        AttendanceBreak.objects.filter(attendance=record, break_end__isnull=True).update(
            break_end=timestamp
        )
        if record.last_check_out is None or timestamp > record.last_check_out:
            record.last_check_out = timestamp
            record.check_out_source = source
        self._sum_breaks(record, recompute_open=True)
        self.recalculate(record)
        logger.info(
            "Check-out recorded: %s at %s (hours=%s, overtime=%s)",
            employee.employee_id,
            timestamp,
            record.total_work_hours,
            record.overtime_hours,
        )
        return record

    def process_check_out(self, employee, timestamp):
        return self.check_out(employee, timestamp)

    def process_punch(self, employee: Employee, timestamp: datetime, source=Source.BIOMETRIC):
        """Direction-less punch (FIRST_LAST devices): first of the day = in, later = out."""
        day = self.attendance_date_for(employee, timestamp)
        record = AttendanceRecord.objects.filter(employee=employee, date=day).first()
        if record is None or record.first_check_in is None or timestamp < record.first_check_in:
            return self.check_in(employee, timestamp, source)
        dup = settings.MOBILE_ATTENDANCE["DUPLICATE_PUNCH_SECONDS"]
        if (timestamp - record.first_check_in).total_seconds() < dup:
            return record  # double tap on the device
        return self.check_out(employee, timestamp, source)

    # ─── Break Processing ─────────────────────────────────────────────────

    def process_break_start(self, employee: Employee, timestamp: datetime) -> AttendanceBreak:
        """Record the start of a break."""
        record = self.open_record(employee, timestamp)
        if record is None:
            raise AttendanceValidationError(
                f"No attendance record found for {employee.employee_id} at {timestamp}."
            )
        break_entry = AttendanceBreak.objects.create(attendance=record, break_start=timestamp)
        logger.info("Break started: %s at %s", employee.employee_id, timestamp)
        return break_entry

    def process_break_end(self, employee: Employee, timestamp: datetime):
        """Record the end of a break and calculate duration."""
        record = self.open_record(employee, timestamp)
        if record is None:
            raise AttendanceValidationError(
                f"No attendance record found for {employee.employee_id} at {timestamp}."
            )
        open_break = (
            AttendanceBreak.objects.filter(attendance=record, break_end__isnull=True)
            .order_by("-break_start")
            .first()
        )
        if not open_break:
            logger.warning("Break end without break start: %s at %s", employee.employee_id, timestamp)
            return None

        open_break.break_end = timestamp
        open_break.duration_minutes = max(_minutes(timestamp - open_break.break_start), 0)
        open_break.save()
        self._sum_breaks(record)
        self.recalculate(record)
        return open_break

    def _sum_breaks(self, record, recompute_open=False):
        breaks = AttendanceBreak.objects.filter(attendance=record, break_end__isnull=False)
        if recompute_open:
            for b in breaks.filter(duration_minutes=0):
                b.duration_minutes = max(_minutes(b.break_end - b.break_start), 0)
                b.save(update_fields=["duration_minutes", "updated_at"])
        record.total_break_minutes = breaks.aggregate(total=Sum("duration_minutes"))["total"] or 0

    # ─── Derived fields ───────────────────────────────────────────────────

    def recalculate(self, record: AttendanceRecord, save=True):
        """
        Recompute every derived field (late, early, hours, overtime, status)
        from the raw facts on the record. Safe to call any number of times.
        """
        from apps.hr_requests.services import excused_minutes_for

        employee = record.employee
        record.excused_minutes = excused_minutes_for(employee, record.date)
        if record.first_check_in is None:
            record.is_late_entry = False
            record.late_entry_minutes = 0
            record.is_early_exit = False
            record.early_exit_minutes = 0
            record.total_work_hours = Decimal("0")
            record.overtime_hours = Decimal("0")
            if record.status not in (Status.ON_LEAVE, Status.ON_MISSION, Status.HOLIDAY, Status.WEEKEND):
                record.status = Status.ABSENT
            if save:
                record.save()
            return record

        shift = shift_for(employee, record.date)
        record.shift = shift
        start, end = self.shift_window(employee, record.date, shift)
        shift_hours = Decimal(str(round((end - start).total_seconds() / 3600, 2)))
        late_grace = shift.grace_period_minutes if shift else self.LATE_THRESHOLD_MINUTES
        early_grace = shift.early_exit_grace_minutes if shift else self.EARLY_EXIT_THRESHOLD_MINUTES
        working_day = WorkCalendar(record.date, record.date).is_working_day(employee, record.date)
        excuse_left = record.excused_minutes

        # Late entry (excused minutes from approved permissions are consumed first)
        late = max(_minutes(record.first_check_in - start), 0) if working_day else 0
        used = min(excuse_left, late)
        excuse_left -= used
        late_effective = late - used
        record.is_late_entry = late_effective > late_grace
        record.late_entry_minutes = late_effective if record.is_late_entry else 0

        record.is_early_exit = False
        record.early_exit_minutes = 0
        record.total_work_hours = Decimal("0")
        record.overtime_hours = Decimal("0")
        half_day = False

        if record.last_check_out:
            if working_day:
                early = max(_minutes(end - record.last_check_out), 0)
                early_effective = early - min(excuse_left, early)
                record.is_early_exit = early_effective > early_grace
                record.early_exit_minutes = early_effective if record.is_early_exit else 0

            net_minutes = _minutes(record.last_check_out - record.first_check_in) - record.total_break_minutes
            hours = Decimal(str(round(max(net_minutes, 0) / 60, 2)))
            record.total_work_hours = hours
            if working_day:
                record.overtime_hours = max(hours - shift_hours, Decimal("0"))
                half_day = hours + Decimal(record.excused_minutes) / 60 < shift_hours / 2
            else:
                record.overtime_hours = hours  # work on a weekend / holiday is all overtime

        if half_day:
            record.status = Status.HALF_DAY
        elif record.is_late_entry:
            record.status = Status.LATE
        else:
            record.status = Status.PRESENT

        remarks = [r for r in (record.remarks or "").split("\n") if r and not r.startswith("[auto]")]
        if record.is_late_entry:
            remarks.append(f"[auto] Late arrival: {record.late_entry_minutes} min.")
        if record.is_early_exit:
            remarks.append(f"[auto] Early exit: {record.early_exit_minutes} min.")
        if not working_day:
            remarks.append("[auto] Worked on a non-working day (counted as overtime).")
        record.remarks = "\n".join(remarks)

        if save:
            record.save()
        return record

    @transaction.atomic
    def manual_adjust(self, record, *, check_in=None, check_out=None, status=None, remarks=None,
                      user=None, source=Source.MANUAL):
        """HR / approved-correction edit of a day's punches."""
        if check_in is not None:
            record.first_check_in = check_in
            record.check_in_source = source
        if check_out is not None:
            if record.first_check_in and check_out <= record.first_check_in:
                raise AttendanceValidationError("Check-out must be after check-in.")
            record.last_check_out = check_out
            record.check_out_source = source
        record.is_manually_adjusted = True
        record.adjusted_by = user
        if remarks:
            record.remarks = "\n".join(filter(None, [record.remarks, remarks]))
        if status in (Status.ON_LEAVE, Status.ON_MISSION, Status.HOLIDAY, Status.WEEKEND) and record.first_check_in is None:
            record.status = status
            record.save()
            return record
        self.recalculate(record)
        if status and status != record.status:
            record.status = status
            record.save(update_fields=["status", "updated_at"])
        return record

    # ─── Batch Processing (for Celery tasks) ──────────────────────────────

    def process_raw_logs(self, batch_size: int = 500) -> dict:
        """
        Process unprocessed BiometricRawLog entries in timestamp order.

        Each log is processed in its own transaction, so one bad log does not
        roll back the whole batch.
        """
        unprocessed = list(
            BiometricRawLog.objects.filter(is_processed=False).order_by("timestamp")[:batch_size]
        )
        stats = {"check_in": 0, "check_out": 0, "punch": 0, "break_start": 0, "break_end": 0,
                 "unknown_employee": 0, "errors": 0}
        employees = {
            e.biometric_id: e
            for e in Employee.objects.filter(
                biometric_id__in={log.biometric_id for log in unprocessed}
            ).select_related("shift")
        }

        for log in unprocessed:
            employee = employees.get(log.biometric_id)
            if employee is None:
                logger.warning("Unknown biometric_id: %s (skipping log %s)", log.biometric_id, log.id)
                stats["unknown_employee"] += 1
                log.is_processed = True  # Mark to avoid reprocessing
                log.save(update_fields=["is_processed"])
                continue

            try:
                with transaction.atomic():
                    if log.log_type == BiometricRawLog.LogType.CHECK_IN:
                        self.check_in(employee, log.timestamp)
                        stats["check_in"] += 1
                    elif log.log_type == BiometricRawLog.LogType.CHECK_OUT:
                        self.check_out(employee, log.timestamp)
                        stats["check_out"] += 1
                    elif log.log_type == BiometricRawLog.LogType.PUNCH:
                        self.process_punch(employee, log.timestamp)
                        stats["punch"] += 1
                    elif log.log_type == BiometricRawLog.LogType.BREAK_START:
                        self.process_break_start(employee, log.timestamp)
                        stats["break_start"] += 1
                    elif log.log_type == BiometricRawLog.LogType.BREAK_END:
                        self.process_break_end(employee, log.timestamp)
                        stats["break_end"] += 1
                    log.is_processed = True
                    log.save(update_fields=["is_processed"])
            except AttendanceValidationError as e:
                # Business-rule problem (e.g. check-out without check-in): don't retry forever
                logger.warning("Log %s skipped: %s", log.id, e.detail)
                BiometricRawLog.objects.filter(pk=log.pk).update(is_processed=True)
                stats["errors"] += 1
            except Exception as e:
                logger.error("Error processing log %s: %s", log.id, str(e), exc_info=True)
                stats["errors"] += 1

        logger.info("Batch processing complete: %s", stats)
        return stats

    def mark_absent_employees(self, date=None) -> dict:
        """
        Close an attendance day (default: yesterday) for every active employee:

        * no record + approved leave   → ON_LEAVE
        * no record + approved mission → ON_MISSION
        * no record + holiday/weekend  → HOLIDAY / WEEKEND
        * no record otherwise          → ABSENT
        * checked in but never out     → flagged "Missing check-out" + employee notified
        """
        from apps.notifications.services import Category, notify

        if date is None:
            date = local_today() - timedelta(days=1)
        calendar = WorkCalendar(date, date)
        stats = {"absent": 0, "on_leave": 0, "on_mission": 0, "holiday": 0, "weekend": 0, "missing_checkout": 0}

        employees = (
            Employee.objects.filter(
                is_active=True,
                attendance_exempt=False,
                employment_status__in=[Employee.EmploymentStatus.ACTIVE, Employee.EmploymentStatus.PROBATION,
                                       Employee.EmploymentStatus.ON_LEAVE],
                date_of_joining__lte=date,
            )
            .filter(Q(date_of_leaving__isnull=True) | Q(date_of_leaving__gte=date))
            .select_related("shift", "user")
        )
        calendar.preload_assignments(employees)
        from apps.employees.actions import suspended_employee_ids

        suspended = suspended_employee_ids(date)
        employees = [e for e in employees if e.id not in suspended]
        existing = {
            r.employee_id: r for r in AttendanceRecord.objects.filter(date=date, employee__in=employees)
        }

        to_create = []
        for emp in employees:
            record = existing.get(emp.id)
            if record is not None:
                if record.first_check_in and not record.last_check_out and "Missing check-out" not in record.remarks:
                    record.remarks = "\n".join(filter(None, [record.remarks, "Missing check-out"]))
                    record.save(update_fields=["remarks", "updated_at"])
                    stats["missing_checkout"] += 1
                    notify(
                        emp.user,
                        "Missing check-out",
                        f"You did not check out on {date}. Submit an attendance correction request.",
                        category=Category.ATTENDANCE,
                        data={"type": "attendance", "id": record.id, "date": date},
                    )
                continue

            status, remark = Status.ABSENT, "Auto-marked absent (no attendance)"
            holiday = calendar.holiday_on(date)
            leave = approved_leave_on(emp, date)
            mission = approved_mission_on(emp, date)
            if leave is not None:
                status, remark = Status.ON_LEAVE, f"Approved leave: {leave.leave_type.name}"
                stats["on_leave"] += 1
            elif mission is not None:
                status, remark = Status.ON_MISSION, "Approved mission"
                stats["on_mission"] += 1
            elif holiday is not None:
                status, remark = Status.HOLIDAY, holiday.name
                stats["holiday"] += 1
            elif calendar.is_weekend(emp, date):
                status, remark = Status.WEEKEND, "Weekend"
                stats["weekend"] += 1
            else:
                stats["absent"] += 1
            to_create.append(AttendanceRecord(employee=emp, date=date, status=status, remarks=remark,
                                              shift=calendar.shift_for(emp, date)))

        AttendanceRecord.objects.bulk_create(to_create, ignore_conflicts=True)
        logger.info("Closed attendance day %s: %s", date, stats)
        return stats

    # ─── Monthly summary ──────────────────────────────────────────────────

    def get_employee_monthly_summary(self, employee: Employee, year: int, month: int) -> dict:
        """Summary of one calendar month, used by the app and by payroll."""
        first, last = month_bounds(year, month)
        return {**self.get_employee_period_summary(employee, first, last), "year": year, "month": month}

    def get_employee_period_summary(self, employee: Employee, first, last) -> dict:
        """
        Day-by-day classification of any period (reports "from … to …").

        Every expected working day (up to yesterday) is exactly one of:
        present / late / half-day / paid leave / unpaid leave / mission / absent.
        A working day with no record and no leave is absent.
        """
        from apps.hr_requests.models import EmployeeRequest
        from apps.leaves.models import LeaveRequest

        cutoff = min(last, local_today() - timedelta(days=1))
        calendar = WorkCalendar(first, last)
        records = {r.date: r for r in AttendanceRecord.objects.filter(employee=employee, date__range=(first, last))}
        leaves = list(
            LeaveRequest.objects.filter(
                employee=employee, status=LeaveRequest.Status.APPROVED,
                start_date__lte=last, end_date__gte=first,
            ).select_related("leave_type")
        )
        missions = list(
            EmployeeRequest.objects.filter(
                employee=employee, request_type=EmployeeRequest.RequestType.MISSION,
                status=EmployeeRequest.Status.APPROVED, start_date__lte=last, end_date__gte=first,
            )
        )

        from apps.employees.actions import suspensions_between

        suspensions = suspensions_between(employee, first, last)

        def leave_for(d):
            return next((lv for lv in leaves if lv.start_date <= d <= lv.end_date), None)

        def suspension_for(d):
            return next((s for s in suspensions if s.start_date <= d <= s.end_date), None)

        def mission_for(d):
            return next((m for m in missions if m.start_date <= d <= (m.end_date or m.start_date)), None)

        c = dict(present_days=0, late_days=0, half_days=0, absent_days=0, paid_leave_days=0,
                 unpaid_leave_days=0, mission_days=0, holiday_days=0, weekend_days=0, suspension_days=0)
        # unpaid share of suspension days (precautionary = full pay → 0)
        suspension_unpaid = Decimal("0")
        working_days = 0
        for d in daterange(first, last):
            if not calendar.is_working_day(employee, d):
                if calendar.holiday_on(d) is not None:
                    c["holiday_days"] += 1
                elif calendar.is_weekend(employee, d):
                    c["weekend_days"] += 1
                continue
            working_days += 1
            rec = records.get(d)
            if rec is not None and rec.first_check_in is not None:
                if rec.status == Status.HALF_DAY:
                    c["half_days"] += 1
                elif rec.status == Status.LATE:
                    c["late_days"] += 1
                    c["present_days"] += 1
                else:
                    c["present_days"] += 1
                continue
            suspension = suspension_for(d)
            if suspension is not None:
                c["suspension_days"] += 1
                suspension_unpaid += Decimal(100 - suspension.pay_percent) / 100
                continue
            leave = leave_for(d)
            if leave is not None:
                c["paid_leave_days" if leave.leave_type.is_paid else "unpaid_leave_days"] += 1
                continue
            if mission_for(d) is not None or (rec is not None and rec.status == Status.ON_MISSION):
                c["mission_days"] += 1
                continue
            if employee.attendance_exempt:
                c["present_days"] += 1
                continue
            if d <= cutoff:
                c["absent_days"] += 1

        agg = AttendanceRecord.objects.filter(employee=employee, date__range=(first, last)).aggregate(
            work=Sum("total_work_hours"),
            overtime=Sum("overtime_hours"),
            late_minutes=Sum("late_entry_minutes"),
            early_minutes=Sum("early_exit_minutes"),
        )
        all_records = records.values()
        return {
            "employee_id": str(employee.id),
            "employee_code": employee.code,
            "from_date": first,
            "to_date": last,
            "working_days": working_days,
            **c,
            "suspension_unpaid_days": suspension_unpaid,
            # kept for older clients: leave_days = paid + unpaid
            "leave_days": c["paid_leave_days"] + c["unpaid_leave_days"],
            "late_count": sum(1 for r in all_records if r.is_late_entry),
            "total_late_minutes": int(agg["late_minutes"] or 0),
            "early_exit_count": sum(1 for r in all_records if r.is_early_exit),
            "total_early_exit_minutes": int(agg["early_minutes"] or 0),
            "total_work_hours": float(agg["work"] or 0),
            "total_overtime_hours": float(agg["overtime"] or 0),
        }


class BiometricService:
    """Communication with physical ZKTeco-compatible biometric devices (via pyzk)."""

    # ZKTeco punch state → our log type
    STATE_MAP = {
        0: BiometricRawLog.LogType.CHECK_IN,
        1: BiometricRawLog.LogType.CHECK_OUT,
        2: BiometricRawLog.LogType.BREAK_START,
        3: BiometricRawLog.LogType.BREAK_END,
        4: BiometricRawLog.LogType.CHECK_IN,   # overtime in
        5: BiometricRawLog.LogType.CHECK_OUT,  # overtime out
    }

    def _fetch(self, device: BiometricDevice):
        """Return a list of (user_id, aware_timestamp, punch_state) from the device."""
        if settings.BIOMETRIC_SIMULATE:
            return self._simulated_logs()
        try:
            from zk import ZK
        except ImportError as exc:  # pragma: no cover
            raise BiometricSyncError("pyzk is not installed on the server.") from exc

        zk = ZK(device.ip_address, port=device.port, timeout=15, password=device.password,
                force_udp=False, ommit_ping=True)
        conn = None
        try:
            conn = zk.connect()
            conn.disable_device()
            records = conn.get_attendance()
        except Exception as exc:
            raise BiometricSyncError(f"Could not read from {device.name}: {exc}") from exc
        finally:
            if conn is not None:
                try:
                    conn.enable_device()
                    conn.disconnect()
                except Exception:
                    pass

        tz = timezone.get_current_timezone()
        since = (device.last_sync_time or timezone.now() - timedelta(days=31)) - timedelta(days=1)
        result = []
        for rec in records:
            ts = rec.timestamp
            if timezone.is_naive(ts):
                ts = timezone.make_aware(ts, tz)  # devices store local wall-clock time
            if ts >= since:
                result.append((str(rec.user_id), ts, getattr(rec, "punch", 0)))
        return result

    def _simulated_logs(self):
        now = timezone.localtime()
        out = []
        for emp in Employee.objects.filter(is_active=True).exclude(biometric_id__isnull=True)[:5]:
            out.append((emp.biometric_id, now.replace(hour=8, minute=55, second=0, microsecond=0), 0))
        return out

    def sync_device(self, device: BiometricDevice) -> dict:
        """Pull new logs from one device into BiometricRawLog, then process them."""
        device.status = "SYNCING"
        device.save(update_fields=["status"])
        try:
            logs = self._fetch(device)
        except BiometricSyncError as exc:
            device.status = "ERROR"
            device.last_error = str(exc.detail)
            device.save(update_fields=["status", "last_error"])
            logger.error("Failed to sync device %s: %s", device.name, exc.detail)
            return {"success": False, "error": str(exc.detail)}

        new_logs = 0
        for user_id, ts, state in logs:
            if device.punch_mode == "STATE":
                log_type = self.STATE_MAP.get(int(state or 0), BiometricRawLog.LogType.PUNCH)
            else:
                log_type = BiometricRawLog.LogType.PUNCH
            _, created = BiometricRawLog.objects.get_or_create(
                biometric_id=user_id,
                timestamp=ts,
                log_type=log_type,
                defaults={"device_id": str(device.id)},
            )
            new_logs += int(created)

        device.status = "ONLINE"
        device.last_error = ""
        device.last_sync_time = timezone.now()
        device.save(update_fields=["status", "last_sync_time", "last_error"])
        stats = AttendanceService().process_raw_logs(batch_size=5000)
        return {
            "success": True,
            "message": f"Synced {new_logs} new logs from {device.name}",
            "new_logs": new_logs,
            "processed": stats,
        }

    def sync_all_devices(self) -> dict:
        """Sync all active devices."""
        devices = list(BiometricDevice.objects.filter(is_active=True))
        results = []
        total_new_logs = 0
        for device in devices:
            res = self.sync_device(device)
            results.append({"device": device.name, "result": res})
            if res.get("success"):
                total_new_logs += res.get("new_logs", 0)
        return {
            "success": True,
            "total_devices": len(devices),
            "total_new_logs": total_new_logs,
            "details": results,
        }
