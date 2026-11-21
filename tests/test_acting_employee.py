"""The acting employee (القائم بالعمل) of a leave."""

from datetime import timedelta

import pytest

from apps.core.utils import local_today
from apps.leaves.models import LeaveRequest

from .conftest import client_for, make_employee

LEAVES = "/api/v1/leaves/requests/"
MINE = "/api/v1/me/leaves/"


@pytest.fixture
def colleague(dept, designation, shift):
    return make_employee("col@x.com", "EMPLOYEE", dept, designation, shift, code="COL")


def _days(a, b):
    """`a`..`b` days ahead, moved forward so the period starts on a working day (Fri/Sat are the weekend)."""
    start = local_today() + timedelta(days=a)
    while start.weekday() in (4, 5):
        start += timedelta(days=1)
    return str(start), str(start + timedelta(days=b - a))


def _request(who, annual, substitute, a=10, b=11, url=MINE):
    start, end = _days(a, b)
    return client_for(who).post(url, {"leave_type": str(annual.id), "start_date": start, "end_date": end,
                                      "reason": "Trip", "substitute": str(substitute.id) if substitute else None},
                                format="json")


def test_acting_employee_accepts_before_approval(employee, colleague, manager, annual):
    r = _request(employee, annual, colleague)
    assert r.status_code == 201, r.data
    leave = LeaveRequest.objects.get(pk=r.data["id"])
    assert leave.substitute_status == "PENDING"
    # the manager can't approve yet, and doesn't see it in the queue
    assert client_for(manager).post(f"{LEAVES}{leave.id}/approve/").status_code == 400
    queue = client_for(manager).get(f"{LEAVES}?awaiting_my_approval=true").data["results"]
    assert str(leave.id) not in [x["id"] for x in queue]
    # the colleague sees it and accepts
    covering = client_for(colleague).get(f"{MINE}covering/").data["data"]
    assert [x["id"] for x in covering] == [str(leave.id)] and covering[0]["can_respond"]
    assert client_for(colleague).post(f"{MINE}{leave.id}/substitute-answer/", {"accept": True}, format="json").status_code == 200
    leave.refresh_from_db()
    assert leave.substitute_status == "ACCEPTED"
    assert client_for(manager).post(f"{LEAVES}{leave.id}/approve/").status_code == 200


def test_declined_then_another_colleague(employee, colleague, manager, annual, dept, designation, shift):
    leave_id = _request(employee, annual, colleague).data["id"]
    client_for(colleague).post(f"{LEAVES}{leave_id}/substitute-answer/", {"accept": False, "note": "Busy"}, format="json")
    assert LeaveRequest.objects.get(pk=leave_id).substitute_status == "DECLINED"
    other = make_employee("oth@x.com", "EMPLOYEE", dept, designation, shift, code="OTH")
    r = client_for(employee).post(f"{MINE}{leave_id}/substitute/", {"substitute": str(other.id)}, format="json")
    assert r.status_code == 200, r.data
    leave = LeaveRequest.objects.get(pk=leave_id)
    assert leave.substitute == other and leave.substitute_status == "PENDING"


def test_who_can_act(employee, colleague, outsider, annual, hr):
    # not myself, not someone from another unit, and required when the type says so
    assert _request(employee, annual, employee).status_code == 400
    assert "substitute" in _request(employee, annual, outsider).data["error"]["details"]
    annual.requires_substitute = True
    annual.save()
    assert "substitute" in _request(employee, annual, None).data["error"]["details"]
    # someone on leave in those dates can't cover
    LeaveRequest.objects.create(employee=colleague, leave_type=annual, start_date=_days(10, 10)[0],
                                end_date=_days(10, 10)[0], total_days=1, reason="x", status="APPROVED")
    assert _request(employee, annual, colleague).status_code == 400
    # HR may pick anyone, and their pick counts as accepted
    r = client_for(hr).post(LEAVES, {
        "employee": str(employee.id), "leave_type": str(annual.id), "start_date": _days(20, 20)[0],
        "end_date": _days(20, 20)[0], "reason": "x", "substitute": str(outsider.id)}, format="json")
    assert r.status_code == 201, r.data
    assert LeaveRequest.objects.get(pk=r.data["id"]).substitute_status == "ACCEPTED"


def test_acting_manager_holds_approvals(manager, employee, colleague, annual, hr):
    """While the head is on leave, the acting employee decides their team's requests."""
    today = local_today()
    head_leave = LeaveRequest.objects.create(
        employee=manager, leave_type=annual, start_date=today, end_date=today + timedelta(days=3), total_days=4,
        reason="x", status="APPROVED", substitute=colleague, substitute_status="ACCEPTED")
    me = client_for(colleague).get("/api/v1/me/").data["data"]
    assert me["is_manager"] and me["acting_for"][0]["name"] == manager.full_name
    # a working day (whatever weekday today is)
    for offset in range(15, 22):
        r = _request(employee, annual, None, a=offset, b=offset)
        if r.status_code == 201:
            break
    assert r.status_code == 201, r.data
    queue = client_for(colleague).get(f"{LEAVES}?awaiting_my_approval=true").data["results"]
    assert r.data["id"] in [x["id"] for x in queue]
    assert client_for(colleague).post(f"{LEAVES}{r.data['id']}/approve/").status_code == 200
    # the powers end with the leave
    head_leave.end_date = today - timedelta(days=1)
    head_leave.start_date = today - timedelta(days=2)
    head_leave.save()
    colleague.user = type(colleague.user).objects.get(pk=colleague.user_id)  # a new request loads the user afresh
    me = client_for(colleague).get("/api/v1/me/").data["data"]
    assert not me["is_manager"] and me["acting_for"] == []


def test_candidates_list(employee, colleague, outsider, manager):
    start, end = _days(5, 6)
    rows = client_for(employee).get(f"{LEAVES}substitutes/?start_date={start}&end_date={end}").data["data"]
    ids = [x["id"] for x in rows]
    assert str(colleague.id) in ids and str(manager.id) in ids and str(outsider.id) not in ids and str(employee.id) not in ids
