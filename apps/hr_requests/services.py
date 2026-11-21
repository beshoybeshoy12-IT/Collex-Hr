"""
Request workflow + side effects on approval.

Routing:
  * PERMISSION / MISSION / WORK_FROM_HOME → direct manager approves (final);
    HR may also approve. Without a manager → HR.
  * SALARY_ADVANCE / certificates → HR only.
  * ATTENDANCE_CORRECTION / OTHER → manager, then HR.

Effects when APPROVED:
  * PERMISSION            → minutes excused from late/early on that day
  * MISSION               → days count as ON_MISSION (not absent)
  * WORK_FROM_HOME        → mobile punches allowed off-site that day
  * ATTENDANCE_CORRECTION → attendance record corrected
  * SALARY_ADVANCE        → loan with monthly payroll installments
  * SALARY_INCREASE       → new basic salary from the effective date (final approval needs payroll.manage)
  * certificates          → PDF generated and attached as result_file

HR (`requests.approve`) can also file a request for an employee — optionally
approved in the same step — and edit one until it is finally approved.
"""
from decimal import Decimal

import logging
from datetime import datetime

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.core.exceptions import WorkflowError
from apps.core.permissions import can, can_decide_as_manager
from apps.core.utils import aware, local_today
from apps.notifications.services import Category, approvers_for, notify, notify_hr

from .models import EmployeeRequest

logger = logging.getLogger(__name__)

RT = EmployeeRequest.RequestType
Status = EmployeeRequest.Status

POLICY = getattr(settings, "REQUEST_POLICIES", {})


def permission_minutes_used(employee, year, month, exclude=None):
    qs = EmployeeRequest.objects.filter(
        employee=employee,
        request_type=RT.PERMISSION,
        status__in=[Status.PENDING, Status.MANAGER_APPROVED, Status.APPROVED],
        start_date__year=year,
        start_date__month=month,
    )
    if exclude is not None:
        qs = qs.exclude(pk=exclude.pk)
    return qs.aggregate(total=Sum("duration_minutes"))["total"] or 0, qs.count()


def excused_minutes_for(employee, day):
    """Approved permission minutes for an attendance day."""
    return (
        EmployeeRequest.objects.filter(
            employee=employee, request_type=RT.PERMISSION, status=Status.APPROVED, start_date=day
        ).aggregate(total=Sum("duration_minutes"))["total"]
        or 0
    )


def wfh_approved(employee, day):
    return EmployeeRequest.objects.filter(
        employee=employee, request_type=RT.WORK_FROM_HOME, status=Status.APPROVED,
        start_date__lte=day, end_date__gte=day,
    ).exists()


def _label(req):
    return req.get_request_type_display().split(" (")[0]


def _data(req, **extra):
    return {"type": "hr_request", "id": req.id, "request_type": req.request_type, "status": req.status, **extra}


@transaction.atomic
def submit(req: EmployeeRequest):
    employee = req.employee
    title = f"New request: {_label(req)}"
    msg = f"{employee.full_name} submitted a {_label(req).lower()} request."
    data = _data(req, action="approve")
    approvers = [] if req.request_type in EmployeeRequest.HR_ONLY else approvers_for(employee)
    if approvers:
        notify(approvers, title, msg, category=Category.REQUEST, link="/dashboard/requests", data=data)
    else:
        notify_hr(title, msg, perm="requests.all.approve", category=Category.REQUEST, link="/dashboard/requests", data=data)


def _assert_can_review(req, user):
    if req.employee.user_id == user.id and user.role != "SUPER_ADMIN":
        raise WorkflowError("You cannot review your own request.")
    if can(user, "requests.all.approve"):
        if req.request_type == RT.SALARY_INCREASE and not can(user, "payroll.elements.manage"):
            raise WorkflowError("Salary increases are approved by someone with payroll management permission.")
        return
    if req.request_type in EmployeeRequest.HR_ONLY:
        raise WorkflowError("This request type is approved by HR only.")
    if not can_decide_as_manager(user, req.employee, req.created_at):
        raise WorkflowError("You are not this employee's manager.")


@transaction.atomic
def approve(req: EmployeeRequest, user, remarks=""):
    req = EmployeeRequest.objects.select_for_update().select_related("employee__user").get(pk=req.pk)
    if req.status not in (Status.PENDING, Status.MANAGER_APPROVED):
        raise WorkflowError("Request is not in a state that can be approved.")
    _assert_can_review(req, user)

    final = can(user, "requests.all.approve") or req.request_type in EmployeeRequest.MANAGER_FINAL
    if not final:
        if req.status == Status.MANAGER_APPROVED:
            raise WorkflowError("Already approved by a manager; waiting for HR.")
        req.status = Status.MANAGER_APPROVED
        req.manager_approved_by = user
        req.manager_approved_at = timezone.now()
        req.review_remarks = remarks or "Manager approved"
        req.save()
        notify(req.employee.user, f"{_label(req)} approved by manager",
               "Your request was approved by your manager and is waiting for HR.",
               category=Category.REQUEST, data=_data(req))
        notify_hr(f"{_label(req)} awaiting HR approval", f"{req.employee.full_name}'s request needs HR approval.",
                  perm="requests.all.approve", category=Category.REQUEST, link="/dashboard/requests", data=_data(req, action="approve"))
        return req

    if not can(user, "requests.all.approve"):
        req.manager_approved_by = user
        req.manager_approved_at = timezone.now()
    req.status = Status.APPROVED
    req.reviewed_by = user
    req.review_date = timezone.now()
    req.review_remarks = remarks or "Approved"
    req.save()
    apply_effects(req, user)
    notify(req.employee.user, f"{_label(req)} approved ✅", "Your request has been approved.",
           category=Category.REQUEST, data=_data(req))
    return req


EDITABLE = (Status.PENDING, Status.MANAGER_APPROVED)


@transaction.atomic
def update(req: EmployeeRequest, data: dict, user):
    """HR edit of a request before final approval. Validation is in the serializer."""
    req = EmployeeRequest.objects.select_for_update().select_related("employee__user").get(pk=req.pk)
    if req.status not in EDITABLE:
        raise WorkflowError("Only pending requests can be edited.")
    for field, value in data.items():
        setattr(req, field, value)
    req.updated_by = user
    req.save()
    if req.employee.user_id != user.id:
        notify(req.employee.user, f"{_label(req)} updated", "HR updated the details of your request.",
               category=Category.REQUEST, data=_data(req))
    return req


@transaction.atomic
def reject(req: EmployeeRequest, user, remarks=""):
    req = EmployeeRequest.objects.select_for_update().select_related("employee__user").get(pk=req.pk)
    if req.status not in (Status.PENDING, Status.MANAGER_APPROVED):
        raise WorkflowError("Only pending requests can be rejected.")
    _assert_can_review(req, user)
    req.status = Status.REJECTED
    req.reviewed_by = user
    req.review_date = timezone.now()
    req.review_remarks = remarks or "Rejected"
    req.save()
    notify(req.employee.user, f"{_label(req)} rejected", f"Your request was rejected. {remarks}".strip(),
           category=Category.REQUEST, data=_data(req))
    return req


@transaction.atomic
def cancel(req: EmployeeRequest, user):
    req = EmployeeRequest.objects.select_for_update().get(pk=req.pk)
    if req.employee.user_id != user.id and not can(user, "requests.all.approve"):
        raise WorkflowError("You can only cancel your own requests.")
    if req.status not in (Status.PENDING, Status.MANAGER_APPROVED):
        raise WorkflowError("Only pending requests can be cancelled.")
    req.status = Status.CANCELLED
    req.cancelled_at = timezone.now()
    req.save()
    return req


# ─── Effects ──────────────────────────────────────────────────────────────────


def apply_effects(req, user):
    handler = {
        RT.PERMISSION: _apply_permission,
        RT.MISSION: _apply_mission,
        RT.ATTENDANCE_CORRECTION: _apply_correction,
        RT.SALARY_ADVANCE: _apply_advance,
        RT.SALARY_INCREASE: _apply_increase,
        RT.SALARY_CERTIFICATE: _apply_letter,
        RT.EXPERIENCE_LETTER: _apply_letter,
    }.get(req.request_type)
    if handler is not None:
        handler(req, user)


def _recalculate_day(employee, day):
    from apps.attendance.models import AttendanceRecord
    from apps.attendance.services import AttendanceService

    record = AttendanceRecord.objects.filter(employee=employee, date=day).first()
    if record is not None:
        AttendanceService().recalculate(record)


def _apply_permission(req, user):
    _recalculate_day(req.employee, req.start_date)


def _apply_mission(req, user):
    from apps.attendance.models import AttendanceRecord

    end = req.end_date or req.start_date
    AttendanceRecord.objects.filter(
        employee=req.employee, date__range=(req.start_date, min(end, local_today())),
        first_check_in__isnull=True,
    ).update(status=AttendanceRecord.Status.ON_MISSION, remarks="Approved mission", updated_at=timezone.now())


def _apply_correction(req, user):
    from apps.attendance.calendar import shift_for
    from apps.attendance.models import AttendanceRecord
    from apps.attendance.services import AttendanceService

    record, _ = AttendanceRecord.objects.get_or_create(
        employee=req.employee, date=req.start_date, defaults={"shift": shift_for(req.employee, req.start_date)}
    )
    AttendanceService().manual_adjust(
        record,
        check_in=req.corrected_check_in,
        check_out=req.corrected_check_out,
        remarks=f"Corrected by approved request ({req.reason[:80]})",
        user=user,
        source=AttendanceRecord.Source.CORRECTION,
    )


def _apply_advance(req, user):
    from apps.payroll.services import create_loan

    create_loan(req.employee, req.amount, req.installments, request=req,
                notes=f"From request {req.id}: {req.reason[:200]}")


def sees_salary(user, req) -> bool:
    """Salary figures on a request: the employee, their manager (team scope) and payroll/sensitive-data holders."""
    from apps.core.access import can_any

    if req.employee.user_id == user.id or user.role == "DEPT_MANAGER":
        return True
    return can_any(user, "employees.sensitive.view", "payroll.runs.view", "payroll.payslips.view", "payroll.elements.manage")


def current_base_salary(employee):
    from apps.payroll.models import EmployeeSalary

    current = EmployeeSalary.objects.filter(employee=employee, is_current=True).first()
    return Decimal(current.base_salary if current else employee.base_salary or 0)


def _apply_increase(req, user):
    """
    Raise the basic salary by `amount` from `start_date`. Payroll picks the
    salary assignment in force for each month, so a future date applies from
    that month on.
    """
    from apps.payroll.models import EmployeeSalary

    employee = req.employee
    current = EmployeeSalary.objects.select_for_update().filter(employee=employee, is_current=True).first()
    old = current_base_salary(employee)
    new = old + req.amount
    if current is not None:
        if current.effective_from >= req.start_date:
            current.base_salary = new
            current.save(update_fields=["base_salary", "updated_at"])
        else:
            current.is_current = False
            current.effective_to = req.start_date
            current.save(update_fields=["is_current", "effective_to", "updated_at"])
            EmployeeSalary.objects.create(
                employee=employee, salary_structure=current.salary_structure, base_salary=new,
                effective_from=req.start_date, is_current=True, created_by=user,
            )
    employee.base_salary = new
    employee.save(update_fields=["base_salary", "updated_at"])
    req.review_remarks = f"{req.review_remarks} · {old:.2f} → {new:.2f} ({req.start_date})"
    req.save(update_fields=["review_remarks", "updated_at"])


def _apply_letter(req, user):
    from apps.payroll import pdf

    if req.request_type == RT.SALARY_CERTIFICATE:
        content = pdf.salary_certificate(req.employee, req.addressed_to)
        name = "salary_certificate"
    else:
        content = pdf.experience_letter(req.employee, req.addressed_to)
        name = "experience_letter"
    req.result_file.save(f"{name}_{req.employee.code}_{local_today()}.pdf", ContentFile(content), save=True)


def permission_window(req):
    """Aware datetimes covered by a permission request."""
    return aware(req.start_date, req.from_time), aware(req.start_date, req.to_time)


def minutes_between(t1, t2):
    d1 = datetime.combine(local_today(), t1)
    d2 = datetime.combine(local_today(), t2)
    return int((d2 - d1).total_seconds() // 60)


def overlapping_dates(employee, start, end, types, exclude=None):
    qs = EmployeeRequest.objects.filter(
        employee=employee, request_type__in=types,
        status__in=[Status.PENDING, Status.MANAGER_APPROVED, Status.APPROVED],
        start_date__lte=end, end_date__gte=start,
    )
    if exclude is not None:
        qs = qs.exclude(pk=exclude.pk)
    return qs.exists()
