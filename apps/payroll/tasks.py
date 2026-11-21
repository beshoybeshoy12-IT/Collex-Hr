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

    from apps.core.exceptions import PayrollCalculationError

    from .services import PayrollService

    now = timezone.localdate()
    year = year or now.year
    month = month or now.month

    try:
        payroll_run = PayrollService().generate_monthly_payroll(year, month)
    except PayrollCalculationError as exc:
        # e.g. the run already exists — retrying would not help
        logger.warning("Payroll not generated: %s", exc.detail)
        return {"skipped": str(exc.detail)}
    except Exception as exc:
        logger.error("Payroll generation failed: %s", str(exc), exc_info=True)
        raise self.retry(exc=exc)
    logger.info("Payroll generated: %s", payroll_run)
    return {
        "payroll_id": str(payroll_run.id),
        "status": payroll_run.status,
        "employee_count": payroll_run.employee_count,
        "total_net": str(payroll_run.total_net),
    }
