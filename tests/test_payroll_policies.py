"""Payroll policies: several rule sets, each applied to a group of employees."""

from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from apps.attendance.services import AttendanceService
from apps.payroll.models import PayrollPolicy, Payslip, SalaryComponent, SalaryStructure, StructureComponent
from apps.payroll.services import PayrollService

from .conftest import client_for
from .test_payroll import work_full_month

pytestmark = pytest.mark.django_db
CAIRO = ZoneInfo("Africa/Cairo")


@pytest.fixture(autouse=True)
def _after_month(freezer):
    freezer.move_to("2026-10-28 10:00:00+00:00")


@pytest.fixture
def strict(db):
    return PayrollPolicy.objects.create(
        name="Strict", absence_penalty_days=2, late_penalty_mode="TIERED", late_forgiven_times=1,
        late_tiers=[{"from_minutes": 15, "days": 0.25}, {"from_minutes": 60, "days": 1}],
    )


def slip_for(employee, month=9):
    run = PayrollService().generate_monthly_payroll(2026, month, regenerate=True)
    return Payslip.objects.get(payroll_run=run, employee=employee)


def test_employee_without_policy_uses_default(employee):
    work_full_month(employee, 2026, 9)
    slip = slip_for(employee)
    assert slip.policy == PayrollPolicy.default() and slip.policy_name


def test_absence_penalty_days_per_policy(employee, strict):
    employee.payroll_policy = strict
    employee.save()
    work_full_month(employee, 2026, 9, skip={date(2026, 9, 7)})
    slip = slip_for(employee)
    assert slip.absent_days == 1 and slip.unpaid_days == Decimal("2")
    assert slip.absence_deduction == Decimal("600.00")  # 9000 / 30 × 1 day × 2
    assert slip.policy_name == "Strict"


def test_tiered_late_penalty_with_forgiveness(employee, strict):
    employee.payroll_policy = strict
    employee.save()
    s = AttendanceService()
    work_full_month(employee, 2026, 9, skip={date(2026, 9, 1), date(2026, 9, 2), date(2026, 9, 3)})
    for day, minute in ((1, 20), (2, 30), (3, 90)):  # late 20, 30, 90 min (grace 15)
        s.check_in(employee, datetime(2026, 9, day, 9 + minute // 60, minute % 60, tzinfo=CAIRO))
        s.check_out(employee, datetime(2026, 9, day, 17, 0, tzinfo=CAIRO))
    slip = slip_for(employee)
    # first late day forgiven; 30 min → 0.25 day; 90 min → 1 day
    assert slip.late_deduction == Decimal("375.00")  # 300 × 1.25
    assert any("1.25 days" in li.component_name for li in slip.line_items.all())


def test_rest_day_overtime_paid_at_rest_rate(employee):
    policy = PayrollPolicy.default()
    policy.overtime_multiplier = Decimal("1.35")
    policy.rest_day_multiplier = Decimal("2")
    policy.save()
    work_full_month(employee, 2026, 9)
    s = AttendanceService()
    s.check_in(employee, datetime(2026, 9, 4, 9, 0, tzinfo=CAIRO))  # Friday = weekly rest
    s.check_out(employee, datetime(2026, 9, 4, 13, 0, tzinfo=CAIRO))
    slip = slip_for(employee)
    assert slip.rest_day_overtime_hours == Decimal("4.00")
    assert slip.overtime_pay == Decimal("300.00")  # 4 h × 9000/240 × 2


def test_total_wage_rate_base(employee):
    allowance = SalaryComponent.objects.create(name="Transport", code="TR", component_type="EARNING", default_amount=3000)
    structure = SalaryStructure.objects.create(name="S", base_salary=9000)
    StructureComponent.objects.create(structure=structure, component=allowance)
    from apps.payroll.models import EmployeeSalary

    EmployeeSalary.objects.create(employee=employee, salary_structure=structure, base_salary=9000,
                                  effective_from=date(2026, 1, 1))
    total = PayrollPolicy.objects.create(name="Total", rate_base="TOTAL")
    employee.payroll_policy = total
    employee.save()
    work_full_month(employee, 2026, 9, skip={date(2026, 9, 7)})
    assert slip_for(employee).absence_deduction == Decimal("400.00")  # (9000 + 3000) / 30


def test_policy_api_assign_and_members(hr, employee, manager, dept, strict):
    c = client_for(hr)
    r = c.get("/api/v1/payroll/policies/")
    assert r.status_code == 200
    rows = {p["name"]: p for p in r.data["results"]}
    default_name = PayrollPolicy.default().name
    assert rows[default_name]["employee_count"] >= 3 and rows["Strict"]["employee_count"] == 0

    r = c.post(f"/api/v1/payroll/policies/{strict.id}/assign/", {"departments": [str(dept.id)]}, format="json")
    assert r.status_code == 200 and r.data["count"] >= 2
    employee.refresh_from_db()
    assert employee.payroll_policy == strict
    members = c.get(f"/api/v1/payroll/policies/{strict.id}/members/").data
    assert employee.employee_id in [m["employee_id"] for m in members["data"]]

    # deleting a policy moves its employees back to the default
    assert c.delete(f"/api/v1/payroll/policies/{strict.id}/").status_code == 204
    employee.refresh_from_db()
    assert employee.payroll_policy is None
    default = PayrollPolicy.default()
    assert c.delete(f"/api/v1/payroll/policies/{default.id}/").status_code == 400
    assert client_for(manager).get("/api/v1/payroll/policies/").status_code == 403


def test_policy_validation_and_single_default(hr):
    c = client_for(hr)
    r = c.post("/api/v1/payroll/policies/", {"name": "Bad", "late_tiers": [{"from_minutes": 0, "days": 1}]}, format="json")
    assert r.status_code == 400
    r = c.post("/api/v1/payroll/policies/", {
        "name": "New default", "is_default": True,
        "late_tiers": [{"from_minutes": 60, "days": 1}, {"from_minutes": 15, "days": 0.25}],
    }, format="json")
    assert r.status_code == 201, r.data
    assert r.data["late_tiers"][0]["from_minutes"] == 15  # sorted
    assert PayrollPolicy.objects.filter(is_default=True).count() == 1
    assert PayrollPolicy.default().name == "New default"


def test_structure_assign_and_base_sync(hr, employee, dept):
    from apps.payroll.models import EmployeeSalary

    allowance = SalaryComponent.objects.create(name="Housing", code="HS", component_type="EARNING", default_amount=1000)
    structure = SalaryStructure.objects.create(name="Grade A", base_salary=5000)
    StructureComponent.objects.create(structure=structure, component=allowance)
    c = client_for(hr)
    r = c.post(f"/api/v1/payroll/structures/{structure.id}/assign/",
               {"employees": [str(employee.id)], "effective_from": "2026-09-01"}, format="json")
    assert r.status_code == 200 and r.data["count"] == 1
    current = EmployeeSalary.objects.get(employee=employee, is_current=True)
    assert current.salary_structure == structure and current.base_salary == employee.base_salary
    rows = {s["name"]: s for s in c.get("/api/v1/payroll/structures/").data["results"]}
    assert rows["Grade A"]["employee_count"] == 1

    employee.base_salary = Decimal("12000")
    employee.save()
    current.refresh_from_db()
    assert current.base_salary == Decimal("12000")

    work_full_month(employee, 2026, 9)
    slip = slip_for(employee)
    assert slip.gross_salary == Decimal("13000.00")
