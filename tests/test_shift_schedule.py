"""Shift schedule: per-date shift assignments override the employee's default shift."""

from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import pytest

from apps.attendance.calendar import WorkCalendar, shift_for
from apps.attendance.models import AttendanceRecord, Shift, ShiftAssignment
from apps.attendance.services import AttendanceService

from .conftest import client_for

pytestmark = pytest.mark.django_db
CAIRO = ZoneInfo("Africa/Cairo")


@pytest.fixture(autouse=True)
def _today(freezer):
    freezer.move_to("2026-10-12 08:00:00+00:00")  # Monday


@pytest.fixture
def evening(db):
    return Shift.objects.create(name="Evening", start_time=time(14), end_time=time(22), weekend_days=[6])


def cairo(y, m, d, hh, mm=0):
    return datetime(y, m, d, hh, mm, tzinfo=CAIRO)


def test_assignment_overrides_default_shift(employee, shift, evening):
    ShiftAssignment.objects.create(employee=employee, shift=evening, start_date=date(2026, 10, 6), end_date=date(2026, 10, 8))
    assert shift_for(employee, date(2026, 10, 5)) == shift
    assert shift_for(employee, date(2026, 10, 6)) == evening
    assert shift_for(employee, date(2026, 10, 9)) == shift
    # latest start wins on overlap
    late = Shift.objects.create(name="Late", start_time=time(11), end_time=time(19))
    ShiftAssignment.objects.create(employee=employee, shift=late, start_date=date(2026, 10, 7))
    assert shift_for(employee, date(2026, 10, 7)) == late
    assert shift_for(employee, date(2026, 12, 1)) == late  # open-ended


def test_lateness_uses_assigned_shift(employee, evening):
    ShiftAssignment.objects.create(employee=employee, shift=evening, start_date=date(2026, 10, 5))
    rec = AttendanceService().check_in(employee, cairo(2026, 10, 5, 14, 10))
    assert not rec.is_late_entry and rec.shift == evening
    rec = AttendanceService().check_out(employee, cairo(2026, 10, 5, 22, 0))
    assert float(rec.total_work_hours) == pytest.approx(7.83, abs=0.01) and not rec.is_early_exit


def test_assigned_shift_weekends(employee, evening):
    ShiftAssignment.objects.create(employee=employee, shift=evening, start_date=date(2026, 10, 1), end_date=date(2026, 10, 31))
    cal = WorkCalendar(date(2026, 10, 1), date(2026, 10, 31))
    assert cal.is_working_day(employee, date(2026, 10, 9))  # Friday is a working day on this shift
    assert not cal.is_working_day(employee, date(2026, 10, 11))  # Sunday off
    assert cal.is_working_day(employee, date(2026, 11, 6)) is False  # outside range → default Fri/Sat


def test_night_assignment_pairs_checkout(employee):
    night = Shift.objects.create(name="Night", start_time=time(22), end_time=time(6))
    ShiftAssignment.objects.create(employee=employee, shift=night, start_date=date(2026, 10, 5), end_date=date(2026, 10, 5))
    s = AttendanceService()
    s.check_in(employee, cairo(2026, 10, 5, 22, 0))
    rec = s.check_out(employee, cairo(2026, 10, 6, 6, 0))
    assert rec.date == date(2026, 10, 5) and float(rec.total_work_hours) == 8.0


def test_bulk_assign_and_recalculate(employee, hr, manager, dept, evening):
    rec = AttendanceService().check_in(employee, cairo(2026, 10, 5, 14, 5))
    assert rec.is_late_entry  # late for the 09:00 default shift
    r = client_for(hr).post("/api/v1/attendance/shift-assignments/bulk/", {
        "departments": [str(dept.id)], "shift": str(evening.id), "start_date": "2026-10-05", "end_date": "2026-10-10",
    }, format="json")
    assert r.status_code == 201, r.data
    assert r.data["count"] == ShiftAssignment.objects.count() >= 2
    rec.refresh_from_db()
    assert not rec.is_late_entry and rec.shift == evening  # past day recalculated

    r = client_for(manager).get("/api/v1/attendance/shift-assignments/")
    assert r.status_code == 200 and employee.code in [a["employee_code"] for a in r.data["results"]]
    assert client_for(employee).get("/api/v1/attendance/shift-assignments/").status_code == 403
    assert client_for(manager).post("/api/v1/attendance/shift-assignments/bulk/", {
        "employees": [str(employee.id)], "shift": str(evening.id), "start_date": "2026-10-05",
    }, format="json").status_code == 403


def test_bulk_requires_targets_and_valid_range(hr, evening):
    c = client_for(hr)
    assert c.post("/api/v1/attendance/shift-assignments/bulk/", {
        "shift": str(evening.id), "start_date": "2026-10-05"}, format="json").status_code == 400


def test_deleting_assignment_recalculates(employee, hr, evening):
    a = ShiftAssignment.objects.create(employee=employee, shift=evening, start_date=date(2026, 10, 5))
    rec = AttendanceService().check_in(employee, cairo(2026, 10, 5, 14, 0))
    assert not rec.is_late_entry
    assert client_for(hr).delete(f"/api/v1/attendance/shift-assignments/{a.id}/").status_code == 204
    rec.refresh_from_db()
    assert rec.is_late_entry


def test_my_schedule(employee, evening):
    ShiftAssignment.objects.create(employee=employee, shift=evening, start_date=date(2026, 10, 14), end_date=date(2026, 10, 15))
    r = client_for(employee).get("/api/v1/me/schedule/?from=2026-10-12&to=2026-10-18")
    assert r.status_code == 200
    days = {d["date"].isoformat() if hasattr(d["date"], "isoformat") else d["date"]: d for d in r.data["data"]}
    assert len(days) == 7
    assert days["2026-10-12"]["shift"]["name"] == "Day" and days["2026-10-12"]["is_working_day"]
    assert days["2026-10-14"]["shift"]["name"] == "Evening"
    assert not days["2026-10-16"]["is_working_day"] and days["2026-10-16"]["is_weekend"]  # Friday, default shift
    assert client_for(employee).get("/api/v1/me/schedule/?from=2026-10-12&to=2026-12-31").status_code == 400


def test_home_shows_assigned_shift(employee, evening):
    ShiftAssignment.objects.create(employee=employee, shift=evening, start_date=date(2026, 10, 12))
    r = client_for(employee).get("/api/v1/me/home/")
    assert r.status_code == 200
    assert r.data["data"]["today"]["shift"]["name"] == "Evening"


def test_daily_close_uses_assigned_weekend(employee, evening):
    ShiftAssignment.objects.create(employee=employee, shift=evening, start_date=date(2026, 10, 1))
    AttendanceService().mark_absent_employees(date(2026, 10, 9))  # Friday: working day on Evening
    assert AttendanceRecord.objects.get(employee=employee, date=date(2026, 10, 9)).status == "ABSENT"
    AttendanceService().mark_absent_employees(date(2026, 10, 11))  # Sunday: off
    assert AttendanceRecord.objects.get(employee=employee, date=date(2026, 10, 11)).status == "WEEKEND"


def test_new_shift_applied_to_company_units_or_people(admin, hr, manager, employee, outsider, dept, evening):
    from apps.employees.models import Department

    api = client_for(hr)
    body = {"name": "Night", "start_time": "22:00", "end_time": "06:00", "weekend_days": [4, 5]}

    # chosen employees only
    r = api.post("/api/v1/attendance/shifts/", {**body, "apply_to": "employees", "apply_employees": [str(employee.id)]}, format="json")
    assert r.status_code == 201, r.data
    night = Shift.objects.get(pk=r.data["id"])
    employee.refresh_from_db(); manager.refresh_from_db()
    assert employee.shift == night and manager.shift != night
    assert r.data["employee_count"] == 1

    # a unit takes in everything under it
    child = Department.objects.create(name="Child", code="CH", kind="DEPARTMENT", parent=dept)
    dept.kind = "DIRECTORATE"; dept.save()
    outsider.department = child; outsider.save()
    r = api.patch(f"/api/v1/attendance/shifts/{evening.id}/", {"apply_to": "departments", "apply_departments": [str(dept.id)]}, format="json")
    assert r.status_code == 200, r.data
    outsider.refresh_from_db(); employee.refresh_from_db()
    assert outsider.shift == evening and employee.shift == evening

    # the whole company; "keep" leaves people where they are
    api.patch(f"/api/v1/attendance/shifts/{night.id}/", {"apply_to": "company"}, format="json")
    api.patch(f"/api/v1/attendance/shifts/{evening.id}/", {"name": "Evening 2"}, format="json")
    from apps.employees.models import Employee
    assert set(Employee.objects.filter(is_active=True).values_list("shift", flat=True)) == {night.id}

    # a target is required for units / employees
    r = api.patch(f"/api/v1/attendance/shifts/{night.id}/", {"apply_to": "departments"}, format="json")
    assert r.status_code == 400
