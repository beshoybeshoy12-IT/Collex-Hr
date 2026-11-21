"""
Mobile-app check-in / check-out.

A punch is accepted only when ALL of these hold:
  1. the employee is active
  2. the phone is a registered, HR-approved device of this user (device binding)
  3. the OS did not report a mock (fake) GPS location
  4. the employee is inside the geofence of an allowed work site — by GPS
     (with acceptable accuracy) or by being on the site's office Wi-Fi —
     unless the employee is allowed to punch remotely
  5. a selfie is attached, if the company requires one

Every attempt is stored in MobilePunch (accepted or rejected) for audit.
"""

import logging
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import MobileDevice
from apps.core.exceptions import AttendanceValidationError, PunchRejected
from apps.core.utils import haversine_m, local_today

from .models import AttendanceRecord, MobilePunch, WorkLocation
from .services import AttendanceService

logger = logging.getLogger(__name__)

ACTIVE_STATUSES = ("ACTIVE", "PROBATION")


@dataclass
class PunchInput:
    punch_type: str
    device_id: str = ""
    latitude: float | None = None
    longitude: float | None = None
    accuracy: float | None = None
    is_mock_location: bool = False
    wifi_bssid: str = ""
    selfie: object = None
    note: str = ""


def allowed_locations(employee):
    """Sites the employee may punch at (explicit list, else every active site)."""
    explicit = employee.work_locations.filter(is_active=True)
    if explicit.exists():
        return list(explicit)
    return list(WorkLocation.objects.filter(is_active=True))


def match_location(employee, lat, lng, bssid=""):
    """
    Return (location, distance_m) for the site the employee is at, or
    (None, distance_to_nearest) when outside every geofence.
    """
    sites = allowed_locations(employee)
    bssid = (bssid or "").lower()
    if bssid:
        for site in sites:
            if bssid in [b.lower() for b in (site.wifi_bssids or [])]:
                return site, 0.0
    nearest_d = None
    if lat is None or lng is None:
        return None, None
    for site in sites:
        d = haversine_m(lat, lng, site.latitude, site.longitude)
        if d <= site.radius_meters:
            return site, d
        if nearest_d is None or d < nearest_d:
            nearest_d = d
    return None, nearest_d


class MobileAttendanceService:
    def __init__(self):
        self.rules = settings.MOBILE_ATTENDANCE
        self.attendance = AttendanceService()

    def punch(self, user, data: PunchInput) -> MobilePunch:
        employee = user.employee_profile
        now = timezone.now()
        punch = MobilePunch(
            employee=employee,
            punch_type=data.punch_type,
            timestamp=now,
            latitude=round(data.latitude, 6) if data.latitude is not None else None,
            longitude=round(data.longitude, 6) if data.longitude is not None else None,
            accuracy_meters=data.accuracy,
            is_mock_location=data.is_mock_location,
            wifi_bssid=(data.wifi_bssid or "")[:32],
            note=(data.note or "")[:255],
        )
        if data.selfie:
            punch.selfie = data.selfie

        try:
            duplicate = self._recent_duplicate(employee, data.punch_type, now)
            if duplicate is not None:
                return duplicate
            self._validate(user, employee, data, punch)
            with transaction.atomic():
                if data.punch_type == MobilePunch.PunchType.CHECK_IN:
                    record = self.attendance.check_in(
                        employee, now, source=AttendanceRecord.Source.MOBILE, strict=True
                    )
                else:
                    record = self.attendance.check_out(
                        employee, now, source=AttendanceRecord.Source.MOBILE, strict=True
                    )
                punch.result = MobilePunch.Result.ACCEPTED
                punch.attendance = record
                punch.save()
            return punch
        except (PunchRejected, AttendanceValidationError) as exc:
            punch.result = MobilePunch.Result.REJECTED
            punch.rejection_reason = getattr(exc, "reason", None) or str(exc.get_codes()).upper()
            punch.rejection_message = str(exc.detail)[:255]
            punch.attendance = None
            punch.save()
            logger.info("Mobile punch rejected for %s: %s", employee.employee_id, punch.rejection_reason)
            raise

    # ─── checks ───────────────────────────────────────────────────────────

    def _recent_duplicate(self, employee, punch_type, now):
        window = self.rules["DUPLICATE_PUNCH_SECONDS"]
        return (
            MobilePunch.objects.filter(
                employee=employee,
                punch_type=punch_type,
                result=MobilePunch.Result.ACCEPTED,
                timestamp__gte=now - timedelta(seconds=window),
            )
            .order_by("-timestamp")
            .first()
        )

    def _reject(self, reason, message):
        raise PunchRejected(message, code=reason, reason=reason)

    def _validate(self, user, employee, data, punch):
        if not employee.is_active or employee.employment_status not in ACTIVE_STATUSES:
            self._reject("EMPLOYEE_INACTIVE", "Your employment status does not allow attendance punches.")
        from apps.employees.actions import suspension_on

        if suspension_on(employee, local_today()) is not None:
            self._reject("EMPLOYEE_SUSPENDED", "You are suspended from work and can't punch.")

        device = None
        if data.device_id:
            device = MobileDevice.objects.filter(user=user, device_id=data.device_id).first()
            punch.device = device
        if self.rules["REQUIRE_DEVICE_BINDING"]:
            if device is None:
                self._reject("DEVICE_NOT_REGISTERED", "This phone is not registered. Register the device first.")
            if device.status == MobileDevice.Status.BLOCKED:
                self._reject("DEVICE_BLOCKED", "This phone has been blocked by HR.")
            if device.status != MobileDevice.Status.APPROVED:
                self._reject("DEVICE_NOT_APPROVED", "This phone is waiting for HR approval.")
        if device is not None:
            device.last_seen_at = timezone.now()
            device.save(update_fields=["last_seen_at", "updated_at"])

        if data.is_mock_location:
            self._reject("MOCK_LOCATION", "Fake GPS detected. Disable mock-location apps and try again.")

        if self.rules["REQUIRE_SELFIE"] and not data.selfie:
            self._reject("SELFIE_REQUIRED", "A selfie is required to punch.")

        from apps.hr_requests.services import wfh_approved

        if employee.remote_punch_allowed or wfh_approved(employee, local_today()):
            return

        on_wifi = bool(data.wifi_bssid)
        if not on_wifi:
            if data.latitude is None or data.longitude is None:
                self._reject("LOCATION_REQUIRED", "Location is required. Enable GPS and try again.")
            if data.accuracy is not None and data.accuracy > self.rules["MAX_ACCURACY_METERS"]:
                self._reject(
                    "LOW_ACCURACY",
                    f"GPS accuracy is too low ({int(data.accuracy)} m). Move to an open area and retry.",
                )

        site, distance = match_location(employee, data.latitude, data.longitude, data.wifi_bssid)
        punch.distance_meters = distance
        if site is None:
            if not allowed_locations(employee):
                self._reject("NO_WORK_LOCATION", "No work location is configured for you. Contact HR.")
            far = f" You are {int(distance)} m away from the nearest site." if distance is not None else ""
            self._reject("OUTSIDE_GEOFENCE", f"You are not inside the company premises.{far}")
        punch.location = site
