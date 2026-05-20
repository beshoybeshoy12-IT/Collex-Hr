# Config package - Celery app is auto-loaded via celery_app.py
from .celery_app import app as celery_app

__all__ = ("celery_app",)
