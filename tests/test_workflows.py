"""Leave / request approval workflows and their effects."""

from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from apps.attendance.models import AttendanceRecord
from apps.attendance.services import AttendanceService
from apps.audit.models import AuditLog
from apps.hr_requests.models import EmployeeRequest
from apps.leaves.models import LeaveBalance, LeaveRequest
from apps.payroll.models import Loan

from .conftest import client_for

pytestmark = pytest.mark.django_db
CAIRO = ZoneInfo("Africa/Cairo")


@pytest.fixture(autouse=True)
def _today(freezer):
    freezer.move_to("2026-10-05 08:00:00+00:00")  # Monday


def apply_leave(c, annual, start, end, **extra):
    return c.post("/api/v1/leaves/requests/", {
        "leave_type": str(annual.id), "start_date": start, "end_date": end, "reason": "Vacation", **extra,
    }, format="json")


def test_leave_days_exclude_weekend_and_two_step_approval(employee, manager, hr, annual):
    c = client_for(employee)
    r = apply_leave(c, annual, "2026-10-08", "2026-10-12")  # Thu..Mon → Thu, Sun, Mon = 3 days
    assert r.status_code == 201, r.data
    assert r.data["total_days"] == "3.0"
    leave_id = r.data["id"]
    assert manager.user.notifications.filter(category="LEAVE").exists()

    r = client_for(manager).post(f"/api/v1/leaves/requests/{leave_id}/approve/", {"remarks": "ok"}, format="json")
    assert r.status_code == 200 and r.data["data"]["status"] == "MANAGER_APPROVED"
    assert hr.user.notifications.filter(title__icontains="awaiting HR").exists()

    r = client_for(hr).post(f"/api/v1/leaves/requests/{leave_id}/approve/")
    assert r.data["data"]["status"] == "APPROVED"
    balance = LeaveBalance.objects.get(employee=employee, leave_type=annual, year=2026)
    assert balance.total_used == Decimal("3") and balance.total_remaining == Decimal("18")
    assert employee.user.notifications.filter(title__icontains="approved").exists()

    # Cancel before it starts → refund
    r = c.post(f"/api/v1/leaves/requests/{leave_id}/cancel/")
    assert r.data["data"]["status"] == "CANCELLED"
    balance.refresh_from_db()
    assert balance.total_remaining == Decimal("21")


def test_leave_validation(employee, annual):
    c = client_for(employee)
    assert apply_leave(c, annual, "2026-10-12", "2026-10-08").status_code == 400  # end < start
    assert apply_leave(c, annual, "2026-10-09", "2026-10-10").status_code == 400  # weekend only
    assert apply_leave(c, annual, "2026-10-12", "2026-10-12").status_code == 201
    r = apply_leave(c, annual, "2026-10-11", "2026-10-13")
    assert r.status_code == 400 and "overlapping" in r.data["detail"]
    r = apply_leave(c, annual, "2026-11-01", "2026-12-31")
    assert r.status_code == 400 and r.data["error"]["code"] == "INSUFFICIENT_LEAVE_BALANCE"


def test_half_day_leave(employee, annual):
    r = apply_leave(client_for(employee), annual, "2026-10-12", "2026-10-12", is_half_day=True)
    assert r.status_code == 201 and r.data["total_days"] == "0.5"


def test_employee_cannot_edit_submitted_leave(employee, annual):
    c = client_for(employee)
    leave_id = apply_leave(c, annual, "2026-10-12", "2026-10-12").data["id"]
    # editing is for leave administrators only
    assert c.patch(f"/api/v1/leaves/requests/{leave_id}/", {"total_days": "0"}, format="json").status_code == 403


def test_permission_request_excuses_lateness(employee, manager):
    s = AttendanceService()
    rec = s.check_in(employee, datetime(2026, 10, 5, 10, 30, tzinfo=CAIRO))
    assert rec.is_late_entry
    r = client_for(employee).post("/api/v1/requests/", {
        "request_type": "PERMISSION", "permission_kind": "LATE_ARRIVAL",
        "start_date": "2026-10-05", "from_time": "09:00", "to_time": "10:30", "reason": "Doctor",
    }, format="json")
    assert r.status_code == 201, r.data
    assert r.data["duration_minutes"] == 90
    r = client_for(manager).post(f"/api/v1/requests/{r.data['id']}/approve/")
    assert r.data["data"]["status"] == "APPROVED"  # manager approval is final for permissions
    rec.refresh_from_db()
    assert not rec.is_late_entry and rec.excused_minutes == 90 and rec.status == "PRESENT"


def test_permission_monthly_limit(employee, settings):
    settings.REQUEST_POLICIES = {**settings.REQUEST_POLICIES, "PERMISSION_MAX_PER_MONTH": 1}
    c = client_for(employee)
    body = {"request_type": "PERMISSION", "permission_kind": "EARLY_LEAVE", "start_date": "2026-10-05",
            "from_time": "16:00", "to_time": "17:00"}
    assert c.post("/api/v1/requests/", body, format="json").status_code == 201
    r = c.post("/api/v1/requests/", {**body, "start_date": "2026-10-06"}, format="json")
    assert r.status_code == 400 and "limit" in r.data["detail"]


def test_attendance_correction_two_step(employee, manager, hr):
    r = client_for(employee).post("/api/v1/requests/", {
        "request_type": "ATTENDANCE_CORRECTION", "start_date": "2026-10-04",
        "corrected_check_in": "2026-10-04T09:00:00+03:00", "corrected_check_out": "2026-10-04T17:00:00+03:00",
        "reason": "Forgot to punch",
    }, format="json")
    assert r.status_code == 201, r.data
    rid = r.data["id"]
    assert client_for(manager).post(f"/api/v1/requests/{rid}/approve/").data["data"]["status"] == "MANAGER_APPROVED"
    assert client_for(hr).post(f"/api/v1/requests/{rid}/approve/").data["data"]["status"] == "APPROVED"
    rec = AttendanceRecord.objects.get(employee=employee, date=date(2026, 10, 4))
    assert rec.check_in_source == "CORRECTION" and float(rec.total_work_hours) == 8.0


def test_salary_advance_creates_loan(employee, hr, manager):
    r = client_for(employee).post("/api/v1/requests/", {
        "request_type": "SALARY_ADVANCE", "amount": "3000", "installments": 3, "reason": "Emergency",
    }, format="json")
    assert r.status_code == 201, r.data
    # managers cannot approve HR-only types
    assert client_for(manager).post(f"/api/v1/requests/{r.data['id']}/approve/").status_code == 400
    client_for(hr).post(f"/api/v1/requests/{r.data['id']}/approve/")
    loan = Loan.objects.get(employee=employee)
    assert loan.installment_set.count() == 3
    assert [(i.year, i.month, i.amount) for i in loan.installment_set.all()] == [
        (2026, 11, Decimal("1000.00")), (2026, 12, Decimal("1000.00")), (2027, 1, Decimal("1000.00"))]


def test_salary_advance_limit(employee):
    r = client_for(employee).post("/api/v1/requests/", {
        "request_type": "SALARY_ADVANCE", "amount": "50000", "installments": 3, "reason": "x",
    }, format="json")
    assert r.status_code == 400


def test_salary_certificate_pdf_generated(employee, hr):
    r = client_for(employee).post("/api/v1/requests/", {
        "request_type": "SALARY_CERTIFICATE", "addressed_to": "National Bank of Egypt",
    }, format="json")
    assert r.status_code == 201, r.data
    r = client_for(hr).post(f"/api/v1/requests/{r.data['id']}/approve/")
    req = EmployeeRequest.objects.get(pk=r.data["data"]["id"])
    assert req.result_file.name.endswith(".pdf")
    assert req.result_file.read(4) == b"%PDF"


def test_mission_marks_days(employee, manager):
    r = client_for(employee).post("/api/v1/requests/", {
        "request_type": "MISSION", "start_date": "2026-10-06", "end_date": "2026-10-07", "destination": "Alexandria",
    }, format="json")
    client_for(manager).post(f"/api/v1/requests/{r.data['id']}/approve/")
    AttendanceService().mark_absent_employees(date(2026, 10, 6))
    assert AttendanceRecord.objects.get(employee=employee, date=date(2026, 10, 6)).status == "ON_MISSION"


def test_approvals_inbox(employee, manager, annual):
    apply_leave(client_for(employee), annual, "2026-10-12", "2026-10-12")
    r = client_for(manager).get("/api/v1/me/approvals/")
    assert r.data["data"]["counts"]["leaves"] == 1
    r = client_for(manager).get("/api/v1/leaves/requests/?awaiting_my_approval=true")
    assert r.data["count"] == 1


def test_audit_log_records_actor(hr, employee):
    from rest_framework.test import APIClient

    from .conftest import PASSWORD

    token = APIClient().post("/api/v1/auth/login/", {"email": "hr@x.com", "password": PASSWORD}, format="json").data["access"]
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    assert c.patch(f"/api/v1/employees/{employee.id}/", {"phone_number": "0123"}, format="json").status_code == 200
    log = AuditLog.objects.filter(model="employees.Employee", action="UPDATE").latest("timestamp")
    assert log.actor == hr.user
    assert log.changes["phone_number"] == ["", "0123"]
    assert client_for(hr).get("/api/v1/audit/").status_code == 200
    assert client_for(employee).get("/api/v1/audit/").status_code == 403


def test_leave_balance_rows_unique_per_type(employee, annual):
    client_for(employee).get("/api/v1/me/leave-balances/")
    client_for(employee).get("/api/v1/me/leave-balances/")
    assert LeaveBalance.objects.filter(employee=employee).count() == 1
    assert LeaveRequest.objects.count() == 0


def test_gender_specific_leave_type(employee):
    from apps.leaves.models import LeaveType

    maternity = LeaveType.objects.create(name="Maternity", code="MAT", max_days_per_year=90, applicable_gender="FEMALE")
    employee.gender = "MALE"
    employee.save()
    c = client_for(employee)
    assert str(maternity.id) not in [t["id"] for t in c.get("/api/v1/leaves/types/").data["results"]]
    assert all(b["leave_type_code"] != "MAT" for b in c.get("/api/v1/me/leave-balances/").data["data"])
    r = apply_leave(c, maternity, "2026-10-12", "2026-10-12")
    assert r.status_code == 400


def test_overlapping_permission_rejected(employee):
    c = client_for(employee)
    body = {"request_type": "PERMISSION", "permission_kind": "LATE_ARRIVAL", "start_date": "2026-10-05",
            "from_time": "09:00", "to_time": "10:00"}
    assert c.post("/api/v1/requests/", body, format="json").status_code == 201
    r = c.post("/api/v1/requests/", {**body, "from_time": "09:30", "to_time": "10:30"}, format="json")
    assert r.status_code == 400 and "overlapping" in r.data["detail"]
    assert c.post("/api/v1/requests/", {**body, "from_time": "16:00", "to_time": "17:00"}, format="json").status_code == 201
