"""Administrative actions: investigation, suspension, penalties, rewards, end of service, archive."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from apps.employees.actions import suspension_on, sync_due
from apps.employees.models import Employee, EmployeeAction
from apps.notifications.models import Notification
from apps.payroll.models import PayrollRun, Payslip
from apps.payroll.services import PayrollService

from .conftest import client_for
from .test_payroll import work_full_month

pytestmark = pytest.mark.django_db
ACTIONS = "/api/v1/employees/actions/"
EMPLOYEES = "/api/v1/employees/"
TODAY = date(2026, 10, 20)


@pytest.fixture(autouse=True)
def _today(freezer):
    freezer.move_to("2026-10-20 10:00:00+03:00")  # Tuesday


def _post(c, employee, **data):
    return c.post(ACTIONS, {"employee": str(employee.id), "action_date": str(TODAY), "subject": "Late reports",
                            **data}, format="json")


def test_investigation_with_precautionary_suspension_then_penalty(hr, employee):
    c = client_for(hr)
    r = _post(c, employee, action_type="INVESTIGATION", investigation_at="2026-10-22T11:00:00+03:00",
              investigator="Legal dept.", suspend={"start_date": "2026-10-20", "end_date": "2026-10-29"})
    assert r.status_code == 201, r.data
    assert r.data["status"] == "OPEN" and r.data["reference"].startswith("ACT-2026-")
    assert len(r.data["children"]) == 1
    employee.refresh_from_db()
    assert employee.employment_status == "SUSPENDED"
    assert suspension_on(employee, TODAY).pay_percent == 100  # precautionary = full pay
    assert Notification.objects.filter(user=employee.user, title="Referred to investigation").exists()
    # the list flags the open investigation
    row = next(e for e in c.get(EMPLOYEES).data["results"] if e["id"] == str(employee.id))
    assert row["open_investigations"] == 1

    r = c.post(f"{ACTIONS}{r.data['id']}/close/", {
        "outcome": "PENALIZED", "outcome_notes": "Admitted",
        "penalty": {"action_type": "DEDUCTION", "days": "2"},
    }, format="json")
    assert r.status_code == 200, r.data
    assert r.data["data"]["status"] == "CLOSED" and r.data["data"]["outcome"] == "PENALIZED"
    suspension = EmployeeAction.objects.get(action_type="PRECAUTIONARY_SUSPENSION")
    assert suspension.status == "CLOSED" and suspension.end_date == TODAY  # never before its start
    penalty = EmployeeAction.objects.get(action_type="DEDUCTION")
    assert penalty.parent_id == suspension.parent_id and penalty.payroll_month == date(2026, 10, 1)
    assert penalty.subject == "Late reports"


def test_cleared_investigation_ends_suspension(hr, employee):
    c = client_for(hr)
    inv = _post(c, employee, action_type="INVESTIGATION",
                suspend={"start_date": "2026-10-15", "end_date": "2026-10-30"}).data
    r = c.post(f"{ACTIONS}{inv['id']}/close/", {"outcome": "CLEARED"}, format="json")
    assert r.status_code == 200, r.data
    employee.refresh_from_db()
    assert employee.employment_status == "ACTIVE"
    assert EmployeeAction.objects.get(action_type="PRECAUTIONARY_SUSPENSION").end_date == TODAY - timedelta(days=1)


def test_legal_limits(hr, employee):
    c = client_for(hr)
    assert _post(c, employee, action_type="DEDUCTION", days="3").status_code == 201
    r = _post(c, employee, action_type="DEDUCTION", days="3")
    assert r.status_code == 400 and "days" in r.data["error"]["details"]
    assert "(3 already" in r.data["error"]["details"]["days"][0]
    # another month is fine
    assert _post(c, employee, action_type="DEDUCTION", days="3", payroll_month="2026-11-01").status_code == 201
    r = _post(c, employee, action_type="PRECAUTIONARY_SUSPENSION", start_date="2026-10-20", end_date="2026-12-31")
    assert r.status_code == 400 and "end_date" in r.data["error"]["details"]
    # overlapping suspensions
    assert _post(c, employee, action_type="SUSPENSION", start_date="2026-10-25", end_date="2026-10-27",
                 pay_percent=0).status_code == 201
    assert _post(c, employee, action_type="SUSPENSION", start_date="2026-10-27", end_date="2026-10-28",
                 pay_percent=0).status_code == 400


def test_suspension_ends_by_itself(hr, employee):
    _post(client_for(hr), employee, action_type="SUSPENSION", start_date="2026-10-20", end_date="2026-10-21",
          pay_percent=50)
    employee.refresh_from_db()
    assert employee.employment_status == "SUSPENDED"


def test_suspension_status_restored_after_period(hr, employee, freezer):
    _post(client_for(hr), employee, action_type="SUSPENSION", start_date="2026-10-20", end_date="2026-10-21",
          pay_percent=0)
    freezer.move_to("2026-10-22 08:00:00+03:00")
    sync_due()
    employee.refresh_from_db()
    assert employee.employment_status == "ACTIVE"
    assert EmployeeAction.objects.get().status == "CLOSED"


def test_lift_suspension_early(hr, employee):
    c = client_for(hr)
    s = _post(c, employee, action_type="SUSPENSION", start_date="2026-10-18", end_date="2026-10-30", pay_percent=0).data
    r = c.post(f"{ACTIONS}{s['id']}/lift/", {"return_date": "2026-10-20"}, format="json")
    assert r.status_code == 200, r.data
    assert r.data["data"]["end_date"] == "2026-10-19" and r.data["data"]["status"] == "CLOSED"
    employee.refresh_from_db()
    assert employee.employment_status == "ACTIVE"


def test_payroll_applies_suspension_deduction_and_reward(hr, employee, freezer):
    freezer.move_to("2026-10-28 10:00:00+00:00")
    c = client_for(hr)
    for data in (
        {"action_type": "SUSPENSION", "start_date": "2026-09-07", "end_date": "2026-09-08", "pay_percent": 0},
        {"action_type": "DEDUCTION", "days": "1", "payroll_month": "2026-09-01"},
        {"action_type": "REWARD", "amount": "500", "payroll_month": "2026-09-01"},
    ):
        assert c.post(ACTIONS, {"employee": str(employee.id), "action_date": "2026-09-05", "subject": "x", **data},
                      format="json").status_code == 201
    work_full_month(employee, 2026, 9, skip={date(2026, 9, 7), date(2026, 9, 8)})
    run = PayrollService().generate_monthly_payroll(2026, 9)
    slip = Payslip.objects.get(payroll_run=run, employee=employee)
    assert slip.absent_days == 0  # suspension days are not absences
    # 9000 − 2 suspension days (600) − 1 penalty day (300) + 500 reward
    assert slip.net_salary == Decimal("8600.00")
    names = list(slip.line_items.values_list("component_name", flat=True))
    assert any(n.startswith("Suspension from work") for n in names)
    assert any(n.startswith("Penalty ACT-") for n in names) and any(n.startswith("Reward ACT-") for n in names)

    # once the payroll is approved, the deduction can't be cancelled any more
    run.status = PayrollRun.Status.APPROVED
    run.save()
    deduction = EmployeeAction.objects.get(action_type="DEDUCTION")
    assert c.post(f"{ACTIONS}{deduction.id}/cancel/", {}, format="json").status_code == 400


def test_termination_and_cancel(hr, employee):
    c = client_for(hr)
    r = _post(c, employee, action_type="TERMINATION", termination_reason="RESIGNATION", end_date="2026-10-20")
    assert r.status_code == 201, r.data
    employee.refresh_from_db()
    employee.user.refresh_from_db()
    assert employee.employment_status == "RESIGNED" and employee.date_of_leaving == TODAY
    assert employee.user.is_active is False
    # still listed (not archived), findable by status
    rows = c.get(f"{EMPLOYEES}?employment_status=RESIGNED").data["results"]
    assert [e["id"] for e in rows] == [str(employee.id)]

    assert c.post(f"{ACTIONS}{r.data['id']}/cancel/", {"reason": "Withdrawn"}, format="json").status_code == 200
    employee.refresh_from_db()
    employee.user.refresh_from_db()
    assert employee.employment_status == "ACTIVE" and employee.date_of_leaving is None
    assert employee.user.is_active is True


def test_scheduled_termination(hr, employee, freezer):
    r = _post(client_for(hr), employee, action_type="TERMINATION", termination_reason="END_OF_CONTRACT",
              end_date="2026-10-31")
    assert r.data["status"] == "OPEN"
    employee.refresh_from_db()
    assert employee.employment_status == "ACTIVE"
    freezer.move_to("2026-10-31 08:00:00+03:00")
    sync_due()
    employee.refresh_from_db()
    assert employee.employment_status == "TERMINATED" and employee.date_of_leaving == date(2026, 10, 31)


def test_archive_and_restore(hr, employee):
    c = client_for(hr)
    assert c.delete(f"{EMPLOYEES}{employee.id}/").status_code == 204
    ids = [e["id"] for e in c.get(EMPLOYEES).data["results"]]
    assert str(employee.id) not in ids
    archived = c.get(f"{EMPLOYEES}?archived=true").data["results"]
    assert [e["id"] for e in archived] == [str(employee.id)] and archived[0]["archived"] is True
    r = c.post(f"{EMPLOYEES}{employee.id}/restore/")
    assert r.status_code == 200, r.data
    employee.refresh_from_db()
    employee.user.refresh_from_db()
    assert employee.is_active and employee.user.is_active


def test_access(hr, manager, employee, outsider):
    c = client_for(hr)
    _post(c, employee, action_type="WARNING")
    _post(c, employee, action_type="NOTICE", visible_to_employee=False)
    _post(c, outsider, action_type="WARNING")
    # employees and managers can't record actions
    assert _post(client_for(employee), employee, action_type="WARNING").status_code == 403
    assert _post(client_for(manager), employee, action_type="WARNING").status_code == 403
    # the manager reads their team only
    rows = client_for(manager).get(ACTIONS).data["results"]
    assert {str(r["employee"]) for r in rows} == {str(employee.id)}
    # the employee sees their visible actions in the app
    mine = client_for(employee).get("/api/v1/me/actions/").data["data"]
    assert [a["action_type"] for a in mine] == ["WARNING"]
    assert client_for(employee).get(f"/api/v1/me/actions/{mine[0]['id']}/pdf/").status_code == 200
    assert client_for(employee).get(ACTIONS).status_code == 403


def test_reward_amount_hidden_without_sensitive(hr, manager, employee):
    _post(client_for(hr), employee, action_type="REWARD", amount="750")
    row = client_for(manager).get(ACTIONS).data["results"][0]
    assert row["amount"] is None
    assert Decimal(client_for(hr).get(ACTIONS).data["results"][0]["amount"]) == 750


def test_documents(hr, employee):
    c = client_for(hr)
    inv = _post(c, employee, action_type="INVESTIGATION", investigation_at="2026-10-22T11:00:00+03:00").data
    term = _post(c, employee, action_type="TERMINATION", termination_reason="MUTUAL", end_date="2026-11-30").data
    for url in (f"{ACTIONS}{inv['id']}/pdf/", f"{ACTIONS}{inv['id']}/minutes/", f"{ACTIONS}{term['id']}/pdf/?lang=en",
                f"{ACTIONS}export/?output=pdf", f"{ACTIONS}export/?output=xlsx&from_date=2026-10-01"):
        r = c.get(url)
        assert r.status_code == 200, (url, r.content[:200])
        assert r["Content-Type"] in ("application/pdf",
                                     "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    assert c.get(f"{ACTIONS}{term['id']}/minutes/").status_code == 400


def test_suspended_employee_not_marked_absent(hr, employee):
    from apps.attendance.models import AttendanceRecord
    from apps.attendance.services import AttendanceService

    _post(client_for(hr), employee, action_type="SUSPENSION", start_date="2026-10-19", end_date="2026-10-25",
          pay_percent=0)
    AttendanceService().mark_absent_employees(date(2026, 10, 19))
    assert not AttendanceRecord.objects.filter(employee=employee, date=date(2026, 10, 19), status="ABSENT").exists()
    summary = AttendanceService().get_employee_period_summary(employee, date(2026, 10, 19), date(2026, 10, 19))
    assert summary["suspension_days"] == 1 and summary["absent_days"] == 0
    assert Employee.objects.get(pk=employee.pk).employment_status == "SUSPENDED"


def test_promotion_now_changes_job_department_and_salary(hr, employee, other_dept):
    from apps.employees.models import Designation
    from apps.payroll.models import EmployeeSalary, SalaryStructure

    structure = SalaryStructure.objects.create(name="Std", base_salary=9000)
    old = EmployeeSalary.objects.create(employee=employee, salary_structure=structure, base_salary=9000,
                                        effective_from=date(2025, 1, 1), is_current=True)
    lead = Designation.objects.create(title="Team Lead")
    old_title, old_dept = employee.designation_id, employee.department_id
    c = client_for(hr)
    r = _post(c, employee, action_type="PROMOTION", subject="Excellent year", new_designation=str(lead.id),
              new_department=str(other_dept.id), new_salary="12000", start_date="2026-10-01")
    assert r.status_code == 201, r.data
    assert r.data["status"] == "CLOSED" and r.data["new_designation_title"] == "Team Lead"
    employee.refresh_from_db()
    assert employee.designation_id == lead.id and employee.department_id == other_dept.id
    assert employee.base_salary == Decimal("12000")
    current = EmployeeSalary.objects.get(employee=employee, is_current=True)
    assert current.base_salary == 12000 and current.effective_from == date(2026, 10, 1)
    assert Notification.objects.filter(user=employee.user, title="Congratulations on your promotion").exists()
    assert c.get(f"{ACTIONS}{r.data['id']}/pdf/").status_code == 200
    # job / salary can't be edited afterwards, only cancelled
    assert c.patch(f"{ACTIONS}{r.data['id']}/", {"new_salary": "13000"}, format="json").status_code == 400

    assert c.post(f"{ACTIONS}{r.data['id']}/cancel/", {}, format="json").status_code == 200
    employee.refresh_from_db()
    old.refresh_from_db()
    assert employee.designation_id == old_title and employee.department_id == old_dept
    assert employee.base_salary == Decimal("9000") and old.is_current and old.effective_to is None
    assert EmployeeSalary.objects.filter(employee=employee).count() == 1


def test_scheduled_promotion(hr, employee, freezer):
    from apps.employees.models import Designation

    lead = Designation.objects.create(title="Team Lead")
    r = _post(client_for(hr), employee, action_type="PROMOTION", new_designation=str(lead.id), start_date="2026-11-01")
    assert r.status_code == 201 and r.data["status"] == "OPEN"
    employee.refresh_from_db()
    assert employee.designation_id != lead.id
    # one scheduled promotion at a time
    assert _post(client_for(hr), employee, action_type="PROMOTION", new_designation=str(lead.id),
                 start_date="2026-12-01").status_code == 400
    freezer.move_to("2026-11-01 08:00:00+02:00")
    sync_due()
    employee.refresh_from_db()
    assert employee.designation_id == lead.id
    assert EmployeeAction.objects.get(action_type="PROMOTION").status == "CLOSED"


def test_promotion_salary_needs_sensitive(hr, employee):
    from apps.accounts.models import AccessRole
    from apps.employees.models import Designation

    hr.user.access_role = AccessRole.objects.create(name="Clerk", base_role="HR_MANAGER",
                                                    permissions=["employees.files.view", "employees.files.edit", "employees.actions.view", "employees.actions.manage"])
    hr.user.save()
    lead = Designation.objects.create(title="Team Lead")
    r = _post(client_for(hr), employee, action_type="PROMOTION", new_designation=str(lead.id),
              start_date="2026-10-20", new_salary="15000")
    assert r.status_code == 400 and "new_salary" in r.data["error"]["details"]


def test_unique_employee_code_and_email(hr, employee, dept, designation):
    c = client_for(hr)
    base = {"first_name": "New", "last_name": "Hire", "password": "Str0ng!Passw0rd", "department": str(dept.id),
            "designation": str(designation.id), "date_of_joining": "2026-10-01"}
    # the same e-mail in another case
    r = c.post(EMPLOYEES, {**base, "user_email": "EMP@x.com"}, format="json")
    assert r.status_code == 400 and "user_email" in r.data["error"]["details"]
    # live check, archived employees included
    c.delete(f"{EMPLOYEES}{employee.id}/")
    data = c.get(f"{EMPLOYEES}check-unique/?employee_id=emp&email=emp@x.com&biometric_id=B100").data["data"]
    assert data["employee_id"]["code"] == "EMP" and data["employee_id"]["archived"] is True
    assert data["email"]["taken"] and data["biometric_id"]["taken"]
    assert c.get(f"{EMPLOYEES}check-unique/?employee_id=FREE-1").data["data"]["employee_id"] is None
    # editing an employee: their own values are not "taken"
    data = c.get(f"{EMPLOYEES}check-unique/?employee_id=EMP&exclude={employee.id}").data["data"]
    assert data["employee_id"] is None
    assert client_for(employee).get(f"{EMPLOYEES}check-unique/?employee_id=x").status_code == 403
    r = c.post(EMPLOYEES, {**base, "employee_id": "NEW2", "user_email": "new2@x.com"}, format="json")
    assert r.status_code == 201, r.data


def test_structure_rules(admin, employee, dept, designation):
    c = client_for(admin)
    # duplicates (any case), code normalised to upper case
    assert c.post("/api/v1/employees/departments/", {"name": dept.name.upper(), "code": "ZZ"}, format="json").status_code == 400
    r = c.post("/api/v1/employees/departments/", {"name": "Support", "code": " sup ", "kind": "DIRECTORATE"}, format="json")
    assert r.status_code == 201 and r.data["code"] == "SUP"
    sub = c.post("/api/v1/employees/departments/", {"name": "Tier 1", "code": "T1", "parent": r.data["id"]}, format="json").data
    assert sub["parent_name"] == "Support" and sub["kind"] == "DEPARTMENT"
    # the tree only goes up: no unit under one of its own level, no loops
    assert c.post("/api/v1/employees/departments/", {"name": "Tier 2", "code": "T2", "parent": sub["id"]}, format="json").status_code == 400
    assert c.patch(f"/api/v1/employees/departments/{r.data['id']}/", {"parent": sub["id"]}, format="json").status_code == 400
    # in use → readable 400, unused → deleted
    r = c.delete(f"/api/v1/employees/departments/{dept.id}/")
    assert r.status_code == 400 and "employee" in r.data["error"]["message"]
    assert c.delete(f"/api/v1/employees/departments/{sub['id']}/").status_code == 204
    titles = c.get("/api/v1/employees/designations/").data["results"]
    assert next(t for t in titles if t["id"] == str(designation.id))["employee_count"] >= 1
    assert c.post("/api/v1/employees/designations/", {"title": designation.title.lower()}, format="json").status_code == 400
    # a job in use can be deleted: its holders are left with "no job assigned"
    assert c.delete(f"/api/v1/employees/designations/{designation.id}/").status_code == 204
    employee.refresh_from_db()
    assert employee.designation_id is None


def test_job_levels_named_and_ordered_by_hr(admin, employee):
    from apps.employees.models import JobGrade

    JobGrade.objects.filter(designations__isnull=True).delete()  # start from none, not the standard levels
    c = client_for(admin)
    url = "/api/v1/employees/grades/"
    top = c.post(url, {"name": "Top management"}, format="json").data
    mid = c.post(url, {"name": "Specialist"}, format="json").data
    assert [g["name"] for g in c.get(url).data] == ["Top management", "Specialist"]  # new ones go last
    assert c.post(url, {"name": "specialist"}, format="json").status_code == 400  # duplicate, any case
    assert [g["name"] for g in c.post(f"{url}{mid['id']}/move/", {"direction": "up"}, format="json").data] == ["Specialist", "Top management"]
    title = c.post("/api/v1/employees/designations/", {"title": "Accountant", "grade": top["id"]}, format="json").data
    assert title["grade_name"] == "Top management"
    assert c.delete(f"{url}{top['id']}/").status_code == 400  # in use by a title
    assert client_for(employee).post(url, {"name": "Nope"}, format="json").status_code == 403
    assert client_for(employee).get(url).status_code == 200


def test_end_of_service_waits_for_custody(hr, admin, employee, freezer):
    from apps.assets.models import Asset, AssetAssignment, AssetCategory
    from apps.notifications.models import Notification

    c = client_for(hr)
    laptop = Asset.objects.create(name="Laptop", category=AssetCategory.objects.create(name="PCs", code_prefix="PC"))
    held = AssetAssignment.objects.create(asset=laptop, employee=employee, assigned_date=TODAY)
    # effective today: refused while the laptop is out
    r = _post(c, employee, action_type="TERMINATION", termination_reason="RESIGNATION", end_date="2026-10-20")
    assert r.status_code == 400 and "PC-0001" in str(r.data)
    # scheduled: allowed, the employee is reminded, custody staff alerted if the day comes first
    r = _post(c, employee, action_type="TERMINATION", termination_reason="END_OF_CONTRACT", end_date="2026-10-31")
    assert r.status_code == 201, r.data
    assert "PC-0001" in Notification.objects.filter(user=employee.user).latest("created_at").message
    freezer.move_to("2026-10-31 08:00:00+03:00")
    sync_due()
    assert Notification.objects.filter(user=admin.user, title="Custody not handed back").exists()
    # nothing new can be handed to someone who has left
    held.is_current = False
    held.save()
    laptop.status = "AVAILABLE"
    laptop.save()
    r = c.post("/api/v1/assets/assignments/", {"asset": str(laptop.id), "employee": str(employee.id),
                                               "assigned_date": "2026-10-31"}, format="json")
    assert r.status_code == 400
