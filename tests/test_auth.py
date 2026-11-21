"""Login, logout (token blacklist), password reset via OTP, forced password change."""

import re

import pytest
from django.core import mail
from rest_framework.test import APIClient

from apps.accounts.models import MobileDevice

from .conftest import PASSWORD, client_for

pytestmark = pytest.mark.django_db


def login(email, password=PASSWORD):
    return APIClient().post("/api/v1/auth/login/", {"email": email, "password": password}, format="json")


def test_login_returns_tokens_and_user(employee):
    r = login("emp@x.com")
    assert r.status_code == 200
    assert {"access", "refresh", "user"} <= set(r.data)
    assert r.data["user"]["employee_code"] == employee.code
    assert r.data["user"]["role"] == "EMPLOYEE"


def test_bad_login_has_error_envelope(employee):
    r = login("emp@x.com", "wrong-password")
    assert r.status_code == 401
    assert r.data["success"] is False and r.data["detail"]


def test_logout_blacklists_refresh_and_stops_push(employee):
    tokens = login("emp@x.com").data
    MobileDevice.objects.create(user=employee.user, device_id="d1", platform="ANDROID", fcm_token="tok")
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    r = c.post("/api/v1/auth/logout/", {"refresh": tokens["refresh"], "device_id": "d1"}, format="json")
    assert r.status_code == 200
    r = APIClient().post("/api/v1/auth/token/refresh/", {"refresh": tokens["refresh"]}, format="json")
    assert r.status_code == 401
    device = MobileDevice.objects.get(device_id="d1")
    assert device.fcm_token == "" and device.is_active is False


def test_password_reset_with_otp(employee):
    c = APIClient()
    assert c.post("/api/v1/auth/forgot-password/", {"email": "emp@x.com"}, format="json").status_code == 200
    assert c.post("/api/v1/auth/forgot-password/", {"email": "nobody@x.com"}, format="json").status_code == 200
    assert len(mail.outbox) == 1
    code = re.search(r"code is: (\d{6})", mail.outbox[0].body).group(1)
    bad = c.post("/api/v1/auth/reset-password/", {"email": "emp@x.com", "code": "000000", "new_password": "Brand-New-Pass-9"}, format="json")
    assert bad.status_code == 400
    ok = c.post("/api/v1/auth/reset-password/", {"email": "emp@x.com", "code": code, "new_password": "Brand-New-Pass-9"}, format="json")
    assert ok.status_code == 200
    assert login("emp@x.com", "Brand-New-Pass-9").status_code == 200
    # code is single-use
    again = c.post("/api/v1/auth/reset-password/", {"email": "emp@x.com", "code": code, "new_password": "Another-Pass-77"}, format="json")
    assert again.status_code == 400


def test_hr_creates_employee_with_login_in_one_call(hr, dept, designation):
    r = client_for(hr).post("/api/v1/employees/", {
        "user_email": "new@x.com", "first_name": "New", "last_name": "Hire", "password": "Temp-Pass-12345",
        "employee_id": "NEW1", "department": str(dept.id), "designation": str(designation.id),
        "date_of_joining": "2026-10-01",
    }, format="json")
    assert r.status_code == 201, r.data
    res = login("new@x.com", "Temp-Pass-12345")
    assert res.status_code == 200 and res.data["user"]["must_change_password"] is True


def test_change_password_returns_fresh_tokens(employee):
    r = client_for(employee).post("/api/v1/auth/change-password/", {
        "old_password": PASSWORD, "new_password": "Changed-Pass-123",
    }, format="json")
    assert r.status_code == 200 and "access" in r.data["data"]


def test_web_dashboard_is_for_admins_and_managers(hr, manager, employee):
    from rest_framework.test import APIClient

    from .conftest import PASSWORD

    c = APIClient()
    r = c.post("/api/v1/auth/login/", {"email": "emp@x.com", "password": PASSWORD, "client": "web"}, format="json")
    wrong = c.post("/api/v1/auth/login/", {"email": "emp@x.com", "password": "nope-nope-1", "client": "web"}, format="json")
    # indistinguishable from a wrong password: nothing tells the employee a web dashboard exists
    assert r.status_code == wrong.status_code == 401 and r.data == wrong.data
    # the mobile app (no client flag) still signs in
    r = c.post("/api/v1/auth/login/", {"email": "emp@x.com", "password": PASSWORD}, format="json")
    assert r.status_code == 200 and r.data["user"]["web_access"] is False
    # notifications they receive carry no web link
    from apps.notifications.models import Notification
    from apps.notifications.services import notify

    notify([employee.user, hr.user], "t", "m", link="/dashboard/leaves")
    assert Notification.objects.get(user=employee.user).link is None
    assert Notification.objects.get(user=hr.user).link == "/dashboard/leaves"
    r = c.post("/api/v1/auth/login/", {"email": "hr@x.com", "password": PASSWORD, "client": "web"}, format="json")
    assert r.status_code == 200 and r.data["user"]["web_access"] is True
    # a manager of a non-HR department: mobile app only
    r = c.post("/api/v1/auth/login/", {"email": "mgr@x.com", "password": PASSWORD, "client": "web"}, format="json")
    assert r.status_code == 401
    # where an account signs in is HR's switch, apart from the level: open the web for this employee
    admin_c = APIClient()
    admin_c.force_authenticate(hr.user)
    assert admin_c.patch(f"/api/v1/auth/users/{employee.user.id}/", {"web_enabled": True}, format="json").status_code == 200
    r = c.post("/api/v1/auth/login/", {"email": "emp@x.com", "password": PASSWORD, "client": "web"}, format="json")
    assert r.status_code == 200 and r.data["user"]["web_access"] is True
    web_session = r.data["access"]
    app_session = c.post("/api/v1/auth/login/", {"email": "emp@x.com", "password": PASSWORD}, format="json").data["access"]
    # closing the app ends the app session at once; the web one carries on
    admin_c.patch(f"/api/v1/auth/users/{employee.user.id}/", {"app_enabled": False}, format="json")
    assert APIClient(HTTP_AUTHORIZATION=f"Bearer {app_session}").get("/api/v1/auth/profile/").status_code == 401
    assert APIClient(HTTP_AUTHORIZATION=f"Bearer {web_session}").get("/api/v1/auth/profile/").status_code == 200
    assert c.post("/api/v1/auth/login/", {"email": "emp@x.com", "password": PASSWORD}, format="json").status_code == 401
    # the users page splits the two audiences
    web = {u["email"] for u in admin_c.get("/api/v1/auth/users/?audience=web").data["results"]}
    app = {u["email"] for u in admin_c.get("/api/v1/auth/users/?audience=app").data["results"]}
    assert {"hr@x.com", "emp@x.com"} <= web and "mgr@x.com" in app and not web & app
