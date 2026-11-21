"""Payroll engine: absences, insurance, tax, loans, run lifecycle, PDFs."""

from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from apps.attendance.services import AttendanceService
from apps.core.utils import daterange
from apps.payroll.models import PayrollPolicy, PayrollRun, PayrollSettings, Payslip
from apps.payroll.services import PayrollService, annual_tax, create_loan

from .conftest import client_for

pytestmark = pytest.mark.django_db
CAIRO = ZoneInfo("Africa/Cairo")


def work_full_month(employee, year, month, skip=()):
    s = AttendanceService()
    from apps.attendance.calendar import WorkCalendar
    from apps.core.utils import month_bounds

    first, last = month_bounds(year, month)
    cal = WorkCalendar(first, last)
    for d in daterange(first, last):
        if cal.is_working_day(employee, d) and d not in skip:
            s.check_in(employee, datetime(d.year, d.month, d.day, 9, 0, tzinfo=CAIRO))
            s.check_out(employee, datetime(d.year, d.month, d.day, 17, 0, tzinfo=CAIRO))


@pytest.fixture(autouse=True)
def _after_month(freezer):
    freezer.move_to("2026-10-28 10:00:00+00:00")


def test_full_attendance_full_salary(employee):
    work_full_month(employee, 2026, 9)
    run = PayrollService().generate_monthly_payroll(2026, 9)
    slip = Payslip.objects.get(payroll_run=run, employee=employee)
    assert slip.absence_deduction == 0
    assert slip.net_salary == Decimal("9000.00")


def test_absence_deducted_at_daily_rate(employee):
    work_full_month(employee, 2026, 9, skip={date(2026, 9, 7), date(2026, 9, 8)})
    run = PayrollService().generate_monthly_payroll(2026, 9)
    slip = Payslip.objects.get(payroll_run=run, employee=employee)
    assert slip.absent_days == 2
    assert slip.absence_deduction == Decimal("600.00")  # 9000 / 30 × 2
    assert slip.net_salary == Decimal("8400.00")


def test_insurance_and_tax(employee):
    cfg = PayrollSettings.load()
    policy = PayrollPolicy.default()
    policy.apply_income_tax = True
    policy.save()
    employee.is_insured = True
    employee.save()
    work_full_month(employee, 2026, 9)
    run = PayrollService().generate_monthly_payroll(2026, 9)
    slip = Payslip.objects.get(payroll_run=run, employee=employee)
    assert slip.insurance_employee == Decimal("990.00")    # 9000 × 11 %
    assert slip.insurance_employer == Decimal("1687.50")   # 9000 × 18.75 %
    taxable_annual = (Decimal("9000") - Decimal("990")) * 12 - 20000
    assert slip.total_tax == (annual_tax(taxable_annual, cfg.tax_brackets) / 12).quantize(Decimal("0.01"))
    assert slip.net_salary == Decimal("9000") - Decimal("990") - slip.total_tax


def test_annual_tax_brackets():
    assert annual_tax(Decimal("40000"), PayrollSettings.DEFAULT_BRACKETS) == 0
    assert annual_tax(Decimal("55000"), PayrollSettings.DEFAULT_BRACKETS) == Decimal("1500")
    assert annual_tax(Decimal("70000"), PayrollSettings.DEFAULT_BRACKETS) == Decimal("3750")


def test_loan_installment_deducted_and_paid(employee, admin, hr):
    work_full_month(employee, 2026, 9)
    loan = create_loan(employee, Decimal("2000"), 2, start=(2026, 9))
    run = PayrollService().generate_monthly_payroll(2026, 9)
    slip = Payslip.objects.get(payroll_run=run, employee=employee)
    assert slip.loan_deduction == Decimal("1000.00")

    # employee can't see it until approved
    assert client_for(employee).get("/api/v1/me/payslips/").data["count"] == 0
    r = client_for(admin).post(f"/api/v1/payroll/runs/{run.id}/approve/")
    assert r.status_code == 200
    assert employee.user.notifications.filter(category="PAYROLL").exists()
    mine = client_for(employee).get("/api/v1/me/payslips/")
    assert mine.data["count"] == 1
    pdf = client_for(employee).get(f"/api/v1/me/payslips/{slip.id}/download/")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"

    client_for(hr).post(f"/api/v1/payroll/runs/{run.id}/mark-paid/")
    assert loan.installment_set.filter(is_paid=True).count() == 1


def test_run_lifecycle_regenerate_and_cancel(employee, hr, admin):
    c = client_for(hr)
    r = c.post("/api/v1/payroll/runs/generate/", {"year": 2026, "month": 9}, format="json")
    assert r.status_code == 201, r.data
    run_id = r.data["data"]["id"]
    # duplicate refused, regenerate allowed
    assert c.post("/api/v1/payroll/runs/generate/", {"year": 2026, "month": 9}, format="json").status_code == 422
    assert c.post("/api/v1/payroll/runs/generate/", {"year": 2026, "month": 9, "regenerate": True}, format="json").status_code == 201
    # HR cannot approve (Super Admin only)
    assert c.post(f"/api/v1/payroll/runs/{run_id}/approve/").status_code == 403
    assert c.post(f"/api/v1/payroll/runs/{run_id}/cancel/").data["data"]["status"] == "CANCELLED"
    # a cancelled month can be generated again (was an IntegrityError before)
    assert c.post("/api/v1/payroll/runs/generate/", {"year": 2026, "month": 9}, format="json").status_code == 201
    assert PayrollRun.objects.filter(year=2026, month=9).count() == 1
    export = c.get(f"/api/v1/payroll/runs/{run_id}/export/")
    assert export.status_code == 200 and b"EMP" in export.content


def test_hr_payslip_pdf_download(employee, hr):
    work_full_month(employee, 2026, 9)
    run = PayrollService().generate_monthly_payroll(2026, 9)
    slip = Payslip.objects.get(payroll_run=run, employee=employee)
    r = client_for(hr).get(f"/api/v1/payroll/payslips/{slip.id}/download/")
    assert r.status_code == 200 and r.content[:4] == b"%PDF"


def test_payroll_settings_api(hr, employee):
    c = client_for(hr)
    data = c.get("/api/v1/payroll/settings/").data
    assert data["insurance_employee_rate"] == "11.00" and "daily_rate_divisor" not in data  # statutory only
    r = c.patch("/api/v1/payroll/settings/", {"tax_brackets": [{"up_to": 10, "rate": 0}, {"up_to": 5, "rate": 1}]}, format="json")
    assert r.status_code == 400
    assert client_for(employee).get("/api/v1/payroll/settings/").status_code == 403


def test_dashboard_and_reports(hr, manager, employee):
    for who in (hr, manager):
        r = client_for(who).get("/api/v1/reports/dashboard/")
        assert r.status_code == 200, r.data
    assert client_for(hr).get("/api/v1/reports/dashboard/").data["data"]["headcount"]["total"] == 3
    r = client_for(hr).get("/api/v1/reports/attendance/monthly/?year=2026&month=9&export=csv")
    assert r.status_code == 200 and b"employee_code" in r.content
    assert client_for(employee).get("/api/v1/reports/dashboard/").status_code == 403
