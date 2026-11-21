"""
Leave workflow.

    PENDING ──manager──▶ MANAGER_APPROVED ──HR──▶ APPROVED
       │                                          ▲
       └───────────────── HR (one step) ──────────┘
    PENDING / MANAGER_APPROVED ──▶ REJECTED (manager or HR) / CANCELLED (employee)
    APPROVED (not started yet) ──▶ CANCELLED (employee or HR) — balance refunded

Leave administrators can also file a request for an employee (optionally
approving it in the same step, e.g. a leave reported by phone) and edit a
request after submission; editing an approved leave moves its balance and
attendance days with it.

Nobody can approve or reject their own request.

Acting employee (القائم بالعمل, apps/leaves/acting.py): when a request names
one, they accept or decline first and only then is it routed to the approvers;
nobody can approve it before they accept. Declined → the employee names another.
"""

from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.attendance.calendar import count_working_days
from apps.core.exceptions import InsufficientLeaveBalance, WorkflowError
from apps.core.permissions import can, can_decide_as_manager
from apps.core.utils import daterange, local_today
from apps.notifications.services import Category, approvers_for, notify, notify_hr

from .models import LeaveBalance, LeaveRequest

Status = LeaveRequest.Status


def requested_days(employee, start, end, is_half_day=False):
    if is_half_day:
        return Decimal("0.5")
    return Decimal(count_working_days(employee, start, end))


def get_balance(employee, leave_type, year, lock=False):
    """Fetch (or initialise from the leave type's yearly allowance) a balance row."""
    qs = LeaveBalance.objects.select_for_update() if lock else LeaveBalance.objects
    balance, created = qs.get_or_create(
        employee=employee,
        leave_type=leave_type,
        year=year,
        defaults={
            "total_allocated": leave_type.max_days_per_year,
            "total_remaining": leave_type.max_days_per_year,
        },
    )
    return balance


def pending_days(employee, leave_type, year, exclude=None):
    qs = LeaveRequest.objects.filter(
        employee=employee,
        leave_type=leave_type,
        start_date__year=year,
        status__in=[Status.PENDING, Status.MANAGER_APPROVED],
    )
    if exclude is not None:
        qs = qs.exclude(pk=exclude.pk)
    return sum((r.total_days for r in qs), Decimal("0"))


def check_balance(employee, leave_type, year, days, exclude=None, credit=Decimal("0")):
    """
    Raise if days exceed the remaining balance (minus other pending requests).
    `credit`: days the request being edited already holds (approved leave).
    """
    if not leave_type.is_paid:
        return  # unpaid leave is not limited by a balance
    balance = get_balance(employee, leave_type, year)
    available = balance.total_remaining + credit - pending_days(employee, leave_type, year, exclude)
    if days > available:
        raise InsufficientLeaveBalance(
            f"Only {available} day(s) of {leave_type.name} available (including pending requests)."
        )


def overlapping(employee, start, end, exclude=None):
    qs = LeaveRequest.objects.filter(
        employee=employee,
        status__in=[Status.PENDING, Status.MANAGER_APPROVED, Status.APPROVED],
        start_date__lte=end,
        end_date__gte=start,
    )
    if exclude is not None:
        qs = qs.exclude(pk=exclude.pk)
    return qs.exists()


def _notify_employee(leave, title, message):
    notify(
        leave.employee.user,
        title,
        message,
        category=Category.LEAVE,
        link="/dashboard/leaves",
        data={"type": "leave_request", "id": leave.id, "status": leave.status},
    )


ACTIVE = (Status.PENDING, Status.MANAGER_APPROVED, Status.APPROVED)
Sub = LeaveRequest.SubstituteStatus


def covering_for(employee, start, end, exclude=None):
    """The requests (still open) in which `employee` covers for someone during these dates."""
    qs = LeaveRequest.objects.filter(
        substitute=employee, status__in=ACTIVE, substitute_status__in=[Sub.PENDING, Sub.ACCEPTED],
        start_date__lte=end, end_date__gte=start,
    ).select_related("employee__user")
    return qs.exclude(pk=exclude.pk) if exclude is not None else qs


def substitute_candidates(employee, admin=False):
    """Who may act for `employee`: colleagues of their unit and their direct manager (HR: anyone)."""
    from django.db.models import Q

    from apps.employees.models import Employee

    qs = Employee.objects.filter(is_active=True, user__is_active=True).exclude(pk=employee.pk).exclude(
        employment_status__in=["TERMINATED", "RESIGNED", "SUSPENDED"])
    if not admin:
        mine = Q(department_id=employee.department_id) if employee.department_id else Q(pk__in=[])
        if employee.reports_to_id:
            mine |= Q(pk=employee.reports_to_id)
        qs = qs.filter(mine)
    return qs.select_related("user", "department", "designation")


def substitute_error(employee, substitute, start, end, exclude=None, admin=False):
    """Why `substitute` can't act for `employee` in these dates; None if they can."""
    if substitute.pk == employee.pk:
        return "You can't be your own acting employee."
    if not substitute_candidates(employee, admin=True).filter(pk=substitute.pk).exists():
        return "This employee can't act for anyone now."
    if not admin and not substitute_candidates(employee).filter(pk=substitute.pk).exists():
        return "Choose a colleague from your unit."
    if overlapping(substitute, start, end):
        return f"{substitute.full_name} has a leave during these dates."
    if covering_for(substitute, start, end, exclude=exclude).exists():
        return f"{substitute.full_name} is already acting for someone else during these dates."
    return None


def _notify_substitute(leave, title, message, action=None):
    if leave.substitute_id:
        data = {"type": "leave_substitute", "id": leave.id}
        if action:
            data["action"] = action
        notify(leave.substitute.user, title, message, category=Category.LEAVE, link="/dashboard/leaves", data=data)


def _ask_substitute(leave):
    _notify_substitute(
        leave, "Can you act for a colleague?",
        f"{leave.employee.full_name} asks you to act for them during their leave "
        f"({leave.start_date} → {leave.end_date}). Accept or decline.",
        action="respond",
    )


@transaction.atomic
def submit(leave: LeaveRequest):
    """Called after a request is created: ask the acting employee first, else route it to the approver."""
    if leave.substitute_id and leave.substitute_status == Sub.PENDING:
        _ask_substitute(leave)
        return
    _route(leave)


def _route(leave: LeaveRequest):
    """Send the request to the right approver."""
    employee = leave.employee
    approvers = approvers_for(employee)
    title = "New leave request"
    msg = (
        f"{employee.full_name} requested {leave.total_days} day(s) of {leave.leave_type.name} "
        f"({leave.start_date} → {leave.end_date})."
    )
    data = {"type": "leave_request", "id": leave.id, "action": "approve"}
    if approvers:
        notify(approvers, title, msg, category=Category.LEAVE, link="/dashboard/leaves", data=data)
    else:
        notify_hr(title, msg, perm="leaves.requests.approve", category=Category.LEAVE, link="/dashboard/leaves", data=data)


def _assert_not_self(leave, user):
    if leave.employee.user_id == user.id and user.role != "SUPER_ADMIN":
        raise WorkflowError("You cannot review your own request.")


@transaction.atomic
def approve(leave: LeaveRequest, user, remarks=""):
    leave = LeaveRequest.objects.select_for_update().select_related("employee__user", "leave_type").get(pk=leave.pk)
    _assert_not_self(leave, user)

    if leave.status not in (Status.PENDING, Status.MANAGER_APPROVED):
        raise WorkflowError("Request is not in a state that can be approved.")
    if leave.substitute_id and leave.substitute_status != Sub.ACCEPTED:
        raise WorkflowError("Waiting for the acting employee to accept.")

    if not can(user, "leaves.requests.approve"):
        if not can_decide_as_manager(user, leave.employee, leave.created_at):
            raise WorkflowError("You are not this employee's manager.")
        if leave.status != Status.PENDING:
            raise WorkflowError("Already approved by a manager; waiting for HR.")
        leave.status = Status.MANAGER_APPROVED
        leave.manager_approved_by = user
        leave.manager_approved_at = timezone.now()
        leave.review_remarks = remarks or "Manager approved"
        leave.save()
        _notify_employee(leave, "Leave approved by manager", "Your leave request was approved by your manager and is waiting for HR.")
        notify_hr(
            "Leave request awaiting HR approval",
            f"{leave.employee.full_name}: {leave.leave_type.name} {leave.start_date} → {leave.end_date}.",
            perm="leaves.requests.approve",
            category=Category.LEAVE,
            link="/dashboard/leaves",
            data={"type": "leave_request", "id": leave.id, "action": "approve"},
        )
        return leave

    # HR final approval
    _consume_balance(leave)

    leave.status = Status.APPROVED
    leave.reviewed_by = user
    leave.review_date = timezone.now()
    leave.review_remarks = remarks or "Approved"
    leave.save()
    _apply_to_attendance(leave)
    _notify_employee(leave, "Leave approved ✅", f"Your {leave.leave_type.name} from {leave.start_date} to {leave.end_date} was approved.")
    _notify_substitute(
        leave, "You are the acting employee",
        f"You act for {leave.employee.full_name} from {leave.start_date} to {leave.end_date}. "
        f"Their approvals come to you for that period.",
    )
    return leave


@transaction.atomic
def respond_substitute(leave: LeaveRequest, user, accept: bool, note=""):
    """The acting employee accepts (the request then goes to the approvers) or declines."""
    leave = LeaveRequest.objects.select_for_update().select_related("employee__user", "substitute__user", "leave_type").get(pk=leave.pk)
    if not leave.substitute_id or leave.substitute.user_id != user.id:
        raise WorkflowError("Only the acting employee can answer.")
    if leave.status not in (Status.PENDING, Status.MANAGER_APPROVED) or leave.substitute_status != Sub.PENDING:
        raise WorkflowError("This request is not waiting for your answer.")
    if accept and covering_for(leave.substitute, leave.start_date, leave.end_date, exclude=leave).filter(
            substitute_status=Sub.ACCEPTED).exists():
        raise WorkflowError(f"{leave.substitute.full_name} is already acting for someone else during these dates.")
    leave.substitute_status = Sub.ACCEPTED if accept else Sub.DECLINED
    leave.substitute_responded_at = timezone.now()
    leave.substitute_note = (note or "")[:500]
    leave.save(update_fields=["substitute_status", "substitute_responded_at", "substitute_note", "updated_at"])
    name = leave.substitute.full_name
    if accept:
        _notify_employee(leave, "Acting employee accepted", f"{name} accepted to act for you. Your request went to your manager.")
        _route(leave)
    else:
        _notify_employee(leave, "Acting employee declined",
                         f"{name} can't act for you{': ' + note if note else '.'} Choose another colleague.")
    return leave


@transaction.atomic
def change_substitute(leave: LeaveRequest, user, substitute):
    """Name another acting employee (or none, when the leave type doesn't need one)."""
    leave = LeaveRequest.objects.select_for_update().select_related("employee__user", "leave_type", "substitute__user").get(pk=leave.pk)
    admin = can(user, "leaves.requests.create")
    if leave.employee.user_id != user.id and not admin:
        raise WorkflowError("You can only change the acting employee of your own requests.")
    open_states = (Status.PENDING, Status.MANAGER_APPROVED) + ((Status.APPROVED,) if admin else ())
    if leave.status not in open_states:
        raise WorkflowError("The acting employee can't be changed now.")
    if substitute is None and leave.leave_type.requires_substitute:
        raise WorkflowError("Choose who acts for you during the leave.")
    if substitute is not None:
        error = substitute_error(leave.employee, substitute, leave.start_date, leave.end_date, exclude=leave, admin=admin)
        if error:
            raise WorkflowError(error)
    if leave.substitute_id and leave.substitute_status == Sub.ACCEPTED and (substitute is None or substitute.pk != leave.substitute_id):
        _notify_substitute(leave, "You are no longer the acting employee",
                           f"{leave.employee.full_name} named someone else to act for them.")
    leave.substitute = substitute
    leave.substitute_note = ""
    leave.substitute_responded_at = None
    if substitute is None:
        leave.substitute_status = Sub.NONE
    elif admin and leave.employee.user_id != user.id:
        leave.substitute_status = Sub.ACCEPTED  # HR records it (e.g. agreed on paper)
    else:
        leave.substitute_status = Sub.PENDING
    leave.save()
    if substitute is not None and leave.substitute_status == Sub.PENDING:
        _ask_substitute(leave)
    elif substitute is not None:
        _notify_substitute(leave, "You are the acting employee",
                           f"HR named you to act for {leave.employee.full_name} from {leave.start_date} to {leave.end_date}.")
    return leave


def _consume_balance(leave):
    balance = get_balance(leave.employee, leave.leave_type, leave.start_date.year, lock=True)
    if leave.leave_type.is_paid and leave.total_days > balance.total_remaining:
        raise InsufficientLeaveBalance(
            f"Only {balance.total_remaining} day(s) of {leave.leave_type.name} remaining."
        )
    balance.total_used += leave.total_days
    balance.total_remaining = balance.total_allocated + balance.carried_forward - balance.total_used
    balance.save()


def _refund_balance(leave):
    balance = get_balance(leave.employee, leave.leave_type, leave.start_date.year, lock=True)
    balance.total_used = max(balance.total_used - leave.total_days, Decimal("0"))
    balance.total_remaining = balance.total_allocated + balance.carried_forward - balance.total_used
    balance.save()


def _release_attendance(employee, days):
    """Days no longer covered by a leave: ON_LEAVE (no punches) back to absent/weekend/holiday."""
    from apps.attendance.calendar import WorkCalendar
    from apps.attendance.models import AttendanceRecord

    today = local_today()
    days = sorted(d for d in days if d <= today)
    if not days:
        return
    calendar = WorkCalendar(days[0], days[-1])
    records = AttendanceRecord.objects.filter(
        employee=employee, date__in=days, status=AttendanceRecord.Status.ON_LEAVE, first_check_in__isnull=True
    )
    for record in records:
        holiday = calendar.holiday_on(record.date)
        if holiday is not None:
            record.status, record.remarks = AttendanceRecord.Status.HOLIDAY, holiday.name
        elif calendar.is_weekend(employee, record.date):
            record.status, record.remarks = AttendanceRecord.Status.WEEKEND, "Weekend"
        else:
            record.status, record.remarks = AttendanceRecord.Status.ABSENT, "Leave cancelled"
        record.save(update_fields=["status", "remarks", "updated_at"])


@transaction.atomic
def update(leave: LeaveRequest, data: dict, user):
    """HR edit of a request (dates, type, reason...) after submission. Validation is in the serializer."""
    leave = LeaveRequest.objects.select_for_update().select_related("employee__user", "leave_type").get(pk=leave.pk)
    if leave.status not in (Status.PENDING, Status.MANAGER_APPROVED, Status.APPROVED):
        raise WorkflowError("Rejected or cancelled requests can't be edited.")
    approved = leave.status == Status.APPROVED
    if approved and not can(user, "leaves.requests.approve"):
        raise WorkflowError("Editing an approved leave needs the leave approval permission.")
    old_days = set(daterange(leave.start_date, leave.end_date))
    if approved:
        _refund_balance(leave)
    for field, value in data.items():
        setattr(leave, field, value)
    leave.updated_by = user
    leave.save()
    if approved:
        _consume_balance(leave)
        _release_attendance(leave.employee, old_days - set(daterange(leave.start_date, leave.end_date)))
        _apply_to_attendance(leave)
    if leave.employee.user_id != user.id:
        _notify_employee(
            leave, "Leave request updated",
            f"HR updated your {leave.leave_type.name} request: {leave.start_date} → {leave.end_date} "
            f"({leave.total_days} day(s)).",
        )
    return leave


def _apply_to_attendance(leave):
    """Mark already-closed days (past/today) without punches as ON_LEAVE."""
    from apps.attendance.models import AttendanceRecord

    today = local_today()
    for day in daterange(leave.start_date, min(leave.end_date, today)):
        record = AttendanceRecord.objects.filter(employee=leave.employee, date=day).first()
        if record is not None and record.first_check_in is None:
            record.status = AttendanceRecord.Status.ON_LEAVE
            record.remarks = f"Approved leave: {leave.leave_type.name}"
            record.save(update_fields=["status", "remarks", "updated_at"])


@transaction.atomic
def reject(leave: LeaveRequest, user, remarks=""):
    leave = LeaveRequest.objects.select_for_update().select_related("employee__user").get(pk=leave.pk)
    _assert_not_self(leave, user)
    if leave.status not in (Status.PENDING, Status.MANAGER_APPROVED):
        raise WorkflowError("Only pending or manager-approved requests can be rejected.")
    if not can(user, "leaves.requests.approve") and not can_decide_as_manager(user, leave.employee, leave.created_at):
        raise WorkflowError("You are not this employee's manager.")
    leave.status = Status.REJECTED
    leave.reviewed_by = user
    leave.review_date = timezone.now()
    leave.review_remarks = remarks or "Rejected"
    leave.save()
    if leave.substitute_status in (Sub.PENDING, Sub.ACCEPTED):
        _notify_substitute(leave, "Acting no longer needed", f"{leave.employee.full_name}'s leave request was rejected.")
    _notify_employee(leave, "Leave rejected", f"Your leave request was rejected. {remarks}".strip())
    return leave


@transaction.atomic
def cancel(leave: LeaveRequest, user):
    leave = LeaveRequest.objects.select_for_update().select_related("employee__user", "leave_type").get(pk=leave.pk)
    own = leave.employee.user_id == user.id
    if not own and not can(user, "leaves.requests.approve"):
        raise WorkflowError("You can only cancel your own requests.")
    if leave.status in (Status.PENDING, Status.MANAGER_APPROVED):
        pass
    elif leave.status == Status.APPROVED:
        if leave.start_date <= local_today() and not can(user, "leaves.requests.approve"):
            raise WorkflowError("Leave has already started; ask HR to cancel it.")
        _refund_balance(leave)
        _release_attendance(leave.employee, daterange(leave.start_date, leave.end_date))
    else:
        raise WorkflowError("This request can no longer be cancelled.")
    leave.status = Status.CANCELLED
    leave.cancelled_at = timezone.now()
    leave.save()
    if leave.substitute_status in (Sub.PENDING, Sub.ACCEPTED):
        _notify_substitute(leave, "Acting no longer needed", f"{leave.employee.full_name}'s leave was cancelled.")
    if not own:
        _notify_employee(leave, "Leave cancelled", "HR cancelled your leave request.")
    return leave


@transaction.atomic
def allocate_year(year, employees=None, leave_types=None):
    """
    Create balance rows for a year, applying carry-forward from the previous year.
    Existing rows are left untouched. Returns the number created.
    """
    from apps.employees.models import Employee

    from .models import LeaveType

    employees = employees if employees is not None else Employee.objects.filter(is_active=True)
    leave_types = leave_types if leave_types is not None else LeaveType.objects.filter(is_active=True)
    created = 0
    for emp in employees:
        for lt in leave_types:
            if not lt.applies_to(emp):
                continue
            if LeaveBalance.objects.filter(employee=emp, leave_type=lt, year=year).exists():
                continue
            carry = Decimal("0")
            if lt.is_carry_forward:
                prev = LeaveBalance.objects.filter(employee=emp, leave_type=lt, year=year - 1).first()
                if prev is not None:
                    carry = min(max(prev.total_remaining, Decimal("0")), Decimal(lt.max_carry_forward_days))
            LeaveBalance.objects.create(
                employee=emp,
                leave_type=lt,
                year=year,
                total_allocated=lt.max_days_per_year,
                carried_forward=carry,
                total_remaining=Decimal(lt.max_days_per_year) + carry,
            )
            created += 1
    return created
