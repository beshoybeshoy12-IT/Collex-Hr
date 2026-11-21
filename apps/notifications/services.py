"""Single entry point for notifying users (in-app + push)."""

import logging

from django.contrib.auth import get_user_model
from django.db import transaction

from apps.core.permissions import HR_ROLES

from .models import Notification

logger = logging.getLogger(__name__)

Category = Notification.Category


def notify(users, title, message, *, category=Category.SYSTEM, link=None, data=None, push=True):
    """
    Create a Notification for each user and (after commit) push it to their phones.

    `users` may be a User, an iterable of Users, or a queryset.
    Returns the created notifications.
    """
    User = get_user_model()
    if isinstance(users, User):
        users = [users]
    users = [u for u in users if u is not None and u.is_active]
    if not users:
        return []

    from apps.core.access import has_web_access

    data = {k: str(v) for k, v in (data or {}).items()}
    data.setdefault("category", category)
    notifications = Notification.objects.bulk_create(
        [
            # `link` is a web dashboard page: only for users who have the web
            Notification(user=u, title=title, message=message, category=category,
                         link=link if has_web_access(u) else None, data=data)
            for u in users
        ]
    )

    if push:
        ids = [str(n.id) for n in notifications]

        def _send():
            from apps.core.tasks import dispatch

            from .tasks import send_push_notifications

            try:
                dispatch(send_push_notifications, ids)
            except Exception:
                logger.exception("Could not dispatch push notifications")

        transaction.on_commit(_send)

    return notifications


def hr_users(perm=None):
    """Active back-office users, optionally only those holding permission `perm`."""
    from apps.core.access import can

    User = get_user_model()
    users = User.objects.filter(role__in=HR_ROLES, is_active=True).select_related("access_role")
    return [u for u in users if perm is None or can(u, perm)]


def notify_hr(title, message, perm=None, **kwargs):
    return notify(hr_users(perm), title, message, **kwargs)


def approvers_for(employee):
    """
    Who is asked first to approve something for `employee`: the first in their
    approval chain (direct manager, else the head of their unit or the nearest
    head above). Never the employee themself; empty = HR decides.
    """
    from apps.employees.hierarchy import approval_chain
    from apps.leaves.acting import acting_user_of

    first = approval_chain(employee)[:1]
    # on leave? their acting employee is asked too
    acting = acting_user_of(first[0]) if first else None
    return first + [acting] if acting is not None and acting.pk != employee.user_id else first
