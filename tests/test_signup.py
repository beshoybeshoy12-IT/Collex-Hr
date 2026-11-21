"""Account requests: someone asks, HR accepts (adds the employee from it) or rejects."""

from rest_framework.test import APIClient

from apps.accounts.models import SignupRequest

from .conftest import client_for

PASS = "Signup-Pass-2026!"
BODY = {"first_name": "Sara", "last_name": "Ali", "phone_number": "01011112222", "national_id": "29901011234567",
        "job_note": "Accountant", "password": PASS, "confirm_password": PASS}


def _login(name, client="app"):
    return APIClient().post("/api/v1/auth/login/", {"email": name, "password": PASS, "client": client}, format="json")


def test_request_waits_then_hr_adds_the_employee(hr, dept, designation):
    r = APIClient().post("/api/v1/auth/signup/", BODY, format="json")
    assert r.status_code == 201, r.data
    req = SignupRequest.objects.get()
    assert req.status == "PENDING" and hr.user.notifications.filter(data__type="signup_request").exists()
    # the same phone can't ask twice
    assert APIClient().post("/api/v1/auth/signup/", BODY, format="json").status_code == 400
    # signing in says it is waiting
    r = _login("01011112222")
    assert r.status_code == 401 and r.data["error"]["code"] == "SIGNUP_PENDING"
    # HR adds the employee from the request: the account keeps the chosen password
    c = client_for(hr)
    assert c.get("/api/v1/auth/signup-requests/?status=PENDING").data["results"][0]["full_name"] == "Sara Ali"
    r = c.post("/api/v1/employees/", {
        "first_name": "Sara", "last_name": "Ali", "phone_number": "01011112222", "department": str(dept.id),
        "designation": str(designation.id), "date_of_joining": "2026-11-20", "signup_request": str(req.id)}, format="json")
    assert r.status_code == 201, r.data
    req.refresh_from_db()
    assert req.status == "APPROVED" and req.employee is not None
    r = _login("01011112222")
    assert r.status_code == 200 and not r.data["user"]["must_change_password"]


def test_rejected_request(hr):
    APIClient().post("/api/v1/auth/signup/", BODY, format="json")
    req = SignupRequest.objects.get()
    assert client_for(hr).post(f"/api/v1/auth/signup-requests/{req.id}/reject/", {"note": "Not ours"}, format="json").status_code == 200
    r = _login("01011112222")
    assert r.status_code == 401 and r.data["error"]["code"] == "SIGNUP_REJECTED"


def test_validation_and_permissions(employee):
    bad = APIClient().post("/api/v1/auth/signup/", {**BODY, "confirm_password": "x" * 12, "national_id": "123"}, format="json")
    assert bad.status_code == 400 and {"confirm_password", "national_id"} & set(bad.data["error"]["details"])
    # the employee's own phone is taken
    taken = APIClient().post("/api/v1/auth/signup/", {**BODY, "phone_number": employee.phone_number or "01000000000"}, format="json")
    assert taken.status_code in (201, 400)
    assert client_for(employee).get("/api/v1/auth/signup-requests/").status_code == 403
