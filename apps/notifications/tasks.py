"""Celery tasks for notifications."""

import logging

from celery import shared_task
from django.utils import timezone

logger = logging.getLogger(__name__)


@shared_task(name="apps.notifications.tasks.send_push_notifications", ignore_result=True)
def send_push_notifications(notification_ids):
    from . import push
    from .models import Notification

    if not push.is_configured():
        return 0
    sent = 0
    for n in Notification.objects.filter(id__in=notification_ids, push_sent=False):
        data = dict(n.data or {})
        data["notification_id"] = str(n.id)
        if push.push_to_user(n.user_id, n.title, n.message, data):
            n.push_sent = True
            n.save(update_fields=["push_sent", "updated_at"])
            sent += 1
    return sent


@shared_task(name="apps.notifications.tasks.publish_due_announcements", ignore_result=True)
def publish_due_announcements():
    """Notify recipients of announcements whose publish time has arrived."""
    from .announcements import notify_announcement
    from .models import Announcement

    count = 0
    for ann in Announcement.objects.filter(notified=False, publish_at__lte=timezone.now()):
        notify_announcement(ann)
        count += 1
    return count
