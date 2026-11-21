"""Regression tests for the access-control holes found in the original code."""

from datetime import date

import pytest

from apps.leaves.models import LeaveRequest
from apps.payroll.models import PayrollRun, Payslip

from .conftest import client_for

pytestmark = pytest.mark.django_db


def test_employee_cannot_escalate_own_role(employee):
    c = client_for(employee)
    r = c.patch("/api/v1/auth/profile/", {"role": "SUPER_ADMIN", "first_name": "New"}, format="json")
    assert r.status_code == 200
    employee.user.refresh_from_db()
    assert employee.user.role == "EMPLOYEE"
    assert employee.user.first_name == "New"


def test_hr_cannot_create_super_admin(hr):
    r = client_for(hr).post("/api/v1/auth/register/", {
        "email": "x@x.com", "first_name": "a", "last_name": "b", "role": "SUPER_ADMIN",
        "password": "Very-Strong-123", "password_confirm": "Very-Strong-123",
    }, format="json")
    assert r.status_code == 400
    assert r.data["success"] is False
    assert "role" in r.data["error"]["details"]


def test_employee_files_leave_only_for_self(employee, outsider, annual):
    r = client_for(employee).post("/api/v1/leaves/requests/", {
        "employee": str(outsider.id), "leave_type": str(annual.id),
        "start_date": "2026-11-02", "end_date": "2026-11-03", "reason": "Family trip",
    }, format="json")
    assert r.status_code == 201, r.data
    leave = LeaveRequest.objects.get(pk=r.data["id"])
    assert leave.employee == employee


def test_manager_cannot_approve_own_leave(manager, annual, hr):
    leave = LeaveRequest.objects.create(employee=manager, leave_type=annual, start_date=date(2026, 11, 2),
                                        end_date=date(2026, 11, 2), total_days=1, reason="x")
    r = client_for(manager).post(f"/api/v1/leaves/requests/{leave.id}/approve/")
    assert r.status_code == 400
    assert r.data["error"]["code"] == "WORKFLOW_ERROR"


def test_manager_cannot_approve_other_department(manager, outsider, annual):
    leave = LeaveRequest.objects.create(employee=outsider, leave_type=annual, start_date=date(2026, 11, 2),
                                        end_date=date(2026, 11, 2), total_days=1, reason="x")
    r = client_for(manager).post(f"/api/v1/leaves/requests/{leave.id}/approve/")
    assert r.status_code == 404  # not even visible


def test_manager_sees_only_own_payslips(manager, employee):
    run = PayrollRun.objects.create(title="t", year=2026, month=1, status="APPROVED")
    Payslip.objects.create(payroll_run=run, employee=employee, base_salary=1000)
    r = client_for(manager).get("/api/v1/payroll/payslips/")
    assert r.status_code == 200
    assert r.data["count"] == 0


def test_employee_cannot_see_unapproved_payslip(employee):
    run = PayrollRun.objects.create(title="t", year=2026, month=1, status="COMPLETED")
    Payslip.objects.create(payroll_run=run, employee=employee, base_salary=1000)
    c = client_for(employee)
    assert c.get("/api/v1/payroll/payslips/").data["count"] == 0
    run.status = "APPROVED"
    run.save()
    assert c.get("/api/v1/payroll/payslips/").data["count"] == 1


def test_employee_reads_own_attendance_but_cannot_write(employee):
    c = client_for(employee)
    assert c.get("/api/v1/attendance/").status_code == 200
    r = c.post("/api/v1/attendance/", {"employee": str(employee.id), "date": "2026-10-05"}, format="json")
    assert r.status_code == 403


def test_manager_does_not_see_sensitive_fields(manager, employee, hr):
    r = client_for(manager).get(f"/api/v1/employees/{employee.id}/")
    assert r.status_code == 200
    assert "bank_account_number" not in r.data and "base_salary" not in r.data
    r = client_for(hr).get(f"/api/v1/employees/{employee.id}/")
    assert "bank_account_number" in r.data


def test_monthly_summary_scoped(employee, outsider):
    c = client_for(employee)
    assert c.get(f"/api/v1/attendance/monthly-summary/{employee.employee_id}/2026/10/").status_code == 200
    assert c.get(f"/api/v1/attendance/monthly-summary/{outsider.employee_id}/2026/10/").status_code == 403


def test_error_envelope_shape(employee):
    r = client_for(employee).get("/api/v1/payroll/runs/")
    assert r.status_code == 403
    assert r.data["success"] is False
    assert r.data["error"]["code"] == "PERMISSION_DENIED"
    assert r.data["detail"]


def test_schema_is_generated(db):
    from rest_framework.test import APIClient

    assert APIClient().get("/api/schema/").status_code == 200
