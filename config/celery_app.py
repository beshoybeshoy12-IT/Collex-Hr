"""
Celery Configuration for HRMS.

Handles:
- Monthly payroll generation (heavy computation)
- Biometric device data syncing (scheduled)
- Email notifications (async)
"""

import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")

app = Celery("hrms")

# Load config from Django settings, namespace='CELERY'
# All celery-related settings keys should have a `CELERY_` prefix.
app.config_from_object("django.conf:settings", namespace="CELERY")

# Auto-discover tasks in all installed apps
app.autodiscover_tasks()

# ─── Periodic Task Schedule (Celery Beat) ──────────────────────────────────────
app.conf.beat_schedule = {
    # 1. Sync Biometric Devices Every 24 Hours at 11:30 PM
    'sync-zkteco-daily': {
        'task': 'apps.attendance.tasks.sync_biometric_devices',
        'schedule': crontab(hour=23, minute=30),
        'options': {"queue": "biometric"},
    },
    
    # 2. Auto-mark absentees & generate daily summaries at 11:50 PM
    'mark-absent-daily': {
        'task': 'apps.attendance.tasks.mark_absent_employees',
        'schedule': crontab(hour=23, minute=50),
        'options': {"queue": "attendance"},
    },
    
    # 3. Process Payroll on the 28th of every month at 2:00 AM 
    'generate-monthly-payroll': {
        'task': 'apps.payroll.tasks.generate_monthly_payroll',
        'schedule': crontab(day_of_month='28', hour=2, minute=0),
        'options': {"queue": "payroll"},
    },
}

# ─── Task Routing ──────────────────────────────────────────────────────────────
app.conf.task_routes = {
    "apps.payroll.tasks.*": {"queue": "payroll"},
    "apps.attendance.tasks.sync_*": {"queue": "biometric"},
    "apps.attendance.tasks.*": {"queue": "attendance"},
    "apps.notifications.tasks.*": {"queue": "notifications"},
}


@app.task(bind=True, ignore_result=True)
def debug_task(self):
    """Debug task for verifying Celery is working."""
    print(f"Request: {self.request!r}")
