"""Celery tasks for the Payroll module."""
import logging
from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    name="apps.payroll.tasks.generate_monthly_payroll",
    max_retries=2,
    default_retry_delay=300,
    acks_late=True,
    time_limit=1800,
)
def generate_monthly_payroll(self, year=None, month=None):
    """Generate monthly payroll (runs on 28th at 2AM via Celery Beat)."""
    from django.utils import timezone
    from .services import PayrollService

    now = timezone.now()
    year = year or now.year
    month = month or now.month

    try:
        service = PayrollService()
        payroll_run = service.generate_monthly_payroll(year, month)
        logger.info("Payroll generated: %s", payroll_run)
        return {
            "payroll_id": str(payroll_run.id),
            "status": payroll_run.status,
            "employee_count": payroll_run.employee_count,
            "total_net": str(payroll_run.total_net),
        }
    except Exception as exc:
        logger.error("Payroll generation failed: %s", str(exc), exc_info=True)
        raise self.retry(exc=exc)
