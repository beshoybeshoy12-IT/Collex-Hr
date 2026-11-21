"""Promotion / transfer / demotion follow the job levels; the title changes only through them."""

from apps.employees.models import Designation, JobGrade

from .conftest import client_for
from .test_employee_actions import ACTIONS, _post  # noqa: F401


def _levels(employee):
    JobGrade.objects.all().delete()  # start from none, not the standard levels
    top = JobGrade.objects.create(name="عليا", rank=1)
    mid = JobGrade.objects.create(name="وسطى", rank=2)
    low = JobGrade.objects.create(name="تنفيذي", rank=3)
    employee.designation.grade = mid
    employee.designation.save()
    return top, mid, low


def test_demotion_goes_one_level_down_and_keeps_pay(hr, employee):
    top, mid, low = _levels(employee)
    lower = Designation.objects.create(title="مساعد", grade=low)
    higher = Designation.objects.create(title="مدير", grade=top)
    c = client_for(hr)
    # not the level directly below / not with a salary
    assert _post(c, employee, action_type="DEMOTION", subject="مخالفة", new_designation=str(higher.id),
                 start_date="2026-10-01").status_code == 400
    r = _post(c, employee, action_type="DEMOTION", subject="مخالفة", new_designation=str(lower.id),
              start_date="2026-10-01", new_salary="100")
    assert r.status_code == 400 and "new_salary" in str(r.data)
    salary = employee.base_salary
    r = _post(c, employee, action_type="DEMOTION", subject="مخالفة", new_designation=str(lower.id), start_date="2026-10-01")
    assert r.status_code == 201, r.data
    employee.refresh_from_db()
    assert employee.designation_id == lower.id and employee.base_salary == salary
    assert c.get(f"{ACTIONS}{r.data['id']}/pdf/").status_code == 200
    # cancelling puts the old title back
    assert c.post(f"{ACTIONS}{r.data['id']}/cancel/", {}, format="json").status_code == 200
    employee.refresh_from_db()
    assert employee.designation.title != "مساعد"


def test_transfer_same_level_promotion_not_down(hr, employee):
    top, mid, low = _levels(employee)
    peer = Designation.objects.create(title="زميل", grade=mid)
    lower = Designation.objects.create(title="مساعد", grade=low)
    c = client_for(hr)
    assert _post(c, employee, action_type="TRANSFER", subject="نقل", new_designation=str(lower.id),
                 start_date="2026-10-01").status_code == 400
    assert _post(c, employee, action_type="PROMOTION", subject="ترقية", new_designation=str(lower.id),
                 start_date="2026-10-01").status_code == 400
    r = _post(c, employee, action_type="TRANSFER", subject="نقل", new_designation=str(peer.id), start_date="2026-10-01")
    assert r.status_code == 201, r.data
    employee.refresh_from_db()
    assert employee.designation_id == peer.id


def test_title_not_changed_from_the_employee_form(hr, employee):
    other = Designation.objects.create(title="آخر")
    r = client_for(hr).patch(f"/api/v1/employees/{employee.id}/", {"designation": str(other.id)}, format="json")
    assert r.status_code == 400 and "designation" in str(r.json())


def test_deleting_a_job_leaves_its_holders_without_one(hr, employee):
    from apps.employees.models import Employee

    job = employee.designation
    c = client_for(hr)
    assert c.delete(f"/api/v1/employees/designations/{job.id}/").status_code == 204
    employee.refresh_from_db()
    assert employee.designation_id is None
    listed = c.get("/api/v1/employees/", {"no_job": "true"}).json()
    rows = listed.get("results") or listed.get("data", {}).get("results") or []
    assert any(r["id"] == str(employee.id) for r in rows)
    # now a job can be given straight from the employee form
    other = Designation.objects.create(title="جديدة")
    assert c.patch(f"/api/v1/employees/{employee.id}/", {"designation": str(other.id)}, format="json").status_code == 200
    assert Employee.objects.get(pk=employee.pk).designation_id == other.id


def test_head_of_unit_from_the_employee_form(hr, employee):
    c = client_for(hr)
    unit = employee.department
    r = c.patch(f"/api/v1/employees/{employee.id}/", {"make_head": True}, format="json")
    assert r.status_code == 200
    unit.refresh_from_db()
    assert unit.head_id == employee.user_id
    data = r.json().get("data", r.json())
    assert any(u["id"] == str(unit.id) for u in data["headed_units"])
    assert c.patch(f"/api/v1/employees/{employee.id}/", {"make_head": False}, format="json").status_code == 200
    unit.refresh_from_db()
    assert unit.head_id is None
