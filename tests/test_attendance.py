"""Attendance engine: timezone, lateness, night shifts, re-entry, auto-absence."""

from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import pytest

from apps.attendance.models import AttendanceRecord, BiometricRawLog, Holiday, Shift
from apps.attendance.services import AttendanceService
from apps.leaves.models import LeaveRequest

pytestmark = pytest.mark.django_db
CAIRO = ZoneInfo("Africa/Cairo")


def cairo(y, m, d, hh, mm=0):
    return datetime(y, m, d, hh, mm, tzinfo=CAIRO)


def test_lateness_uses_local_time(employee):
    s = AttendanceService()
    on_time = s.check_in(employee, cairo(2026, 10, 5, 9, 10))
    assert not on_time.is_late_entry and on_time.status == "PRESENT"
    late = s.check_in(employee, cairo(2026, 10, 6, 10, 30))
    assert late.is_late_entry
    assert late.late_entry_minutes == 90
    assert late.status == "LATE"


def test_biometric_logs_processed_with_local_time(employee):
    BiometricRawLog.objects.create(biometric_id="B100", device_id="d", log_type="PUNCH", timestamp=cairo(2026, 10, 5, 10, 30))
    BiometricRawLog.objects.create(biometric_id="B100", device_id="d", log_type="PUNCH", timestamp=cairo(2026, 10, 5, 18, 0))
    stats = AttendanceService().process_raw_logs()
    assert stats["errors"] == 0
    rec = AttendanceRecord.objects.get(employee=employee, date=date(2026, 10, 5))
    assert rec.is_late_entry and rec.late_entry_minutes == 90
    assert rec.last_check_out == cairo(2026, 10, 5, 18, 0)
    assert float(rec.total_work_hours) == 7.5


def test_checkout_overtime_and_early_exit(employee):
    s = AttendanceService()
    s.check_in(employee, cairo(2026, 10, 5, 9, 0))
    rec = s.check_out(employee, cairo(2026, 10, 5, 19, 0))
    assert float(rec.total_work_hours) == 10.0
    assert float(rec.overtime_hours) == 2.0
    s.check_in(employee, cairo(2026, 10, 6, 9, 0))
    rec = s.check_out(employee, cairo(2026, 10, 6, 16, 0))
    assert rec.is_early_exit and rec.early_exit_minutes == 60
    assert float(rec.overtime_hours) == 0


def test_night_shift_pairs_checkout_next_morning(employee):
    employee.shift = Shift.objects.create(name="Night", start_time=time(22), end_time=time(6))
    employee.save()
    s = AttendanceService()
    rec = s.check_in(employee, cairo(2026, 10, 5, 22, 5))
    assert rec.date == date(2026, 10, 5) and not rec.is_late_entry
    rec = s.check_out(employee, cairo(2026, 10, 6, 6, 0))
    assert rec.date == date(2026, 10, 5)
    assert float(rec.total_work_hours) == pytest.approx(7.92, abs=0.01)
    assert not rec.is_early_exit


def test_reentry_gap_counts_as_break(employee):
    s = AttendanceService()
    s.check_in(employee, cairo(2026, 10, 5, 9, 0))
    s.check_out(employee, cairo(2026, 10, 5, 13, 0))
    rec = s.check_in(employee, cairo(2026, 10, 5, 14, 0))
    assert rec.last_check_out is None and rec.total_break_minutes == 60
    rec = s.check_out(employee, cairo(2026, 10, 5, 18, 0))
    assert float(rec.total_work_hours) == 8.0


def test_mark_absent_respects_leave_holiday_weekend(employee, outsider, annual, manager, hr, admin):
    s = AttendanceService()
    # Monday 5 Oct: employee on approved leave, outsider absent
    LeaveRequest.objects.create(employee=employee, leave_type=annual, start_date=date(2026, 10, 5),
                                end_date=date(2026, 10, 5), total_days=1, reason="x", status="APPROVED")
    s.mark_absent_employees(date(2026, 10, 5))
    assert AttendanceRecord.objects.get(employee=employee, date=date(2026, 10, 5)).status == "ON_LEAVE"
    assert AttendanceRecord.objects.get(employee=outsider, date=date(2026, 10, 5)).status == "ABSENT"
    # Friday 9 Oct = weekend
    s.mark_absent_employees(date(2026, 10, 9))
    assert AttendanceRecord.objects.get(employee=outsider, date=date(2026, 10, 9)).status == "WEEKEND"
    # Holiday
    Holiday.objects.create(name="Armed Forces Day", date=date(2026, 10, 6))
    s.mark_absent_employees(date(2026, 10, 6))
    assert AttendanceRecord.objects.get(employee=outsider, date=date(2026, 10, 6)).status == "HOLIDAY"


def test_missing_checkout_flagged_and_notified(employee):
    s = AttendanceService()
    s.check_in(employee, cairo(2026, 10, 5, 9, 0))
    stats = s.mark_absent_employees(date(2026, 10, 5))
    assert stats["missing_checkout"] == 1
    assert employee.user.notifications.filter(title="Missing check-out").exists()


def test_monthly_summary_counts_unrecorded_days_absent(employee, freezer):
    freezer.move_to("2026-10-15 10:00:00+02:00")
    s = AttendanceService()
    s.check_in(employee, cairo(2026, 10, 1, 9, 0))  # Thursday
    summary = s.get_employee_monthly_summary(employee, 2026, 10)
    # Oct 1–14 has 10 working days (Fri/Sat weekends): 1 present → 9 absent (no records)
    assert summary["present_days"] == 1
    assert summary["absent_days"] == 9
    assert summary["working_days"] == 21  # 31 days − 5 Fridays − 5 Saturdays


def test_hr_manual_edit_recomputes(hr, employee):
    from .conftest import client_for

    r = client_for(hr).post("/api/v1/attendance/", {
        "employee": str(employee.id), "date": "2026-10-05",
        "first_check_in": "2026-10-05T10:00:00+03:00", "last_check_out": "2026-10-05T17:00:00+03:00",
    }, format="json")
    assert r.status_code == 201, r.data
    assert r.data["is_late_entry"] is True and r.data["is_manually_adjusted"] is True
