"""HR's phones page: filters, search, and replacing an employee's phone with a new one."""

from apps.accounts.models import MobileDevice

from .conftest import client_for

DEVICES = "/api/v1/auth/devices/"


def _phone(employee, device_id, status, model):
    return MobileDevice.objects.create(user=employee.user, device_id=device_id, platform="ANDROID",
                                       device_model=model, status=status)


def test_search_and_filters(hr, employee, outsider):
    _phone(employee, "a", "APPROVED", "Pixel 8")
    _phone(outsider, "b", "PENDING", "Galaxy A54")
    c = client_for(hr)
    rows = lambda q: [d["device_model"] for d in c.get(f"{DEVICES}?{q}").data["results"]]  # noqa: E731
    assert rows("search=galaxy") == ["Galaxy A54"]
    assert rows(f"search={employee.employee_id}") == ["Pixel 8"]
    assert rows("status=PENDING") == ["Galaxy A54"]
    assert rows(f"department={employee.department_id}") == ["Pixel 8"]
    assert set(rows("registered_from=2000-01-01")) == {"Pixel 8", "Galaxy A54"}
    assert rows("registered_to=2000-01-01") == []
    data = c.get(f"{DEVICES}?search=galaxy").data["results"][0]
    assert data["employee_code"] == outsider.code and data["replaces"] == []


def test_replace_blocks_the_old_phone(hr, employee):
    old = _phone(employee, "old", "APPROVED", "Old phone")
    new = _phone(employee, "new", "PENDING", "New phone")
    c = client_for(hr)
    assert c.get(f"{DEVICES}{new.id}/").data["replaces"] == ["Old phone"]
    assert c.post(f"{DEVICES}{new.id}/replace/").status_code == 200
    old.refresh_from_db()
    new.refresh_from_db()
    assert (old.status, new.status) == ("BLOCKED", "APPROVED")
    assert client_for(employee).post(f"{DEVICES}{new.id}/replace/").status_code == 403
