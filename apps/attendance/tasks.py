"""
Celery tasks for the Attendance module.
"""

import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(bind=True, name="apps.attendance.tasks.sync_biometric_devices", max_retries=3, default_retry_delay=60, acks_late=True)
def sync_biometric_devices(self):
    """Pull logs from every active biometric device and process them."""
    from .services import BiometricService

    try:
        result = BiometricService().sync_all_devices()
        logger.info("Biometric sync complete: %s", result)
        return result
    except Exception as exc:
        logger.error("Biometric sync failed: %s", str(exc), exc_info=True)
        raise self.retry(exc=exc)


@shared_task(name="apps.attendance.tasks.process_raw_logs", acks_late=True)
def process_raw_logs():
    from .services import AttendanceService

    return AttendanceService().process_raw_logs(batch_size=2000)


@shared_task(name="apps.attendance.tasks.mark_absent_employees", acks_late=True)
def mark_absent_employees(date=None):
    """Close yesterday's attendance (absent / leave / holiday / missing check-out)."""
    from datetime import date as date_cls

    from .services import AttendanceService

    day = date_cls.fromisoformat(date) if date else None
    return AttendanceService().mark_absent_employees(day)


@shared_task(name="apps.attendance.tasks.remind_missing_check_in", acks_late=True)
def remind_missing_check_in():
    """
    Push a reminder to employees who have not checked in 30+ minutes after
    their shift started on a working day (and are not on leave).
    """
    from datetime import timedelta

    from django.utils import timezone

    from apps.core.utils import local_today
    from apps.employees.models import Employee
    from apps.notifications.services import Category, notify

    from .calendar import WorkCalendar, approved_leave_on, approved_mission_on
    from .models import AttendanceRecord
    from .services import AttendanceService

    today = local_today()
    now = timezone.now()
    service = AttendanceService()
    cal = WorkCalendar(today, today)
    checked_in = set(
        AttendanceRecord.objects.filter(date=today, first_check_in__isnull=False).values_list("employee_id", flat=True)
    )
    from apps.employees.actions import suspended_employee_ids

    suspended = suspended_employee_ids(today)
    reminded = 0
    for emp in Employee.objects.filter(
        is_active=True, attendance_exempt=False, employment_status__in=["ACTIVE", "PROBATION"]
    ).select_related("shift", "user"):
        if emp.id in checked_in or emp.id in suspended or not cal.is_working_day(emp, today):
            continue
        start, _ = service.shift_window(emp, today)
        if not (start + timedelta(minutes=30) <= now < start + timedelta(minutes=45)):
            continue  # task runs every 15 min → each employee is reminded once
        if approved_leave_on(emp, today) or approved_mission_on(emp, today):
            continue
        notify(
            emp.user,
            "Don't forget to check in",
            "Your shift has started and you have not checked in yet.",
            category=Category.ATTENDANCE,
            data={"type": "check_in_reminder"},
        )
        reminded += 1
    return {"reminded": reminded}


@shared_task(name="apps.attendance.tasks.generate_daily_attendance_summary", acks_late=True)
def generate_daily_attendance_summary():
    """Generate daily attendance summary (runs nightly 11PM)."""
    from apps.core.utils import local_today

    from .models import AttendanceRecord

    today = local_today()
    records = AttendanceRecord.objects.filter(date=today)
    summary = {
        "date": str(today),
        "present": records.filter(status="PRESENT").count(),
        "late": records.filter(status="LATE").count(),
        "absent": records.filter(status="ABSENT").count(),
        "on_leave": records.filter(status="ON_LEAVE").count(),
    }
    logger.info("Daily summary %s: %s", today, summary)
    return summary
