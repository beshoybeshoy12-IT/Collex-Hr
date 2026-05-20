"""
Celery tasks for the Attendance module.
"""

import logging
from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(bind=True, name="apps.attendance.tasks.sync_biometric_devices", max_retries=3, default_retry_delay=60, acks_late=True)
def sync_biometric_devices(self):
    """Sync raw attendance logs from biometric devices (runs every 5 min)."""
    from .services import AttendanceService
    try:
        service = AttendanceService()
        stats = service.process_raw_logs(batch_size=500)
        logger.info("Biometric sync complete: %s", stats)
        return stats
    except Exception as exc:
        logger.error("Biometric sync failed: %s", str(exc), exc_info=True)
        raise self.retry(exc=exc)


@shared_task(name="apps.attendance.tasks.mark_absent_employees", acks_late=True)
def mark_absent_employees():
    """Mark employees without attendance as ABSENT (runs daily 8PM)."""
    from .services import AttendanceService
    service = AttendanceService()
    count = service.mark_absent_employees()
    return {"absent_count": count}


@shared_task(name="apps.attendance.tasks.generate_daily_attendance_summary", acks_late=True)
def generate_daily_attendance_summary():
    """Generate daily attendance summary (runs nightly 11PM)."""
    from django.utils import timezone
    from .models import AttendanceRecord
    today = timezone.now().date()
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
