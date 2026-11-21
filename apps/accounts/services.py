"""Account services: device binding and password-reset OTP."""

import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from apps.core.utils import company_name

from .models import DeviceCode, MobileDevice, PasswordResetOTP, User

logger = logging.getLogger(__name__)


# ─── Devices ──────────────────────────────────────────────────────────────────


@transaction.atomic
def register_device(user, *, device_id, platform, fcm_token="", **info):
    """
    Create or refresh the user's device record.

    Binding rules (settings.MOBILE_ATTENDANCE):
      * the first device of a user is auto-approved when AUTO_APPROVE_FIRST_DEVICE
      * a device id already APPROVED for another user stays PENDING (shared phone)
      * every other new device waits for HR approval
    """
    from apps.notifications.services import Category, notify_hr

    rules = settings.MOBILE_ATTENDANCE
    device, created = MobileDevice.objects.select_for_update().get_or_create(
        user=user,
        device_id=device_id,
        defaults={"platform": platform},
    )
    device.platform = platform
    for key in ("device_model", "os_version", "app_version"):
        if info.get(key) is not None:
            setattr(device, key, info[key])
    if fcm_token:
        # A push token belongs to exactly one install: detach it from anyone else.
        MobileDevice.objects.filter(fcm_token=fcm_token).exclude(pk=device.pk).update(fcm_token="")
        device.fcm_token = fcm_token
    device.is_active = True
    device.last_seen_at = timezone.now()

    if created:
        shared = (
            MobileDevice.objects.filter(device_id=device_id, status=MobileDevice.Status.APPROVED)
            .exclude(user=user)
            .exists()
        )
        has_approved = MobileDevice.objects.filter(user=user, status=MobileDevice.Status.APPROVED).exists()
        if not rules["REQUIRE_DEVICE_BINDING"]:
            device.status = MobileDevice.Status.APPROVED
        elif not shared and not has_approved and rules["AUTO_APPROVE_FIRST_DEVICE"]:
            device.status = MobileDevice.Status.APPROVED
            device.approved_at = timezone.now()
        else:
            device.status = MobileDevice.Status.PENDING
            reason = " (this phone is already registered to another employee)" if shared else ""
        if device.status == MobileDevice.Status.PENDING and (shared or open_device_code(user) is None):
            notify_hr(
                "New device needs approval",
                f"{user.get_full_name()} registered a new {device.get_platform_display()} device "
                f"{device.device_model}{reason}.",
                perm="users.devices.manage",
                category=Category.DEVICE,
                link="/dashboard/devices",
                data={"type": "device", "id": device.id},
            )

    device.save()
    return device


def set_device_status(device, status, by_user):
    from apps.notifications.services import Category, notify

    device.status = status
    if status == MobileDevice.Status.APPROVED:
        device.approved_by = by_user
        device.approved_at = timezone.now()
    device.save()
    label = "approved" if status == MobileDevice.Status.APPROVED else "blocked"
    notify(
        device.user,
        f"Device {label}",
        f"Your device {device.device_model or device.platform} was {label} by HR.",
        category=Category.DEVICE,
        data={"type": "device", "id": device.id, "status": status},
    )
    return device


def deactivate_device(user, device_id):
    MobileDevice.objects.filter(user=user, device_id=device_id).update(
        is_active=False, fcm_token="", updated_at=timezone.now()
    )


# ─── Password reset OTP ───────────────────────────────────────────────────────


def request_password_reset(email):
    """
    E-mail a one-time code. Always behaves the same whether or not the e-mail
    exists, so the endpoint cannot be used to discover accounts.
    """
    from .identity import find_user

    cfg = settings.PASSWORD_RESET_OTP
    user = find_user(email)
    if user is None or not user.is_active or not user.email:
        return  # no account, or no e-mail to send to (HR then issues a temporary password)
    code = "".join(secrets.choice("0123456789") for _ in range(cfg["LENGTH"]))
    PasswordResetOTP.objects.filter(user=user, used_at__isnull=True).update(used_at=timezone.now())
    PasswordResetOTP.objects.create(
        user=user,
        code_hash=make_password(code),
        expires_at=timezone.now() + timedelta(minutes=cfg["TTL_MINUTES"]),
    )
    try:
        send_mail(
            subject=f"{company_name('en')} — password reset code",
            message=(
                f"Your password reset code is: {code}\n"
                f"It expires in {cfg['TTL_MINUTES']} minutes.\n"
                "If you did not request this, ignore this e-mail."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
        )
    except Exception:
        logger.exception("Failed to send password reset e-mail to %s", user.email)


# ─── Phone binding code ───────────────────────────────────────────────────────


def open_device_code(user):
    """The code still waiting for a phone, if any."""
    cfg = settings.DEVICE_CODE
    return DeviceCode.objects.filter(user=user, used_at__isnull=True, attempts__lt=cfg["MAX_ATTEMPTS"]).first()


@transaction.atomic
def device_code(user, by_user=None, renew=False):
    """The open code of `user`, or a new one (always new with `renew`; the open one then stops working)."""
    cfg = settings.DEVICE_CODE
    current = None if renew else open_device_code(user)
    if current is not None:
        return current
    DeviceCode.objects.filter(user=user, used_at__isnull=True).update(used_at=timezone.now())
    code = "".join(secrets.choice("0123456789") for _ in range(cfg["LENGTH"]))
    return DeviceCode.objects.create(user=user, code=code, created_by=by_user)


@transaction.atomic
def bind_device(user, code, *, device_id, platform, **info):
    """
    The employee enters the code on their phone: that phone is approved, and the
    phone bound before it (if any) is blocked.
    Returns the device, or raises WorkflowError (wrong code / none issued / too many tries).
    """
    from apps.core.exceptions import WorkflowError

    cfg = settings.DEVICE_CODE
    row = DeviceCode.objects.select_for_update().filter(user=user, used_at__isnull=True).first()
    if row is None:
        raise WorkflowError("No phone code was issued for you. Ask HR for one.")
    if row.attempts >= cfg["MAX_ATTEMPTS"]:
        raise WorkflowError("Too many wrong tries. Ask HR for a new code.")
    entered = "".join(ch for ch in str(code or "") if ch.isdigit())
    if not secrets.compare_digest(entered, row.code):
        row.attempts += 1
        row.save(update_fields=["attempts"])
        raise WorkflowError("Wrong code.")
    device = register_device(user, device_id=device_id, platform=platform, **info)
    device.status = MobileDevice.Status.APPROVED
    device.approved_by = row.created_by
    device.approved_at = timezone.now()
    device.save(update_fields=["status", "approved_by", "approved_at"])
    row.used_at = timezone.now()
    row.used_device = device
    row.save(update_fields=["used_at", "used_device"])
    # one phone per employee (unless HR allows several): the phone bound before is blocked
    if not User.objects.filter(pk=user.pk, multi_device=True).exists():  # read fresh: HR may have just changed it
        block_devices(MobileDevice.objects.filter(user=user, status=MobileDevice.Status.APPROVED).exclude(pk=device.pk))
    return device


def block_devices(devices):
    """Block phones: no punches, no pushes (they stay listed, so HR can approve one again)."""
    return devices.update(status=MobileDevice.Status.BLOCKED, fcm_token="", updated_at=timezone.now())


@transaction.atomic
def reset_password_with_otp(email, code, new_password):
    """Returns True on success. Wrong / expired codes return False."""
    from .identity import find_user

    cfg = settings.PASSWORD_RESET_OTP
    user = find_user(email)
    if user is None or not user.is_active:
        return False
    otp = (
        PasswordResetOTP.objects.select_for_update()
        .filter(user=user, used_at__isnull=True, expires_at__gt=timezone.now())
        .first()
    )
    if otp is None or otp.attempts >= cfg["MAX_ATTEMPTS"]:
        return False
    if not check_password(code, otp.code_hash):
        otp.attempts += 1
        otp.save(update_fields=["attempts"])
        return False
    otp.used_at = timezone.now()
    otp.save(update_fields=["used_at"])
    user.set_password(new_password)
    user.must_change_password = False
    user.save(update_fields=["password", "must_change_password"])
    blacklist_all_tokens(user)
    return True


def blacklist_all_tokens(user):
    """Log the user out everywhere (after a password change/reset)."""
    from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)
