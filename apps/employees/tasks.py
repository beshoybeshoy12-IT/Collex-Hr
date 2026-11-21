"""Daily employee-related jobs."""

import logging
from datetime import timedelta

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(name="apps.employees.tasks.notify_expiring_documents", acks_late=True)
def notify_expiring_documents():
    """Warn HR (and the employee) about documents expiring within the warning window."""
    from django.conf import settings

    from apps.core.utils import local_today
    from apps.notifications.services import Category, notify, notify_hr

    from .models import EmployeeDocument

    today = local_today()
    horizon = today + timedelta(days=settings.DOCUMENT_EXPIRY_WARNING_DAYS)
    docs = EmployeeDocument.objects.filter(
        expiry_date__isnull=False,
        expiry_date__lte=horizon,
        expiry_notified_at__isnull=True,
        employee__is_active=True,
    ).select_related("employee__user")
    count = 0
    for doc in docs:
        state = "has expired" if doc.expiry_date < today else f"expires on {doc.expiry_date}"
        notify_hr(
            "Document expiring",
            f"{doc.employee.full_name}'s {doc.get_doc_type_display()} ({doc.title}) {state}.",
            perm="employees.files.edit",
            category=Category.DOCUMENT,
            link="/dashboard/employees",
            data={"type": "document", "id": doc.id},
        )
        if doc.visible_to_employee:
            notify(
                doc.employee.user,
                "Your document is expiring",
                f"Your {doc.get_doc_type_display()} {state}. Please provide a renewed copy to HR.",
                category=Category.DOCUMENT,
                data={"type": "document", "id": doc.id},
            )
        doc.expiry_notified_at = today
        doc.save(update_fields=["expiry_notified_at", "updated_at"])
        count += 1
    return {"notified": count}


@shared_task(name="apps.employees.tasks.send_celebration_greetings", acks_late=True)
def send_celebration_greetings():
    """Push birthday / work-anniversary greetings for today."""
    from apps.notifications.services import Category, notify

    from .models import Employee
    from .views import upcoming_celebrations

    sent = 0
    for item in upcoming_celebrations(Employee.objects.filter(is_active=True), days=0):
        emp = Employee.objects.select_related("user").get(pk=item["employee"])
        if item["type"] == "birthday":
            title, msg = "Happy birthday! 🎂", f"Happy birthday {emp.user.first_name}! Wishing you a wonderful year."
        else:
            title = "Happy work anniversary! 🎉"
            msg = f"Congratulations on {item['years']} year(s) with us, {emp.user.first_name}!"
        notify(emp.user, title, msg, category=Category.CELEBRATION, data={"type": item["type"]})
        sent += 1
    return {"sent": sent}


@shared_task(name="apps.employees.tasks.sync_employee_actions", acks_late=True)
def sync_employee_actions():
    """Start / end suspensions and apply scheduled ends of service (employment status, login)."""
    from .actions import sync_due

    return {"employees": sync_due()}


@shared_task(name="apps.employees.tasks.escalate_pending_approvals", acks_late=True)
def escalate_pending_approvals():
    """Tell the next head up about requests waiting too long at a manager."""
    from .hierarchy import escalate_pending

    return {"escalated": escalate_pending()}
