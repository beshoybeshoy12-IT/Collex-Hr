"""Binding the phone with the code from HR; passwords like Active Directory (must change at next sign-in, or not)."""

from rest_framework.test import APIClient

from apps.accounts.models import MobileDevice, User
from apps.employees.models import Employee

from .conftest import PASSWORD, client_for

PHONE = {"device_id": "dev-1", "platform": "ANDROID", "device_model": "Pixel"}


def _hire(hr, dept, designation, **extra):
    r = client_for(hr).post("/api/v1/employees/", {
        "first_name": "Phone", "last_name": "Hire", "department": str(dept.id), "designation": str(designation.id),
        "date_of_joining": "2026-10-01", "password": PASSWORD, **extra}, format="json")
    assert r.status_code == 201, r.data
    data = r.data.get("data", r.data)
    return Employee.objects.get(pk=data["id"]), data.get("device_code")


def _signed_in(person):
    c = APIClient()
    token = c.post("/api/v1/auth/login/", {"email": person.code, "password": PASSWORD}, format="json").data["access"]
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return c


def test_phone_bound_with_the_code(hr, dept, designation):
    person, code = _hire(hr, dept, designation)
    assert code and len(code) == 6 and code.isdigit()
    assert person.user.must_change_password  # like AD's default
    c = _signed_in(person)
    # without the code the phone waits
    c.post("/api/v1/me/devices/register/", PHONE, format="json")
    assert MobileDevice.objects.get(user=person.user).status == "PENDING"
    assert c.post("/api/v1/me/devices/activate/", {**PHONE, "code": "000000"}, format="json").status_code == 400
    r = c.post("/api/v1/me/devices/activate/", {**PHONE, "code": code}, format="json")
    assert r.status_code == 200, r.data
    assert MobileDevice.objects.get(user=person.user).status == "APPROVED"
    # used: a second phone needs a new code
    assert c.post("/api/v1/me/devices/activate/", {**PHONE, "device_id": "dev-2", "code": code}, format="json").status_code == 400
    rows = client_for(hr).get(f"/api/v1/employees/?search={person.employee_id}").json()
    rows = rows.get("results") or rows.get("data", {}).get("results")
    assert rows[0]["phone_state"] == "BOUND"


def test_code_stays_until_used_and_renew_replaces_it(hr, employee):
    c = client_for(hr)
    url = f"/api/v1/auth/users/{employee.user_id}/device-code/"
    first = c.post(url).data["data"]["code"]
    assert c.post(url).data["data"]["code"] == first  # same open code
    second = c.post(url, {"renew": True}, format="json").data["data"]["code"]
    phone = client_for(employee)
    assert phone.post("/api/v1/me/devices/activate/", {**PHONE, "code": first}, format="json").status_code == 400
    assert phone.post("/api/v1/me/devices/activate/", {**PHONE, "code": second}, format="json").status_code == 200
    assert client_for(employee).post(url).status_code == 403


def test_password_permanent_or_change_at_next_sign_in(hr, dept, designation, employee):
    person, _ = _hire(hr, dept, designation, must_change_password=False)
    assert not User.objects.get(pk=person.user_id).must_change_password
    url = f"/api/v1/auth/users/{employee.user_id}/reset-password/"
    assert client_for(hr).post(url, {"password": "New-Pass-2026!", "must_change": False}, format="json").status_code == 200
    assert not User.objects.get(pk=employee.user_id).must_change_password
    client_for(hr).post(url, {"password": "New-Pass-2027!"}, format="json")
    assert User.objects.get(pk=employee.user_id).must_change_password


def test_change_phone_blocks_the_old_one(hr, employee):
    c = client_for(hr)
    url = f"/api/v1/auth/users/{employee.user_id}/device-code/"
    phone = client_for(employee)
    first = c.post(url).data["data"]["code"]
    assert phone.post("/api/v1/me/devices/activate/", {**PHONE, "code": first}, format="json").status_code == 200
    # a bound phone: no code to hand out until HR changes the phone
    data = c.post(url).data["data"]
    assert data["code"] is None and data["bound_device"]["model"] == "Pixel"
    # "change phone": the old one stops at once, and a new code binds the next
    second = c.post(url, {"change_phone": True}, format="json").data["data"]["code"]
    assert MobileDevice.objects.get(user=employee.user, device_id="dev-1").status == "BLOCKED"
    assert phone.post("/api/v1/me/devices/activate/", {**PHONE, "device_id": "dev-2", "code": second}, format="json").status_code == 200
    status = dict(MobileDevice.objects.filter(user=employee.user).values_list("device_id", "status"))
    assert status == {"dev-1": "BLOCKED", "dev-2": "APPROVED"}


def test_several_phones_when_allowed(hr, employee):
    c = client_for(hr)
    assert c.patch(f"/api/v1/auth/users/{employee.user_id}/", {"multi_device": True}, format="json").status_code == 200
    url = f"/api/v1/auth/users/{employee.user_id}/device-code/"
    phone = client_for(employee)
    assert phone.post("/api/v1/me/devices/activate/", {**PHONE, "code": c.post(url).data["data"]["code"]}, format="json").status_code == 200
    code = c.post(url, {"renew": True}, format="json").data["data"]["code"]
    assert phone.post("/api/v1/me/devices/activate/", {**PHONE, "device_id": "dev-2", "code": code}, format="json").status_code == 200
    status = dict(MobileDevice.objects.filter(user=employee.user).values_list("device_id", "status"))
    assert status == {"dev-1": "APPROVED", "dev-2": "APPROVED"}
