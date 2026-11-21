"""
Celery Configuration for HRMS.

Handles:
- Monthly payroll generation (heavy computation)
- Biometric device data syncing (scheduled)
- Attendance day closing, reminders, document expiry, greetings
- Push notifications (async)

Run with a real broker (CELERY_BROKER_URL=redis://...) plus:
    celery -A config worker -l info -Q celery,payroll,biometric,attendance,notifications
    celery -A config beat -l info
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
    # Pull punches from biometric devices every 15 minutes
    "sync-biometric-devices": {
        "task": "apps.attendance.tasks.sync_biometric_devices",
        "schedule": crontab(minute="*/15"),
        "options": {"queue": "biometric"},
    },
    # Close yesterday: absent / leave / holiday / missing check-out (after night shifts end)
    "close-attendance-day": {
        "task": "apps.attendance.tasks.mark_absent_employees",
        "schedule": crontab(hour=9, minute=0),
        "options": {"queue": "attendance"},
    },
    # "You haven't checked in" push reminders
    "remind-missing-check-in": {
        "task": "apps.attendance.tasks.remind_missing_check_in",
        "schedule": crontab(minute="*/15"),
        "options": {"queue": "attendance"},
    },
    # Process Payroll on the 28th of every month at 2:00 AM
    "generate-monthly-payroll": {
        "task": "apps.payroll.tasks.generate_monthly_payroll",
        "schedule": crontab(day_of_month="28", hour=2, minute=0),
        "options": {"queue": "payroll"},
    },
    "publish-scheduled-announcements": {
        "task": "apps.notifications.tasks.publish_due_announcements",
        "schedule": crontab(minute="*/5"),
        "options": {"queue": "notifications"},
    },
    "sync-employee-actions": {
        "task": "apps.employees.tasks.sync_employee_actions",
        "schedule": crontab(hour=0, minute=10),
    },
    # requests waiting too long at a manager become decidable by the next head up
    "escalate-pending-approvals": {
        "task": "apps.employees.tasks.escalate_pending_approvals",
        "schedule": crontab(minute="*/30"),
    },
    "notify-expiring-documents": {
        "task": "apps.employees.tasks.notify_expiring_documents",
        "schedule": crontab(hour=8, minute=0),
    },
    "celebration-greetings": {
        "task": "apps.employees.tasks.send_celebration_greetings",
        "schedule": crontab(hour=9, minute=30),
        "options": {"queue": "notifications"},
    },
    "allocate-leave-balances": {
        "task": "apps.leaves.tasks.allocate_new_year_balances",
        "schedule": crontab(month_of_year=1, day_of_month=1, hour=0, minute=30),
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
