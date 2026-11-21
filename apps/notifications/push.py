"""
Firebase Cloud Messaging (HTTP v1) sender.

Configure with FCM_CREDENTIALS_FILE (service-account JSON) and optionally
FCM_PROJECT_ID in .env. When not configured, push is silently skipped and
only in-app notifications are stored.
"""

import json
import logging
import threading

from django.conf import settings

logger = logging.getLogger(__name__)

SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
_lock = threading.Lock()
_credentials = None


def is_configured():
    return bool(settings.FCM_SETTINGS.get("CREDENTIALS_FILE"))


def _project_id():
    project = settings.FCM_SETTINGS.get("PROJECT_ID")
    if project:
        return project
    with open(settings.FCM_SETTINGS["CREDENTIALS_FILE"], encoding="utf-8") as fh:
        return json.load(fh)["project_id"]


def _access_token():
    global _credentials
    from google.auth.transport.requests import Request
    from google.oauth2 import service_account

    with _lock:
        if _credentials is None:
            _credentials = service_account.Credentials.from_service_account_file(
                settings.FCM_SETTINGS["CREDENTIALS_FILE"], scopes=[SCOPE]
            )
        if not _credentials.valid:
            _credentials.refresh(Request())
        return _credentials.token


def send_to_token(token, title, body, data=None):
    """
    Send one push. Returns "ok", "invalid" (token should be discarded) or "error".
    """
    import requests

    payload = {
        "message": {
            "token": token,
            "notification": {"title": title, "body": body[:1000]},
            # FCM data values must be strings
            "data": {str(k): str(v) for k, v in (data or {}).items()},
            "android": {"priority": "high", "notification": {"sound": "default"}},
            "apns": {"payload": {"aps": {"sound": "default"}}},
        }
    }
    try:
        resp = requests.post(
            f"https://fcm.googleapis.com/v1/projects/{_project_id()}/messages:send",
            headers={"Authorization": f"Bearer {_access_token()}"},
            json=payload,
            timeout=10,
        )
    except Exception:
        logger.exception("FCM request failed")
        return "error"

    if resp.status_code == 200:
        return "ok"
    if resp.status_code in (400, 404) and ("UNREGISTERED" in resp.text or "INVALID_ARGUMENT" in resp.text):
        return "invalid"
    logger.warning("FCM error %s: %s", resp.status_code, resp.text[:300])
    return "error"


def push_to_user(user_id, title, body, data=None):
    """Send to every active device of the user. Returns number of successful sends."""
    if not is_configured():
        return 0
    from apps.accounts.models import MobileDevice

    sent = 0
    devices = MobileDevice.objects.filter(user_id=user_id, is_active=True).exclude(fcm_token="")
    for device in devices:
        result = send_to_token(device.fcm_token, title, body, data)
        if result == "ok":
            sent += 1
        elif result == "invalid":
            device.fcm_token = ""
            device.save(update_fields=["fcm_token", "updated_at"])
    return sent
