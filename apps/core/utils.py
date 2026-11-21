"""Small shared helpers."""

import math
from datetime import date, datetime, timedelta

from django.utils import timezone

EARTH_RADIUS_M = 6_371_000


def haversine_m(lat1, lng1, lat2, lng2):
    """Great-circle distance between two WGS84 points, in metres."""
    lat1, lng1, lat2, lng2 = map(math.radians, (float(lat1), float(lng1), float(lat2), float(lng2)))
    dlat = lat2 - lat1
    dlng = lng2 - lng1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlng / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def to_local(dt: datetime) -> datetime:
    """Convert an aware datetime to the project timezone (TIME_ZONE)."""
    if timezone.is_naive(dt):
        return timezone.make_aware(dt)
    return timezone.localtime(dt)


def local_today() -> date:
    return timezone.localdate()


def aware(d: date, t) -> datetime:
    """Combine a date and a time into an aware datetime in the project timezone."""
    return timezone.make_aware(datetime.combine(d, t))


def daterange(start: date, end: date):
    """Yield every date from start to end inclusive."""
    for n in range((end - start).days + 1):
        yield start + timedelta(days=n)


def month_bounds(year: int, month: int):
    """First and last date of a month."""
    first = date(year, month, 1)
    nxt = date(year + (month == 12), month % 12 + 1, 1)
    return first, nxt - timedelta(days=1)


_time_format_cache = {"value": None, "at": 0.0}


def time_format() -> str:
    """The company's clock: "24h" or "12h" (SystemSettings, cached for a few seconds)."""
    import time as _time

    from apps.core.models import SystemSettings

    now = _time.monotonic()
    if _time_format_cache["value"] is None or now - _time_format_cache["at"] > 10:
        _time_format_cache["value"] = SystemSettings.load().time_format
        _time_format_cache["at"] = now
    return _time_format_cache["value"]


def format_time(value, lang="ar", clock=None) -> str:
    """A time (or the time of a datetime) on the company's clock: 14:30, or 2:30 م / 2:30 PM."""
    if value is None:
        return ""
    if isinstance(value, datetime) and timezone.is_aware(value):
        value = timezone.localtime(value)
    if (clock or time_format()) == "12h":
        pm = value.hour >= 12
        suffix = ("م" if pm else "ص") if lang == "ar" else ("PM" if pm else "AM")
        return f"{value.hour % 12 or 12}:{value.minute:02d} {suffix}"
    return f"{value.hour:02d}:{value.minute:02d}"


def company_name(lang="ar") -> str:
    """The organization's name for a document in `lang` (the other language, then the default, if empty)."""
    from django.conf import settings as conf

    from .models import SystemSettings

    s = SystemSettings.load()
    first, second = (s.company_name_ar, s.company_name_en) if lang == "ar" else (s.company_name_en, s.company_name_ar)
    return first or second or conf.COMPANY_DISPLAY_NAME


def company_logo_path() -> str | None:
    """Path of the uploaded logo file, or None."""
    from .models import SystemSettings

    logo = SystemSettings.load().logo
    try:
        return logo.path if logo else None
    except (ValueError, NotImplementedError):
        return None
