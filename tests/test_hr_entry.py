"""HR entering and editing leaves / requests for employees, and salary increase requests."""

from datetime import date
from decimal import Decimal

import pytest

from apps.accounts.models import AccessRole
from apps.attendance.models import AttendanceRecord
from apps.hr_requests.models import EmployeeRequest
from apps.leaves.models import LeaveBalance, LeaveRequest
from apps.payroll.models import EmployeeSalary, SalaryStructure
from apps.payroll.services import PayrollService

from .conftest import client_for, make_employee

pytestmark = pytest.mark.django_db
LEAVES = "/api/v1/leaves/requests/"
REQUESTS = "/api/v1/requests/"


@pytest.fixture(autouse=True)
def _today(freezer):
    freezer.move_to("2026-10-20 10:00:00+03:00")  # Tuesday


def _balance(employee, leave_type):
    return LeaveBalance.objects.get(employee=employee, leave_type=leave_type, year=2026)


def test_hr_files_and_approves_leave_for_employee(hr, employee, annual):
    c = client_for(hr)
    r = c.post(LEAVES, {
        "employee": str(employee.id), "leave_type": str(annual.id), "approve_now": True,
        "start_date": "2026-10-11", "end_date": "2026-10-13", "reason": "Called in sick leave by phone",
    }, format="json")
    assert r.status_code == 201, r.data
    assert r.data["status"] == "APPROVED" and r.data["entered_by_hr"] is True
    assert r.data["created_by_name"] == hr.user.get_full_name()
    assert _balance(employee, annual).total_used == Decimal("3")
    # the employee sees it as theirs
    mine = client_for(employee).get(f"{LEAVES}?employee={employee.id}").data["results"]
    assert mine[0]["id"] == r.data["id"] and mine[0]["can_edit"] is False


def test_hr_without_approval_files_pending(hr, employee, annual):
    role = AccessRole.objects.create(name="Leave clerk", base_role="HR_MANAGER",
                                     permissions=["leaves.requests.view", "leaves.requests.create"])
    hr.user.access_role = role
    hr.user.save()
    c = client_for(hr)
    payload = {"employee": str(employee.id), "leave_type": str(annual.id), "start_date": "2026-10-25",
               "end_date": "2026-10-25", "reason": "x"}
    assert c.post(LEAVES, {**payload, "approve_now": True}, format="json").status_code == 400
    r = c.post(LEAVES, payload, format="json")
    assert r.status_code == 201 and r.data["status"] == "PENDING"


def test_edit_pending_leave_recomputes_days(hr, employee, annual):
    leave = client_for(employee).post(LEAVES, {
        "leave_type": str(annual.id), "start_date": "2026-10-25", "end_date": "2026-10-25", "reason": "x",
    }, format="json").data
    c = client_for(hr)
    r = c.patch(f"{LEAVES}{leave['id']}/", {"end_date": "2026-10-27"}, format="json")
    assert r.status_code == 200, r.data
    assert Decimal(r.data["total_days"]) == 3 and r.data["status"] == "PENDING"
    # the employee themselves can't edit
    assert client_for(employee).patch(f"{LEAVES}{leave['id']}/", {"reason": "y"}, format="json").status_code == 403


def test_edit_approved_leave_moves_balance_and_attendance(hr, employee, annual):
    c = client_for(hr)
    leave = c.post(LEAVES, {
        "employee": str(employee.id), "leave_type": str(annual.id), "approve_now": True,
        "start_date": "2026-10-18", "end_date": "2026-10-20", "reason": "x",
    }, format="json").data
    assert _balance(employee, annual).total_used == 3
    # past days marked on leave by the approval
    AttendanceRecord.objects.create(employee=employee, date=date(2026, 10, 19), status="ON_LEAVE")
    # came back a day early: shorten to the 18th only
    r = c.patch(f"{LEAVES}{leave['id']}/", {"end_date": "2026-10-18"}, format="json")
    assert r.status_code == 200, r.data
    assert Decimal(r.data["total_days"]) == 1 and r.data["status"] == "APPROVED"
    assert _balance(employee, annual).total_used == 1
    assert AttendanceRecord.objects.get(employee=employee, date=date(2026, 10, 19)).status == "ABSENT"
    # can't grow past the balance
    r = c.patch(f"{LEAVES}{leave['id']}/", {"end_date": "2026-12-31"}, format="json")
    assert r.status_code in (400, 422)
    assert _balance(employee, annual).total_used == 1


def test_cancelled_leave_not_editable(hr, employee, annual):
    leave = client_for(employee).post(LEAVES, {
        "leave_type": str(annual.id), "start_date": "2026-10-25", "end_date": "2026-10-25", "reason": "x",
    }, format="json").data
    client_for(employee).post(f"{LEAVES}{leave['id']}/cancel/")
    r = client_for(hr).patch(f"{LEAVES}{leave['id']}/", {"reason": "y"}, format="json")
    assert r.status_code in (400, 409)
    assert LeaveRequest.objects.get(pk=leave["id"]).reason == "x"


def test_hr_records_and_edits_requests(hr, employee):
    c = client_for(hr)
    r = c.post(REQUESTS, {
        "employee": str(employee.id), "request_type": "MISSION", "start_date": "2026-10-21",
        "destination": "Client site", "reason": "x",
    }, format="json")
    assert r.status_code == 201 and r.data["status"] == "PENDING" and r.data["can_edit"]
    r = c.patch(f"{REQUESTS}{r.data['id']}/", {"end_date": "2026-10-22", "destination": "Alexandria"}, format="json")
    assert r.status_code == 200, r.data
    assert r.data["destination"] == "Alexandria" and r.data["end_date"] == "2026-10-22"
    assert r.data["request_type"] == "MISSION"

    # permission entered and approved in one step; it can't be edited afterwards
    r = c.post(REQUESTS, {
        "employee": str(employee.id), "request_type": "PERMISSION", "permission_kind": "LATE_ARRIVAL",
        "start_date": "2026-10-19", "from_time": "09:00", "to_time": "10:00", "approve_now": True,
    }, format="json")
    assert r.status_code == 201, r.data
    assert r.data["status"] == "APPROVED" and not r.data["can_edit"]
    assert c.patch(f"{REQUESTS}{r.data['id']}/", {"to_time": "11:00"}, format="json").status_code in (400, 409)
    # employees can't edit
    assert client_for(employee).patch(f"{REQUESTS}{r.data['id']}/", {"reason": "z"}, format="json").status_code == 403


def test_salary_increase_flow_and_payroll(hr, manager, employee):
    structure = SalaryStructure.objects.create(name="Std", base_salary=9000)
    EmployeeSalary.objects.create(employee=employee, salary_structure=structure, base_salary=9000,
                                  effective_from=date(2025, 1, 1), is_current=True)
    r = client_for(employee).post(REQUESTS, {
        "request_type": "SALARY_INCREASE", "amount": "1000", "start_date": "2026-11-01", "reason": "Annual review",
    }, format="json")
    assert r.status_code == 201, r.data
    assert r.data["current_salary"] == "9000.00"
    req_id = r.data["id"]
    # a second one while pending is refused
    assert client_for(employee).post(REQUESTS, {
        "request_type": "SALARY_INCREASE", "amount": "500", "start_date": "2026-11-01", "reason": "x",
    }, format="json").status_code == 400

    # manager recommends, HR adjusts the amount, then approves
    assert client_for(manager).post(f"{REQUESTS}{req_id}/approve/").data["data"]["status"] == "MANAGER_APPROVED"
    c = client_for(hr)
    assert c.patch(f"{REQUESTS}{req_id}/", {"amount": "1500"}, format="json").status_code == 200
    r = c.post(f"{REQUESTS}{req_id}/approve/")
    assert r.data["data"]["status"] == "APPROVED"
    assert "9000.00 → 10500.00" in r.data["data"]["review_remarks"]

    employee.refresh_from_db()
    assert employee.base_salary == Decimal("10500")
    old, new = EmployeeSalary.objects.filter(employee=employee).order_by("effective_from")
    assert (old.is_current, old.effective_to, old.base_salary) == (False, date(2026, 11, 1), Decimal("9000"))
    assert (new.is_current, new.base_salary) == (True, Decimal("10500"))
    # October payroll still on the old salary, November on the new one
    oct_slip = PayrollService().generate_monthly_payroll(2026, 10).payslips.get(employee=employee)
    assert oct_slip.base_salary == Decimal("9000.00")


def test_salary_increase_needs_payroll_permission_and_hides_amounts(hr, employee, dept, designation, shift):
    role = AccessRole.objects.create(name="Requests desk", base_role="HR_MANAGER",
                                     permissions=["requests.all.view", "requests.all.approve"])
    desk = make_employee("desk@x.com", "HR_MANAGER", dept, designation, shift, code="DSK")
    desk.user.access_role = role
    desk.user.save()
    req = client_for(employee).post(REQUESTS, {
        "request_type": "SALARY_INCREASE", "amount": "1000", "start_date": "2026-11-01", "reason": "x",
    }, format="json").data
    c = client_for(desk)
    seen = c.get(f"{REQUESTS}{req['id']}/").data
    assert seen["amount"] is None and seen["current_salary"] is None
    assert c.post(f"{REQUESTS}{req['id']}/approve/").status_code in (400, 409)
    assert EmployeeRequest.objects.get(pk=req["id"]).status == "PENDING"
    # HR with payroll permission sees it
    assert client_for(hr).get(f"{REQUESTS}{req['id']}/").data["amount"] == "1000.00"
