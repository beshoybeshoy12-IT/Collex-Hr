"""Helpers for dispatching Celery tasks."""

from django.conf import settings


def broker_is_inprocess():
    return str(getattr(settings, "CELERY_BROKER_URL", "")).startswith("memory")


def dispatch(task, *args, **kwargs):
    """
    Queue a Celery task, or run it inline when no real broker is configured.

    With the in-memory broker nothing would ever consume the queued message,
    so in that case we execute synchronously instead of silently dropping work.
    """
    if broker_is_inprocess():
        return task.apply(args=args, kwargs=kwargs)
    return task.delay(*args, **kwargs)
