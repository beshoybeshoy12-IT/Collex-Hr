"""Announcement audience resolution + delivery."""

from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone

from .models import Announcement, Notification
from .services import notify


def visible_announcements(user):
    """Published, unexpired announcements targeted at `user`."""
    now = timezone.now()
    qs = Announcement.objects.filter(publish_at__lte=now).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=now)
    )
    profile = getattr(user, "employee_profile", None)
    audience = Q(audience=Announcement.Audience.ALL)
    if profile is not None:
        audience |= Q(audience=Announcement.Audience.DEPARTMENTS, departments=profile.department_id)
    from apps.core.access import can

    if can(user, "organization.announcements.publish"):
        return qs.distinct()
    return qs.filter(audience).distinct()


def recipients(announcement):
    """
    The employees it's addressed to (a chosen unit takes in everything under
    it), plus — with `notify_web` — everyone who uses the web dashboard.
    """
    from apps.core.access import web_users_q
    from apps.employees.hierarchy import subtree_ids

    User = get_user_model()
    audience = Q(employee_profile__isnull=False, employee_profile__is_active=True)
    if announcement.audience == Announcement.Audience.DEPARTMENTS:
        units = subtree_ids(announcement.departments.values_list("id", flat=True))
        audience &= Q(employee_profile__department__in=units)
    if announcement.notify_web:
        audience |= web_users_q()
    return User.objects.filter(is_active=True).filter(audience).distinct()


def notify_announcement(announcement):
    notify(
        list(recipients(announcement)),
        announcement.title,
        announcement.body[:200],
        category=Notification.Category.ANNOUNCEMENT,
        link="/dashboard/organization?tab=announcements",
        data={"type": "announcement", "id": announcement.id},
        push=announcement.send_push,
    )
    announcement.notified = True
    announcement.save(update_fields=["notified", "updated_at"])
