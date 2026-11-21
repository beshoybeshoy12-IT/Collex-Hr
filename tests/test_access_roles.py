"""Users & permissions: custom permission roles on top of access levels."""

import pytest

from apps.accounts.models import AccessRole, User
from apps.core.access import DEFAULTS, permissions_of
from apps.payroll.services import PayrollService

from .conftest import PASSWORD, client_for, make_employee

pytestmark = pytest.mark.django_db


@pytest.fixture
def accountant(db, dept, designation, shift):
    role = AccessRole.objects.create(name="Accountant", base_role="HR_MANAGER",
                                     permissions=["payroll.runs.view", "payroll.runs.prepare", "payroll.payslips.view", "payroll.elements.manage"])
    emp = make_employee("acc@x.com", "EMPLOYEE", dept, designation, shift, code="ACC")
    emp.user.access_role = role
    emp.user.save()
    return emp


def test_system_roles_reproduce_defaults(hr, manager, employee, admin):
    assert permissions_of(hr.user) == DEFAULTS["HR_MANAGER"]
    assert permissions_of(manager.user) == DEFAULTS["DEPT_MANAGER"]
    assert permissions_of(employee.user) == frozenset()
    assert "payroll.runs.approve" in permissions_of(admin.user)
    assert AccessRole.objects.filter(is_system=True).count() == 3


def test_custom_role_sets_level_and_limits_modules(accountant, employee, freezer):
    freezer.move_to("2026-10-28 10:00:00+00:00")
    accountant.user.refresh_from_db()
    assert accountant.user.role == "HR_MANAGER"  # level follows the role
    c = client_for(accountant)
    assert c.get("/api/v1/payroll/runs/").status_code == 200
    assert c.post("/api/v1/payroll/runs/generate/", {"year": 2026, "month": 9}, format="json").status_code == 201
    run_id = c.get("/api/v1/payroll/runs/").data["results"][0]["id"]
    assert c.post(f"/api/v1/payroll/runs/{run_id}/approve/").status_code == 403  # no payroll.runs.approve
    # no access outside payroll
    assert c.get("/api/v1/attendance/locations/").status_code == 403
    assert c.get("/api/v1/audit/").status_code == 403
    assert c.get("/api/v1/auth/users/").status_code == 403
    # directory for pickers, without salaries; no editing
    r = c.get(f"/api/v1/employees/{employee.id}/")
    assert r.status_code == 200 and "base_salary" not in r.data
    assert c.patch(f"/api/v1/employees/{employee.id}/", {"phone_number": "1"}, format="json").status_code == 403
    assert c.get("/api/v1/payroll/payslips/").data["count"] >= 2  # but every payslip


def test_granting_payroll_approval(accountant, freezer):
    freezer.move_to("2026-10-28 10:00:00+00:00")
    role = accountant.user.access_role
    role.permissions = role.permissions + ["payroll.runs.approve"]
    role.save()
    run = PayrollService().generate_monthly_payroll(2026, 9)
    assert client_for(accountant).post(f"/api/v1/payroll/runs/{run.id}/approve/").status_code == 200


def test_sensitive_fields_need_permission(dept, designation, shift, employee):
    role = AccessRole.objects.create(name="Recruiter", base_role="HR_MANAGER",
                                     permissions=["employees.files.view", "employees.files.edit"])
    rec = make_employee("rec@x.com", "EMPLOYEE", dept, designation, shift, code="REC")
    rec.user.access_role = role
    rec.user.save()
    c = client_for(rec)
    data = c.get(f"/api/v1/employees/{employee.id}/").data
    assert "base_salary" not in data and "national_id" not in data
    r = c.patch(f"/api/v1/employees/{employee.id}/", {"base_salary": "99999"}, format="json")
    assert r.status_code == 400
    assert c.patch(f"/api/v1/employees/{employee.id}/", {"phone_number": "0100"}, format="json").status_code == 200


def test_editing_system_role_changes_everyone_on_it(hr):
    role = AccessRole.objects.get(is_system=True, base_role="HR_MANAGER")
    assert client_for(hr).get("/api/v1/audit/").status_code == 200
    role.permissions = [p for p in role.permissions if p != "reports.audit.view"]
    role.save()
    assert client_for(hr).get("/api/v1/audit/").status_code == 403


def test_team_manager_without_approval(manager, employee, annual):
    role = AccessRole.objects.create(name="Team lead (view only)", base_role="DEPT_MANAGER", permissions=["team.members.view"])
    manager.user.access_role = role
    manager.user.save()
    leave = client_for(employee).post("/api/v1/leaves/requests/", {
        "leave_type": str(annual.id), "start_date": "2030-01-07", "end_date": "2030-01-07", "reason": "x",
    }, format="json").data
    c = client_for(manager)
    assert c.get("/api/v1/leaves/requests/").data["count"] == 1  # still sees the team
    assert c.post(f"/api/v1/leaves/requests/{leave['id']}/approve/").status_code == 400


def test_role_cannot_exceed_its_level():
    role = AccessRole.objects.create(name="Odd", base_role="DEPT_MANAGER", permissions=["payroll.runs.prepare", "team.members.view"])
    assert role.permissions == ["team.members.view"]


def test_user_management_api(hr, admin, employee, dept, designation):
    c = client_for(hr)
    # accounts are never created on their own: a person joins as an employee
    body = {"email": "new@x.com", "first_name": "New", "last_name": "User", "role": "EMPLOYEE", "password": PASSWORD}
    assert c.post("/api/v1/auth/users/", body, format="json").status_code == 405
    person = {"employee_id": "N-1", "first_name": "New", "last_name": "User", "user_email": "new@x.com", "password": PASSWORD,
              "department": str(dept.id), "designation": str(designation.id), "date_of_joining": "2026-01-01"}
    r = c.post("/api/v1/employees/", person, format="json")
    assert r.status_code == 201, r.data
    new = User.objects.get(email="new@x.com")
    assert new.must_change_password and new.check_password(PASSWORD) and new.employee_profile.employee_id == "00001"
    # HR cannot create back-office users or edit other back-office accounts
    r = c.post("/api/v1/employees/", {**person, "employee_id": "N-2", "user_email": "x2@x.com", "user_role": "HR_MANAGER"}, format="json")
    assert r.status_code == 400
    assert c.patch(f"/api/v1/auth/users/{admin.user.id}/", {"is_active": False}, format="json").status_code == 400
    acc = AccessRole.objects.create(name="Accountant", base_role="HR_MANAGER", permissions=["payroll.runs.view"])
    assert c.patch(f"/api/v1/auth/users/{new.id}/", {"access_role": str(acc.id)}, format="json").status_code == 400
    # Super Admin can
    r = client_for(admin).patch(f"/api/v1/auth/users/{new.id}/", {"access_role": str(acc.id)}, format="json")
    assert r.status_code == 200 and r.data["role"] == "HR_MANAGER" and r.data["permissions"] == ["payroll.runs.view"]
    # self-lockout guard
    assert client_for(admin).patch(f"/api/v1/auth/users/{admin.user.id}/", {"role": "EMPLOYEE"}, format="json").status_code == 400
    assert client_for(employee).get("/api/v1/auth/users/").status_code == 403


def test_roles_api(hr, admin):
    assert client_for(hr).get("/api/v1/auth/roles/").status_code == 200
    body = {"name": "Payroll clerk", "base_role": "HR_MANAGER", "permissions": ["payroll.runs.view"]}
    assert client_for(hr).post("/api/v1/auth/roles/", body, format="json").status_code == 403
    c = client_for(admin)
    r = c.post("/api/v1/auth/roles/", body, format="json")
    assert r.status_code == 201, r.data
    assert c.post("/api/v1/auth/roles/", {**body, "name": "Bad", "permissions": ["nope"]}, format="json").status_code == 400
    assert c.post("/api/v1/auth/roles/", {**body, "name": "Bad2", "base_role": "EMPLOYEE"}, format="json").status_code == 400
    system = AccessRole.objects.get(is_system=True, base_role="EMPLOYEE")
    assert c.delete(f"/api/v1/auth/roles/{system.id}/").status_code == 400
    rows = {x["name"]: x for x in c.get("/api/v1/auth/roles/").data["results"]}
    assert rows["HR / back office"]["user_count"] >= 1
    catalog = c.get("/api/v1/auth/roles/catalog/").data["data"]
    assert {"code": "payroll.runs.approve", "module": "payroll", "feature": "payroll.runs", "action": "approve",
            "risk": "critical"} in catalog["permissions"]


def test_hr_notifications_follow_permissions(hr, manager, employee, annual, dept, designation, shift):
    other = make_employee("hr2@x.com", "HR_MANAGER", dept, designation, shift, code="HR2")
    role = AccessRole.objects.create(name="No leaves", base_role="HR_MANAGER", permissions=["payroll.runs.view"])
    other.user.access_role = role
    other.user.save()
    leave = client_for(employee).post("/api/v1/leaves/requests/", {
        "leave_type": str(annual.id), "start_date": "2030-01-07", "end_date": "2030-01-07", "reason": "x",
    }, format="json").data
    client_for(manager).post(f"/api/v1/leaves/requests/{leave['id']}/approve/")
    assert hr.user.notifications.filter(title__icontains="awaiting HR").exists()
    assert not other.user.notifications.filter(title__icontains="awaiting HR").exists()


def test_me_returns_permissions(employee, hr):
    assert client_for(employee).get("/api/v1/me/").data["data"]["permissions"] == []
    assert "payroll.runs.prepare" in client_for(hr).get("/api/v1/me/").data["data"]["permissions"]


def test_new_employee_gets_a_permission_role(admin, dept, designation):
    acc = AccessRole.objects.create(name="Payroll clerk", base_role="HR_MANAGER", permissions=["payroll.runs.view"])
    person = {"employee_id": "P-1", "first_name": "Pay", "last_name": "Clerk", "password": PASSWORD,
              "department": str(dept.id), "designation": str(designation.id), "date_of_joining": "2026-01-01"}
    c = client_for(admin)
    # the role must sit on the chosen level
    assert c.post("/api/v1/employees/", {**person, "access_role": str(acc.id)}, format="json").status_code == 400
    r = c.post("/api/v1/employees/", {**person, "user_role": "HR_MANAGER", "access_role": str(acc.id)}, format="json")
    assert r.status_code == 201, r.data
    user = User.objects.get(employee_profile__user__first_name="Pay")
    assert user.role == "HR_MANAGER" and user.access_role == acc and user.permission_codes == ["payroll.runs.view"]


# ─── per screen and action (ISO/IEC 27001 access control) ─────────────────────

def _user_with(codes, dept, designation, shift, code="X1"):
    role = AccessRole.objects.create(name=f"Role {code}", base_role="HR_MANAGER", permissions=codes)
    emp = make_employee(f"{code.lower()}@x.com", "EMPLOYEE", dept, designation, shift, code=code)
    emp.user.access_role = role
    emp.user.save()
    return emp


def test_old_codes_become_their_equivalents():
    from apps.core.access import normalize

    assert normalize(["payroll.approve"]) == ["payroll.runs.approve", "payroll.runs.view"]
    assert "assets.cash.settle" in normalize(["assets.manage"])
    role = AccessRole.objects.create(name="Legacy", base_role="HR_MANAGER", permissions=["leaves.view"])
    assert role.permissions == ["leaves.requests.view"]


def test_any_action_includes_viewing_the_screen(admin):
    r = client_for(admin).post("/api/v1/auth/roles/", {
        "name": "Store keeper", "base_role": "HR_MANAGER", "permissions": ["assets.items.create"],
    }, format="json")
    assert r.status_code == 201 and r.data["permissions"] == ["assets.items.create", "assets.items.view"]


def test_cash_only_role_sees_cash_and_nothing_else(dept, designation, shift, employee):
    from apps.assets.models import Asset, AssetCategory, AssetStore

    laptops = AssetCategory.objects.create(name="Laptops", code_prefix="LT")
    Asset.objects.create(name="ThinkPad", category=laptops, store=AssetStore.objects.create(name="Main"))
    cash = AssetCategory.objects.create(name="Petty cash", code_prefix="CS", kind="CASH")
    teller = _user_with(["assets.cash.view", "assets.cash.issue"], dept, designation, shift, code="TEL")
    c = client_for(teller)
    assert c.get("/api/v1/assets/").data["count"] == 0  # no items
    r = c.post("/api/v1/assets/issue-cash/", {"category": str(cash.id), "name": "Fuel", "employee": str(employee.id),
                                              "amount": "500", "assigned_date": "2026-10-01"}, format="json")
    assert r.status_code in (200, 201), r.data
    assert c.get("/api/v1/assets/").data["count"] == 1
    assignment = c.get("/api/v1/assets/assignments/").data["results"][0]["id"]
    assert c.post(f"/api/v1/assets/assignments/{assignment}/settle/", {"settled_date": "2026-10-02"}).status_code == 403
    assert c.post("/api/v1/assets/categories/", {"name": "X", "code_prefix": "XX"}, format="json").status_code == 403


def test_view_only_screens(dept, designation, shift, employee):
    viewer = _user_with(["employees.files.view", "organization.locations.view"], dept, designation, shift, code="VW")
    c = client_for(viewer)
    assert c.get(f"/api/v1/employees/{employee.id}/").status_code == 200
    assert c.patch(f"/api/v1/employees/{employee.id}/", {"phone_number": "1"}, format="json").status_code == 403
    assert c.get("/api/v1/attendance/locations/").status_code == 200
    assert c.post("/api/v1/attendance/locations/", {"name": "HQ"}, format="json").status_code == 403


def test_conflicting_duties_are_reported_and_roles_reviewed(admin):
    c = client_for(admin)
    r = c.post("/api/v1/auth/roles/", {"name": "Payroll all", "base_role": "HR_MANAGER",
                                       "permissions": ["payroll.runs.prepare", "payroll.runs.approve"]}, format="json")
    assert r.status_code == 201 and r.data["conflicts"] == [
        {"a": "payroll.runs.prepare", "b": "payroll.runs.approve", "key": "payroll"}]
    assert r.data["reviewed_at"] is None
    r = c.post(f"/api/v1/auth/roles/{r.data['id']}/review/")
    assert r.status_code == 200 and r.data["reviewed_at"] and r.data["reviewed_by_name"]
