"""The employee code: a permanent number shown with the current unit's code (ITD-00042)."""

from apps.employees.models import Department, Employee, parse_employee_number

from rest_framework.test import APIClient

from .conftest import PASSWORD, client_for


def login(name):
    return APIClient().post("/api/v1/auth/login/", {"email": name, "password": PASSWORD}, format="json")

EMPLOYEES = "/api/v1/employees/"


def _hire(c, dept, designation, first="New", **extra):
    body = {"first_name": first, "last_name": "Hire", "password": PASSWORD, "department": str(dept.id),
            "designation": str(designation.id), "date_of_joining": "2026-10-01", **extra}
    r = c.post(EMPLOYEES, body, format="json")
    assert r.status_code == 201, r.data
    return Employee.objects.get(user__first_name=first)


def test_numbers_are_given_in_order_and_never_reused(hr, dept, designation):
    c = client_for(hr)
    first = _hire(c, dept, designation, "One", employee_id="TYPED-9")  # a typed code is ignored
    second = _hire(c, dept, designation, "Two")
    assert (first.employee_id, second.employee_id) == ("00001", "00002")
    assert first.code == f"{dept.code}-00001"
    # archiving does not free the number
    c.delete(f"{EMPLOYEES}{second.id}/")
    assert _hire(c, dept, designation, "Three").employee_id == "00003"
    # and it can't be edited
    c.patch(f"{EMPLOYEES}{first.id}/", {"employee_id": "77777"}, format="json")
    first.refresh_from_db()
    assert first.employee_id == "00001"


def test_transfer_changes_only_the_prefix(hr, dept, designation):
    c = client_for(hr)
    person = _hire(c, dept, designation, "Mover")
    other = Department.objects.create(name="Assets", code="ASSET")
    assert c.patch(f"{EMPLOYEES}{person.id}/", {"department": str(other.id)}, format="json").status_code == 200
    person.refresh_from_db()
    assert person.employee_id == "00001" and person.code == "ASSET-00001"
    data = c.get(f"{EMPLOYEES}{person.id}/").json()
    assert data.get("data", data)["employee_code"] == "ASSET-00001"
    # renaming the unit's code renames everyone's prefix
    other.code = "AST"
    other.save()
    person.refresh_from_db()
    assert person.code == "AST-00001"


def test_sign_in_and_search_with_any_spelling(hr, dept, designation):
    c = client_for(hr)
    person = _hire(c, dept, designation, "Signer")
    for name in (f"{dept.code}-00001", "00001", "1", "OLD-00001"):
        r = login(name)
        assert r.status_code == 200, name
        assert r.data["user"]["employee_code"] == person.code
    found = c.get(f"{EMPLOYEES}?search={dept.code}-00001").json()
    assert [e["id"] for e in found.get("results", found.get("data", {}).get("results", []))] == [str(person.id)]


def test_parse_employee_number():
    assert parse_employee_number("ITD-00042") == "00042"
    assert parse_employee_number("itd-42") == "00042"
    assert parse_employee_number("42") == "00042"
    assert parse_employee_number("someone@x.com") is None


def test_next_number_preview(hr, employee):
    r = client_for(hr).get(f"{EMPLOYEES}next-number/")
    assert r.status_code == 200 and r.data["data"]["number"] == "00001"
    assert client_for(employee).get(f"{EMPLOYEES}next-number/").status_code == 403
