"""Organisation tree (sector → directorate → department) and who decides a request."""

from datetime import date, timedelta

import pytest
from django.utils import timezone

from apps.employees.hierarchy import approval_chain, escalate_pending
from apps.employees.models import Department
from apps.hr_requests.models import EmployeeRequest
from apps.notifications.models import Notification

from .conftest import client_for, make_employee

REQUESTS = "/api/v1/requests/"


@pytest.fixture
def tree(db, designation, shift):
    """Sector → directorate → department, a head on each, and a worker in the department."""
    sector = Department.objects.create(name="Operations sector", code="OPS", kind="SECTOR")
    directorate = Department.objects.create(name="IT directorate", code="ITD", kind="DIRECTORATE", parent=sector)
    department = Department.objects.create(name="Support", code="SUP", kind="DEPARTMENT", parent=directorate)
    people = {}
    for key, unit, role in (("sector", sector, "DEPT_MANAGER"), ("director", directorate, "DEPT_MANAGER"),
                            ("lead", department, "DEPT_MANAGER")):
        people[key] = make_employee(f"{key}@x.com", role, unit, designation, shift)
        unit.head = people[key].user
        unit.save()
    people["worker"] = make_employee("worker@x.com", "EMPLOYEE", department, designation, shift)
    return people


def _wfh(person):
    day = (date.today() + timedelta(days=3)).isoformat()
    r = client_for(person).post(REQUESTS, {"request_type": "WORK_FROM_HOME", "start_date": day, "end_date": day}, format="json")
    assert r.status_code == 201, r.data
    return EmployeeRequest.objects.get(pk=r.data["id"])


def _waiting_for(person):
    return [r["id"] for r in client_for(person).get("/api/v1/me/approvals/").data["data"]["requests"]]


def _age(req, hours):
    EmployeeRequest.objects.filter(pk=req.pk).update(created_at=timezone.now() - timedelta(hours=hours))
    req.refresh_from_db()


def test_chain_goes_up_and_skips_the_requester(tree):
    worker, lead, director, sector = (tree[k] for k in ("worker", "lead", "director", "sector"))
    assert approval_chain(worker) == [lead.user, director.user, sector.user]
    # a head's own request goes straight to the head above
    assert approval_chain(lead) == [director.user, sector.user]
    assert approval_chain(sector) == []  # nobody above → HR decides


def test_first_head_decides_then_escalation_after_the_delay(tree):
    worker, lead, director, sector = (tree[k] for k in ("worker", "lead", "director", "sector"))
    req = _wfh(worker)
    assert Notification.objects.filter(user=lead.user, data__id=str(req.id)).exists()
    assert str(req.id) in _waiting_for(lead) and str(req.id) not in _waiting_for(director)
    # the director may not decide yet
    assert client_for(director).post(f"{REQUESTS}{req.id}/approve/", {}, format="json").status_code == 400

    _age(req, 49)  # past the 48-hour default
    assert escalate_pending() == 1 and escalate_pending() == 0  # told once
    assert Notification.objects.filter(user=director.user, data__id=str(req.id)).exists()
    assert str(req.id) in _waiting_for(director) and str(req.id) not in _waiting_for(sector)
    assert client_for(director).post(f"{REQUESTS}{req.id}/approve/", {}, format="json").status_code == 200
    req.refresh_from_db()
    assert req.status == "APPROVED"


def test_a_heads_request_goes_to_the_head_above(tree):
    lead, director = tree["lead"], tree["director"]
    req = _wfh(lead)
    assert Notification.objects.filter(user=director.user, data__id=str(req.id)).exists()
    assert str(req.id) in _waiting_for(director)
    assert client_for(director).post(f"{REQUESTS}{req.id}/approve/", {}, format="json").status_code == 200


def test_upper_heads_see_everyone_below(tree):
    from apps.core.permissions import managed_employees_q
    from apps.employees.models import Employee

    seen = set(Employee.objects.filter(managed_employees_q(tree["sector"].user)).values_list("employee_id", flat=True))
    assert {tree["director"].employee_id, tree["lead"].employee_id, tree["worker"].employee_id} <= seen
    seen = set(Employee.objects.filter(managed_employees_q(tree["lead"].user)).values_list("employee_id", flat=True))
    assert tree["director"].employee_id not in seen and tree["worker"].employee_id in seen


def test_new_employee_made_head_of_their_unit(admin, tree, designation):
    unit = Department.objects.create(name="Networks", code="NET", kind="DEPARTMENT", parent=tree["director"].department)
    r = client_for(admin).post("/api/v1/employees/", {
        "first_name": "New", "last_name": "Head", "password": "Str0ng-Test-Pass!", "employee_id": "NH1",
        "department": str(unit.id), "designation": str(designation.id), "date_of_joining": "2026-01-01",
        "make_head": True,
    }, format="json")
    assert r.status_code == 201, r.data
    unit.refresh_from_db()
    assert unit.head.first_name == "New" and unit.head.role == "DEPT_MANAGER"


def test_escalation_switched_off_globally_or_for_a_unit(admin, tree):
    from apps.core.models import SystemSettings

    worker, director = tree["worker"], tree["director"]
    settings = SystemSettings.load()
    settings.approval_escalation_enabled = False
    settings.save()
    req = _wfh(worker)
    _age(req, 500)
    assert escalate_pending() == 0 and str(req.id) not in _waiting_for(director)

    # on again, but not for the worker's unit
    c = client_for(admin)
    others = [str(tree["sector"].department_id), str(tree["director"].department_id)]
    r = c.patch("/api/v1/settings/", {"approval_escalation_enabled": True, "escalation_unit_ids": others}, format="json")
    assert r.status_code == 200 and str(worker.department_id) not in r.data["escalation_unit_ids"]
    assert escalate_pending() == 0 and str(req.id) not in _waiting_for(director)

    # and for the unit: the director may decide now
    c.patch("/api/v1/settings/", {"escalation_unit_ids": others + [str(worker.department_id)]}, format="json")
    assert str(req.id) in _waiting_for(director)
