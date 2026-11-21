"""Printable forms (leave / request, filled and blank) and report exports (PDF / Excel)."""

from io import BytesIO

import pytest
from openpyxl import load_workbook

from apps.accounts.models import AccessRole
from apps.core.documents import Labels
from apps.hr_requests import documents as req_docs
from apps.hr_requests.models import EmployeeRequest
from apps.payroll.services import PayrollService

from .conftest import client_for, make_employee

pytestmark = pytest.mark.django_db
LEAVES = "/api/v1/leaves/requests/"
REQUESTS = "/api/v1/requests/"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@pytest.fixture(autouse=True)
def _today(freezer):
    freezer.move_to("2026-10-20 10:00:00+03:00")


def _is_pdf(r):
    return r.status_code == 200 and r["Content-Type"] == "application/pdf" and r.content.startswith(b"%PDF")


def _sheet(r, index=0):
    assert r.status_code == 200 and r["Content-Type"] == XLSX
    return load_workbook(BytesIO(r.content)).worksheets[index]


@pytest.fixture
def leave(employee, annual):
    r = client_for(employee).post(LEAVES, {
        "leave_type": str(annual.id), "start_date": "2026-10-25", "end_date": "2026-10-26", "reason": "سفر عائلي",
    }, format="json")
    assert r.status_code == 201, r.data
    return r.data


def test_leave_form_pdf_scoped(leave, employee, outsider, hr):
    url = f"{LEAVES}{leave['id']}/pdf/"
    r = client_for(employee).get(url)
    assert _is_pdf(r) and "attachment" in r["Content-Disposition"]
    assert _is_pdf(client_for(hr).get(url + "?lang=en"))
    assert client_for(outsider).get(url).status_code == 404  # not their request


def test_blank_forms(employee):
    c = client_for(employee)
    assert _is_pdf(c.get(f"{LEAVES}blank-form/"))
    for rtype in EmployeeRequest.RequestType.values:
        assert _is_pdf(c.get(f"{REQUESTS}blank-form/?request_type={rtype}&lang=ar")), rtype
    assert c.get(f"{REQUESTS}blank-form/?request_type=NOPE").status_code == 400


def test_request_forms_every_type(hr, employee):
    c = client_for(hr)
    payloads = [
        {"request_type": "PERMISSION", "permission_kind": "LATE_ARRIVAL", "start_date": "2026-10-19",
         "from_time": "09:00", "to_time": "10:00"},
        {"request_type": "MISSION", "start_date": "2026-10-21", "destination": "الإسكندرية"},
        {"request_type": "SALARY_ADVANCE", "amount": "3000", "installments": 3, "reason": "ظروف"},
        {"request_type": "SALARY_INCREASE", "amount": "1000", "start_date": "2026-11-01", "reason": "تقييم سنوي"},
        {"request_type": "SALARY_CERTIFICATE", "addressed_to": "البنك الأهلي"},
    ]
    for payload in payloads:
        r = c.post(REQUESTS, {**payload, "employee": str(employee.id)}, format="json")
        assert r.status_code == 201, r.data
        assert _is_pdf(c.get(f"{REQUESTS}{r.data['id']}/pdf/")), payload["request_type"]


def test_salary_figures_hidden_on_form_without_access(employee):
    req = client_for(employee).post(REQUESTS, {
        "request_type": "SALARY_INCREASE", "amount": "1000", "start_date": "2026-11-01", "reason": "x",
    }, format="json").data
    obj = EmployeeRequest.objects.get(pk=req["id"])
    t = Labels("en")
    shown = dict(req_docs.details(t, obj.request_type, obj, show_salary=True))
    assert shown[t("current_salary")] == 9000 and shown[t("new_salary")] == 10000
    hidden = dict(req_docs.details(t, obj.request_type, obj, show_salary=False))
    assert set(hidden) == {t("effective_from")}


def test_leaves_report_excel_and_pdf(leave, hr, employee, annual):
    c = client_for(hr)
    ws = _sheet(c.get(f"{LEAVES}export/?output=xlsx&from_date=2026-10-01&to_date=2026-10-31"))
    assert ws.sheet_view.rightToLeft
    values = [[cell.value for cell in row] for row in ws.iter_rows()]
    assert any(row[0] == employee.code and row[6] == 2 for row in values)  # days stay numeric
    # filters apply: nothing in November
    ws = _sheet(c.get(f"{LEAVES}export/?output=xlsx&from_date=2026-11-01"))
    assert not any(row[0] == employee.code for row in ws.iter_rows(values_only=True))
    assert _is_pdf(c.get(f"{LEAVES}export/?output=pdf&lang=en"))
    assert c.get(f"{LEAVES}export/?output=doc").status_code == 400
    # plain employees can't export
    assert client_for(employee).get(f"{LEAVES}export/?output=xlsx").status_code == 403


def test_requests_report_masks_salary(hr, employee, dept, designation, shift):
    client_for(employee).post(REQUESTS, {
        "request_type": "SALARY_INCREASE", "amount": "1000", "start_date": "2026-11-01", "reason": "x",
    }, format="json")
    ws = _sheet(client_for(hr).get(f"{REQUESTS}export/?output=xlsx&lang=en"))
    rows = list(ws.iter_rows(values_only=True))
    header = rows[2]
    amount_col = header.index("Amount")
    assert any(r[0] == employee.code and r[amount_col] == 1000 for r in rows[3:])

    role = AccessRole.objects.create(name="Desk", base_role="HR_MANAGER", permissions=["requests.all.view"])
    desk = make_employee("desk@x.com", "HR_MANAGER", dept, designation, shift, code="DSK")
    desk.user.access_role = role
    desk.user.save()
    rows = list(_sheet(client_for(desk).get(f"{REQUESTS}export/?output=xlsx&lang=en")).iter_rows(values_only=True))
    assert all(r[amount_col] in (None, "") for r in rows[3:] if r[0] == employee.code)
    assert _is_pdf(client_for(hr).get(f"{REQUESTS}export/?output=pdf"))


def test_payroll_report(hr, employee, freezer):
    freezer.move_to("2026-10-28 10:00:00+00:00")
    run = PayrollService().generate_monthly_payroll(2026, 9)
    c = client_for(hr)
    base = f"/api/v1/payroll/runs/{run.id}/export/"
    assert c.get(base)["Content-Type"].startswith("text/csv")  # bank CSV unchanged
    r = c.get(base + "?output=xlsx")
    wb = load_workbook(BytesIO(r.content))
    assert len(wb.worksheets) == 2  # report + bank sheet
    codes = [row[0] for row in wb.worksheets[0].iter_rows(values_only=True)]
    assert employee.code in codes
    assert _is_pdf(c.get(base + "?output=pdf"))
    assert client_for(employee).get(base + "?output=xlsx").status_code in (403, 404)


def test_monthly_attendance_report_formats(hr, employee):
    c = client_for(hr)
    base = "/api/v1/reports/attendance/monthly/?year=2026&month=10"
    assert c.get(base + "&export=csv")["Content-Type"].startswith("text/csv")
    ws = _sheet(c.get(base + "&export=xlsx"))
    assert employee.code in [row[0] for row in ws.iter_rows(values_only=True)]
    assert _is_pdf(c.get(base + "&export=pdf&lang=en"))
    assert c.get(base)["Content-Type"].startswith("application/json")


def test_attendance_report_any_period(hr, employee):
    c = client_for(hr)
    base = "/api/v1/reports/attendance/monthly/"
    r = c.get(base + "?from_date=2026-10-05&to_date=2026-10-15")
    row = next(x for x in r.data["data"] if x["employee_code"] == employee.code)
    assert row["working_days"] == 9  # Sun-Thu working week, 5..15 Oct
    r = c.get(base + "?from_date=2026-10-05&to_date=2026-10-15&export=xlsx")
    assert r["Content-Disposition"].endswith('attendance_2026-10-05_2026-10-15.xlsx"')
    assert _is_pdf(c.get(base + "?from_date=2026-09-01&to_date=2026-10-15&export=pdf"))
    assert c.get(base + "?from_date=2026-10-15&to_date=2026-10-01").status_code == 400
    assert c.get(base + "?from_date=2025-01-01&to_date=2026-10-01").status_code == 400  # > 1 year
    assert c.get(base).status_code == 400


def test_payroll_period_report(hr, employee, freezer):
    freezer.move_to("2026-11-03 10:00:00+00:00")
    PayrollService().generate_monthly_payroll(2026, 9)
    PayrollService().generate_monthly_payroll(2026, 10)
    c = client_for(hr)
    r = c.get("/api/v1/reports/payroll/?from_month=2026-09&to_month=2026-10&output=xlsx")
    by_emp, by_month = load_workbook(BytesIO(r.content)).worksheets
    row = next(x for x in by_emp.iter_rows(values_only=True) if x[0] == employee.code)
    assert row[3] == 2  # two payslips summed
    assert [x[0] for x in by_month.iter_rows(min_row=4, values_only=True)][:2] == ["09/2026", "10/2026"]
    assert _is_pdf(c.get("/api/v1/reports/payroll/?from_month=2026-09&to_month=2026-10&output=pdf"))
    assert c.get("/api/v1/reports/payroll/?from_month=2026-10&to_month=2026-09").status_code == 400
    assert client_for(employee).get("/api/v1/reports/payroll/?from_month=2026-09&to_month=2026-10").status_code == 403
