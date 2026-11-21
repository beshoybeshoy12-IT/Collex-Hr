"""Mobile app flows: device binding, geofenced check-in/out, self-service endpoints."""

import pytest

from apps.accounts.models import MobileDevice
from apps.attendance.models import MobilePunch

from .conftest import HQ, client_for

pytestmark = pytest.mark.django_db

INSIDE = {"latitude": HQ[0] + 0.0005, "longitude": HQ[1], "accuracy": 15}  # ~55 m away
OUTSIDE = {"latitude": HQ[0] + 0.01, "longitude": HQ[1], "accuracy": 15}   # ~1.1 km away


def register(c, device_id="phone-1", token="fcm-abc"):
    return c.post("/api/v1/me/devices/register/", {
        "device_id": device_id, "platform": "ANDROID", "device_model": "Pixel 8",
        "app_version": "1.0.0", "fcm_token": token,
    }, format="json")


def test_new_phone_waits_for_its_code_or_hr(employee, hr):
    """A phone is bound with the code from HR (tests/test_device_code.py) or approved by HR."""
    c = client_for(employee)
    r = register(c)
    assert r.status_code == 200 and r.data["data"]["status"] == "PENDING"
    r = register(c, device_id="phone-2", token="fcm-2")
    assert r.data["data"]["status"] == "PENDING"
    assert hr.user.notifications.filter(category="DEVICE").exists()
    device = MobileDevice.objects.get(device_id="phone-2")
    r = client_for(hr).post(f"/api/v1/auth/devices/{device.id}/approve/")
    assert r.status_code == 200 and r.data["data"]["status"] == "APPROVED"


def test_shared_phone_is_not_auto_approved(employee, outsider):
    register(client_for(employee))
    r = register(client_for(outsider), token="fcm-other")
    assert r.data["data"]["status"] == "PENDING"


def test_check_in_inside_geofence(employee, approved_device, freezer):
    freezer.move_to("2026-10-05 06:05:00+00:00")  # 09:05 Cairo (UTC+3 in October)
    c = client_for(employee)
    r = c.post("/api/v1/me/attendance/check-in/", {"device_id": "phone-1", **INSIDE}, format="json")
    assert r.status_code == 200, r.data
    today = r.data["data"]["today"]
    assert today["checked_in"] and today["can_check_out"] and not today["record"]["is_late_entry"]
    assert r.data["data"]["punch"]["location_name"] == "HQ"

    # Double tap → same punch returned, no error
    r2 = c.post("/api/v1/me/attendance/check-in/", {"device_id": "phone-1", **INSIDE}, format="json")
    assert r2.status_code == 200 and r2.data["data"]["punch"]["id"] == r.data["data"]["punch"]["id"]

    freezer.move_to("2026-10-05 14:10:00+00:00")
    r = c.post("/api/v1/me/attendance/check-out/", {"device_id": "phone-1", **INSIDE}, format="json")
    assert r.status_code == 200, r.data
    assert r.data["data"]["today"]["checked_out"]


@pytest.mark.parametrize("payload,reason", [
    ({"device_id": "phone-1", **OUTSIDE}, "OUTSIDE_GEOFENCE"),
    ({"device_id": "phone-1", **INSIDE, "is_mock_location": True}, "MOCK_LOCATION"),
    ({"device_id": "phone-1", **INSIDE, "accuracy": 500}, "LOW_ACCURACY"),
    ({"device_id": "unknown-phone", **INSIDE}, "DEVICE_NOT_REGISTERED"),
    ({"device_id": "phone-1"}, "LOCATION_REQUIRED"),
])
def test_rejected_punches_are_logged(employee, approved_device, payload, reason):
    r = client_for(employee).post("/api/v1/me/attendance/check-in/", payload, format="json")
    assert r.status_code == 400
    assert r.data["error"]["code"] == reason
    punch = MobilePunch.objects.get(employee=employee)
    assert punch.result == "REJECTED" and punch.rejection_reason == reason


def test_pending_device_cannot_punch(employee):
    MobileDevice.objects.create(user=employee.user, device_id="p", platform="IOS", status="PENDING")
    r = client_for(employee).post("/api/v1/me/attendance/check-in/", {"device_id": "p", **INSIDE}, format="json")
    assert r.data["error"]["code"] == "DEVICE_NOT_APPROVED"


def test_wifi_bssid_counts_as_on_site(employee, approved_device, hq):
    hq.wifi_bssids = ["AA:BB:CC:DD:EE:FF"]
    hq.save()
    r = client_for(employee).post("/api/v1/me/attendance/check-in/", {
        "device_id": "phone-1", "wifi_bssid": "aa:bb:cc:dd:ee:ff",
    }, format="json")
    assert r.status_code == 200, r.data


def test_remote_employee_can_punch_anywhere(employee, approved_device):
    employee.remote_punch_allowed = True
    employee.save()
    r = client_for(employee).post("/api/v1/me/attendance/check-in/", {"device_id": "phone-1", **OUTSIDE}, format="json")
    assert r.status_code == 200


def test_checkout_without_checkin_rejected(employee, approved_device):
    r = client_for(employee).post("/api/v1/me/attendance/check-out/", {"device_id": "phone-1", **INSIDE}, format="json")
    assert r.data["error"]["code"] == "NO_CHECK_IN"


def test_self_service_endpoints(employee, approved_device, annual):
    c = client_for(employee)
    for url in ["/api/v1/me/", "/api/v1/me/home/", "/api/v1/me/attendance/", "/api/v1/me/attendance/today/",
                "/api/v1/me/attendance/summary/", "/api/v1/me/work-locations/", "/api/v1/me/leave-balances/",
                "/api/v1/me/leaves/", "/api/v1/me/requests/", "/api/v1/me/payslips/", "/api/v1/me/documents/",
                "/api/v1/me/assets/", "/api/v1/me/holidays/", "/api/v1/me/reviews/", "/api/v1/me/devices/",
                "/api/v1/me/loans/", "/api/v1/me/approvals/", "/api/v1/notifications/",
                "/api/v1/notifications/unread-count/", "/api/v1/notifications/announcements/",
                "/api/v1/leaves/types/", "/api/v1/requests/types/", "/api/v1/health/"]:
        r = c.get(url)
        assert r.status_code == 200, (url, r.status_code, getattr(r, "data", None))
    home = c.get("/api/v1/me/home/").data["data"]
    assert home["today"]["can_check_in"] is True
    assert len(home["leave_balances"]) == 0 or home["leave_balances"][0]["leave_type_name"] == "Annual"
    balances = c.get("/api/v1/me/leave-balances/").data["data"]
    assert balances[0]["total_remaining"] == "21.0"
    locations = c.get("/api/v1/me/work-locations/").data["data"]["locations"]
    assert locations[0]["name"] == "HQ" and locations[0]["radius_meters"] == 150


def test_self_profile_update_limited(employee):
    c = client_for(employee)
    r = c.patch("/api/v1/me/", {"phone_number": "01000000000", "base_salary": 999999}, format="json")
    assert r.status_code == 200
    employee.refresh_from_db()
    assert employee.phone_number == "01000000000"
    assert employee.base_salary == 9000


def test_manager_team_and_approvals(manager, employee):
    c = client_for(manager)
    r = c.get("/api/v1/me/team/")
    assert r.status_code == 200
    codes = [row["employee_code"] for row in r.data["data"]["employees"]]
    assert codes == [employee.code]
    assert client_for(employee).get("/api/v1/me/team/").status_code == 403
