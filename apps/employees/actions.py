"""
Administrative actions on an employee and their effects.

    INVESTIGATION             open until closed with an outcome (cleared / penalty);
                              may carry a precautionary suspension (child)
    PRECAUTIONARY_SUSPENSION  max 60 days on full pay (Labour Law)
    SUSPENSION                disciplinary, pay_percent of the wage kept
    DEDUCTION                 N days of pay deducted in payroll_month (max 5 days / month)
    REWARD                    amount added to the payslip of payroll_month
    PROMOTION                 new job title (and department / basic salary) from start_date;
                              the new title's level is the same or higher
    TRANSFER                  another title of the same level and / or another department
    DEMOTION                  penalty: a title in the level directly below, the pay kept
                              (Labour Law: "الخفض إلى وظيفة في الدرجة الأدنى مباشرة دون إخلال بالأجر")
                              PROMOTION / TRANSFER / DEMOTION share one mechanism (JOB_CHANGES)
    TERMINATION               status TERMINATED / RESIGNED, date_of_leaving, login off
    NOTICE, WARNING, RAISE_POSTPONEMENT, PROMOTION_POSTPONEMENT
                              recorded (and notified) only

Effects:
  * employment_status follows the suspension / termination in force (sync_employee);
  * attendance: suspension days are neither absent nor present, punches are refused;
  * payroll: unpaid share of suspension days, deduction days and rewards.

The legal limits below follow Labour Law 12/2003 (kept by Law 14/2025).
"""

from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Max, Q
from django.utils import timezone

from apps.core.exceptions import WorkflowError
from apps.core.utils import local_today

from .models import Employee, EmployeeAction

Type = EmployeeAction.ActionType
Status = EmployeeAction.Status
EmpStatus = Employee.EmploymentStatus

SUSPENSIONS = (Type.PRECAUTIONARY_SUSPENSION, Type.SUSPENSION)
PAYROLL_TYPES = (Type.DEDUCTION, Type.REWARD)
RECORD_ONLY = (Type.NOTICE, Type.WARNING, Type.RAISE_POSTPONEMENT, Type.PROMOTION_POSTPONEMENT)
PENALTIES = (*RECORD_ONLY, Type.DEDUCTION, Type.SUSPENSION, Type.DEMOTION, Type.TERMINATION)
# the job (title / department / basic salary) changes from start_date; cancelling puts it back
JOB_CHANGES = (Type.PROMOTION, Type.TRANSFER, Type.DEMOTION)
LEFT = (EmpStatus.TERMINATED, EmpStatus.RESIGNED)

MAX_DEDUCTION_DAYS_PER_MONTH = Decimal("5")
MAX_PRECAUTIONARY_DAYS = 60

LIVE = ~Q(status=Status.CANCELLED)


def month_start(day):
    return day.replace(day=1)


def next_reference(year: int) -> str:
    prefix = f"ACT-{year}-"
    last = EmployeeAction.objects.filter(reference__startswith=prefix).aggregate(m=Max("reference"))["m"]
    number = int(last.rsplit("-", 1)[1]) + 1 if last else 1
    return f"{prefix}{number:04d}"


# ─── Queries used by attendance and payroll ───────────────────────────────────


def suspensions_between(employee, first, last):
    """Non-cancelled suspensions overlapping [first, last]."""
    return list(
        EmployeeAction.objects.filter(
            LIVE, employee=employee, action_type__in=SUSPENSIONS,
            start_date__lte=last, end_date__gte=first,
        )
    )


def suspension_on(employee, day):
    return next(iter(suspensions_between(employee, day, day)), None)


def suspended_employee_ids(day) -> set:
    return set(
        EmployeeAction.objects.filter(
            LIVE, action_type__in=SUSPENSIONS, start_date__lte=day, end_date__gte=day,
        ).values_list("employee_id", flat=True)
    )


def payroll_actions(employee, year, month):
    """Deductions and rewards charged to this payroll month."""
    return list(
        EmployeeAction.objects.filter(
            LIVE, employee=employee, action_type__in=PAYROLL_TYPES,
            payroll_month__year=year, payroll_month__month=month,
        ).order_by("action_date")
    )


def payroll_locked(year, month) -> bool:
    from apps.payroll.models import PayrollRun

    return PayrollRun.objects.filter(
        year=year, month=month, status__in=[PayrollRun.Status.APPROVED, PayrollRun.Status.PAID]
    ).exists()


def _months(first, last):
    d = month_start(first)
    while d <= last:
        yield d.year, d.month
        d = (d + timedelta(days=32)).replace(day=1)


def _assert_payroll_open(action):
    """A deduction / reward / suspension can't change an approved or paid payroll."""
    if action.action_type in PAYROLL_TYPES and action.payroll_month:
        months = [(action.payroll_month.year, action.payroll_month.month)]
    elif action.action_type in SUSPENSIONS and action.start_date and action.pay_percent < 100:
        months = list(_months(action.start_date, action.end_date or action.start_date))
    else:
        return
    for y, m in months:
        if payroll_locked(y, m):
            raise WorkflowError(f"The payroll of {y}-{m:02d} is already approved; this action can't change it.")


def open_custody(employee) -> list[str]:
    """Codes of the custody the employee still holds (not returned / settled)."""
    from apps.assets.models import AssetAssignment

    return list(
        AssetAssignment.objects.filter(employee=employee, is_current=True)
        .order_by("asset__asset_tag").values_list("asset__asset_tag", flat=True)
    )


# ─── Validation (called by the serializer with the merged values) ─────────────


def validate(data: dict, instance=None) -> dict:
    """Returns {field: message} for business-rule violations."""
    errors = {}
    kind = data.get("action_type")
    employee = data.get("employee")
    others = EmployeeAction.objects.filter(LIVE, employee=employee)
    if instance is not None:
        others = others.exclude(pk=instance.pk)

    if kind in SUSPENSIONS:
        start, end = data.get("start_date"), data.get("end_date")
        if not start or not end:
            errors["end_date"] = "Start and end dates are required."
        elif end < start:
            errors["end_date"] = "Must be on or after the start date."
        else:
            if kind == Type.PRECAUTIONARY_SUSPENSION and (end - start).days + 1 > MAX_PRECAUTIONARY_DAYS:
                errors["end_date"] = f"A precautionary suspension can't exceed {MAX_PRECAUTIONARY_DAYS} days."
            if others.filter(action_type__in=SUSPENSIONS, start_date__lte=end, end_date__gte=start).exists():
                errors["start_date"] = "Overlaps another suspension of this employee."
        pay = data.get("pay_percent", 100)
        if pay is not None and pay > 100:
            errors["pay_percent"] = "0 – 100."

    if kind == Type.DEDUCTION:
        days = data.get("days")
        if not days or days <= 0:
            errors["days"] = "Enter the number of days to deduct."
        else:
            month = data.get("payroll_month")
            already = sum(
                (a.days or 0 for a in others.filter(
                    action_type=Type.DEDUCTION, payroll_month__year=month.year, payroll_month__month=month.month
                )),
                Decimal("0"),
            ) if month else Decimal("0")
            if already + days > MAX_DEDUCTION_DAYS_PER_MONTH:
                errors["days"] = (f"The law allows at most {MAX_DEDUCTION_DAYS_PER_MONTH:g} days of pay deducted per "
                                  f"month ({already.normalize():f} already in this month).")

    if kind == Type.REWARD and not (data.get("amount") or 0) > 0:
        errors["amount"] = "Enter the reward amount."

    if kind in JOB_CHANGES:
        if not data.get("new_designation"):
            errors["new_designation"] = "Choose the new job title."
        if not data.get("start_date"):
            errors["start_date"] = "Enter the effective date."
        if data.get("new_salary") is not None and data["new_salary"] <= 0:
            errors["new_salary"] = "Must be greater than zero."
        if instance is None and others.filter(action_type__in=JOB_CHANGES, status=Status.OPEN).exists():
            errors["action_type"] = "A job change (promotion, transfer or demotion) is already scheduled for this employee."
        if instance is None and employee is not None and data.get("new_designation"):
            errors.update(_job_change_errors(kind, employee, data))

    if kind == Type.TERMINATION:
        if not data.get("end_date"):
            errors["end_date"] = "Enter the last working day."
        elif employee is not None and data["end_date"] < employee.date_of_joining:
            errors["end_date"] = "Before the joining date."
        if not data.get("termination_reason"):
            errors["termination_reason"] = "Choose the reason."
        if employee is not None and employee.employment_status in LEFT and instance is None:
            errors["action_type"] = "This employee has already left."
        if others.filter(action_type=Type.TERMINATION, status=Status.OPEN).exists():
            errors["action_type"] = "An end of service is already scheduled."
        # effective now: every custody must be back first (a later date is allowed and reminded)
        if employee is not None and data.get("end_date") and data["end_date"] <= local_today() \
                and "end_date" not in errors:
            held = open_custody(employee)
            if held:
                errors["end_date"] = ("Hand back or settle this employee's custody before the end of service: "
                                      + ", ".join(held) + ".")

    if kind == Type.INVESTIGATION and instance is None and others.filter(
        action_type=Type.INVESTIGATION, status=Status.OPEN, subject__iexact=data.get("subject", "")
    ).exists():
        errors["subject"] = "An open investigation with this subject already exists."

    parent = data.get("parent")
    if parent is not None and (parent.action_type != Type.INVESTIGATION or parent.employee_id != getattr(employee, "pk", None)):
        errors["parent"] = "Must be an investigation of the same employee."
    return errors


def _job_change_errors(kind, employee, data) -> dict:
    """The new title's level against the current one: up (or same) for a promotion, the same for a
    transfer, the level directly below for a demotion (which also keeps the pay)."""
    from .models import JobGrade

    new = data["new_designation"]
    current = employee.designation
    old_grade = current.grade if current is not None else None
    new_grade = new.grade
    errors = {}
    if kind == Type.DEMOTION:
        if data.get("new_salary") is not None:
            errors["new_salary"] = "A demotion keeps the current pay by law: leave the salary empty."
        if old_grade is None:
            errors["new_designation"] = "The employee's current job title has no level, so the level below can't be known."
            return errors
        below = JobGrade.objects.filter(rank__gt=old_grade.rank).order_by("rank").first()
        if below is None:
            errors["new_designation"] = "The employee is already at the lowest level."
        elif new_grade is None or new_grade.pk != below.pk:
            errors["new_designation"] = f"A demotion moves to a job title in the level directly below ({below.display_name})."
        return errors
    if kind == Type.TRANSFER:
        if current is not None and new.pk == current.pk and not data.get("new_department"):
            errors["new_designation"] = "Choose another job title or another department."
        elif old_grade is not None and new_grade is not None and new_grade.pk != old_grade.pk:
            errors["new_designation"] = "A transfer keeps the same level: for another level record a promotion or a demotion."
        return errors
    # promotion
    if old_grade is not None and new_grade is not None and new_grade.rank > old_grade.rank:
        errors["new_designation"] = "This job title is in a lower level: record a demotion instead."
    return errors


# ─── Lifecycle ────────────────────────────────────────────────────────────────


def _initial_status(action, today):
    if action.action_type == Type.INVESTIGATION:
        return Status.OPEN
    if action.action_type in SUSPENSIONS:
        return Status.OPEN if action.end_date >= today else Status.CLOSED
    if action.action_type == Type.TERMINATION:
        return Status.OPEN if action.end_date > today else Status.CLOSED
    if action.action_type in JOB_CHANGES:
        return Status.OPEN if action.start_date > today else Status.CLOSED
    return Status.CLOSED


@transaction.atomic
def create(data: dict, user) -> EmployeeAction:
    """`data` is validated serializer data. Applies the effects and notifies the employee."""
    today = local_today()
    data = dict(data)
    suspend = data.pop("suspend", None)  # investigation + precautionary suspension in one go
    action = EmployeeAction(**data, created_by=user)
    if action.action_type in PAYROLL_TYPES and not action.payroll_month:
        action.payroll_month = month_start(action.action_date)
    if action.payroll_month:
        action.payroll_month = month_start(action.payroll_month)
    if action.action_type != Type.SUSPENSION:
        action.pay_percent = 100  # precautionary suspension is on full pay by law
    action.reference = next_reference(action.action_date.year)
    action.status = _initial_status(action, today)
    if action.status == Status.CLOSED:
        action.closed_by, action.closed_at = user, timezone.now()
    _assert_payroll_open(action)
    action.save()

    if suspend:
        create({
            "employee": action.employee, "action_type": Type.PRECAUTIONARY_SUSPENSION,
            "action_date": action.action_date, "subject": action.subject, "parent": action,
            "start_date": suspend["start_date"], "end_date": suspend["end_date"],
            "visible_to_employee": action.visible_to_employee,
        }, user)

    if action.action_type in JOB_CHANGES:
        _apply_promotion_salary(action, user)
        if action.status == Status.CLOSED:
            _apply_promotion_role(action)
    _notify(action)
    if action.action_type == Type.TERMINATION and action.status == Status.CLOSED:
        _apply_termination(action)
    sync_employee(action.employee)
    return action


PROMOTION_FIXED = ("new_designation", "new_department", "new_salary", "start_date")


@transaction.atomic
def update(action: EmployeeAction, data: dict, user) -> EmployeeAction:
    """Edit of the free fields / dates. Type and employee are fixed."""
    action = EmployeeAction.objects.select_for_update().get(pk=action.pk)
    if action.status == Status.CANCELLED:
        raise WorkflowError("Cancelled actions can't be edited.")
    if action.action_type in JOB_CHANGES and any(
        f in data and data[f] != getattr(action, f) for f in PROMOTION_FIXED
    ):
        raise WorkflowError("The job, department, salary and date of a promotion, transfer or demotion can't be "
                            "edited — cancel it and record a new one.")
    _assert_payroll_open(action)
    for field, value in data.items():
        setattr(action, field, value)
    if action.payroll_month:
        action.payroll_month = month_start(action.payroll_month)
    _assert_payroll_open(action)
    if action.action_type in SUSPENSIONS:
        action.status = Status.OPEN if action.end_date >= local_today() else Status.CLOSED
    action.updated_by = user
    action.save()
    if action.action_type == Type.TERMINATION and action.status == Status.CLOSED:
        _apply_termination(action)
    sync_employee(action.employee)
    return action


@transaction.atomic
def close_investigation(action, user, outcome, notes="", penalty=None) -> EmployeeAction:
    """Close an open investigation. `penalty`: validated data of the penalty to impose (PENALIZED)."""
    action = EmployeeAction.objects.select_for_update().get(pk=action.pk)
    if action.action_type != Type.INVESTIGATION or action.status != Status.OPEN:
        raise WorkflowError("Only an open investigation can be closed.")
    today = local_today()
    action.outcome, action.outcome_notes = outcome, notes
    action.status, action.closed_by, action.closed_at = Status.CLOSED, user, timezone.now()
    action.save(update_fields=["outcome", "outcome_notes", "status", "closed_by", "closed_at", "updated_at"])

    # the precautionary suspension ends with the investigation
    for child in action.children.filter(action_type=Type.PRECAUTIONARY_SUSPENSION, status=Status.OPEN):
        _end_suspension(child, today, user)

    if outcome == EmployeeAction.Outcome.PENALIZED and penalty:
        create({**penalty, "employee": action.employee, "parent": action}, user)
    else:
        from apps.notifications.services import Category, notify

        if action.visible_to_employee:
            notify(action.employee.user, "Investigation closed",
                   f"The investigation \"{action.subject}\" ({action.reference}) was closed with no penalty.",
                   category=Category.SYSTEM, data={"type": "employee_action", "id": action.id})
        sync_employee(action.employee)
    return action


def _end_suspension(action, return_date, user):
    """Last suspended day = the day before `return_date` (never before the start)."""
    last = max(action.start_date, return_date - timedelta(days=1))
    if last < action.end_date:
        action.end_date = last
    action.status, action.closed_by, action.closed_at = Status.CLOSED, user, timezone.now()
    action.save(update_fields=["end_date", "status", "closed_by", "closed_at", "updated_at"])


@transaction.atomic
def lift_suspension(action, user, return_date=None) -> EmployeeAction:
    action = EmployeeAction.objects.select_for_update().get(pk=action.pk)
    if action.action_type not in SUSPENSIONS or action.status != Status.OPEN:
        raise WorkflowError("Only a running suspension can be ended.")
    return_date = return_date or local_today()
    if return_date < action.start_date:
        raise WorkflowError("The return date is before the suspension starts — cancel it instead.")
    _assert_payroll_open(action)
    _end_suspension(action, return_date, user)
    sync_employee(action.employee)
    from apps.notifications.services import Category, notify

    if action.visible_to_employee:
        notify(action.employee.user, "Back to work",
               f"Your suspension ({action.reference}) ended. Please resume work on {return_date}.",
               category=Category.SYSTEM, data={"type": "employee_action", "id": action.id})
    return action


@transaction.atomic
def cancel(action, user, reason="") -> EmployeeAction:
    action = EmployeeAction.objects.select_for_update().select_related("employee__user").get(pk=action.pk)
    if action.status == Status.CANCELLED:
        raise WorkflowError("Already cancelled.")
    _assert_payroll_open(action)
    was_effective = action.status == Status.CLOSED
    action.status, action.cancel_reason = Status.CANCELLED, reason
    action.closed_by, action.closed_at = user, timezone.now()
    action.save(update_fields=["status", "cancel_reason", "closed_by", "closed_at", "updated_at"])

    if action.action_type == Type.INVESTIGATION:
        for child in action.children.filter(action_type=Type.PRECAUTIONARY_SUSPENSION).exclude(status=Status.CANCELLED):
            cancel(child, user, reason)
    if action.action_type == Type.TERMINATION and was_effective:
        _undo_termination(action)
    if action.action_type in JOB_CHANGES:
        _undo_promotion(action)
    sync_employee(action.employee)
    return action


# ─── Promotion ────────────────────────────────────────────────────────────────


def _apply_promotion_salary(action, user):
    """New basic salary from start_date. Payroll uses the assignment in force for each
    month, so it is recorded at once even for a future date."""
    if action.new_salary is None:
        return
    from apps.hr_requests.services import current_base_salary
    from apps.payroll.models import EmployeeSalary

    employee = Employee.objects.select_for_update().get(pk=action.employee_id)
    action.previous_salary = current_base_salary(employee)
    current = EmployeeSalary.objects.select_for_update().filter(employee=employee, is_current=True).first()
    if current is not None:
        if current.effective_from >= action.start_date:  # same start: overwrite in place
            current.base_salary = action.new_salary
            current.save(update_fields=["base_salary", "updated_at"])
        else:
            current.is_current = False
            current.effective_to = action.start_date
            current.save(update_fields=["is_current", "effective_to", "updated_at"])
            action.salary_record = EmployeeSalary.objects.create(
                employee=employee, salary_structure=current.salary_structure, base_salary=action.new_salary,
                effective_from=action.start_date, is_current=True, created_by=user,
            )
    employee.base_salary = action.new_salary
    employee.save(update_fields=["base_salary", "updated_at"])
    action.save(update_fields=["previous_salary", "salary_record", "updated_at"])


def _apply_promotion_role(action):
    """Job title (and department) change once the promotion is in force."""
    if action.role_applied:
        return
    employee = Employee.objects.select_for_update().get(pk=action.employee_id)
    action.previous_designation_id = employee.designation_id
    action.previous_department_id = employee.department_id
    employee.designation_id = action.new_designation_id
    if action.new_department_id:
        employee.department_id = action.new_department_id
    employee.save(update_fields=["designation", "department", "updated_at"])
    action.role_applied = True
    action.save(update_fields=["previous_designation", "previous_department", "role_applied", "updated_at"])


def _undo_promotion(action):
    from apps.payroll.models import EmployeeSalary

    employee = Employee.objects.select_for_update().get(pk=action.employee_id)
    fields = ["updated_at"]
    if action.role_applied:
        if action.previous_designation_id:
            employee.designation_id = action.previous_designation_id
        if action.previous_department_id:
            employee.department_id = action.previous_department_id
        fields += ["designation", "department"]
    if action.previous_salary is not None:
        if action.salary_record_id:
            EmployeeSalary.objects.filter(pk=action.salary_record_id).delete()
            previous = (EmployeeSalary.objects.filter(employee=employee, effective_to=action.start_date)
                        .order_by("-effective_from").first())
            if previous is not None:
                previous.is_current, previous.effective_to = True, None
                previous.save(update_fields=["is_current", "effective_to", "updated_at"])
        else:
            EmployeeSalary.objects.filter(employee=employee, is_current=True).update(base_salary=action.previous_salary)
        employee.base_salary = action.previous_salary
        fields.append("base_salary")
    employee.save(update_fields=fields)


# ─── Employment status / login ────────────────────────────────────────────────


def _apply_termination(action):
    employee = Employee.objects.select_related("user").get(pk=action.employee_id)
    if employee.employment_status not in LEFT:
        action.previous_status = employee.employment_status
        action.save(update_fields=["previous_status", "updated_at"])
    employee.employment_status = (
        EmpStatus.RESIGNED if action.termination_reason == EmployeeAction.TerminationReason.RESIGNATION
        else EmpStatus.TERMINATED
    )
    employee.date_of_leaving = action.end_date
    employee.save(update_fields=["employment_status", "date_of_leaving", "updated_at"])
    held = open_custody(employee)
    if held:  # a scheduled end of service reached with custody still out: tell custody staff
        from apps.core.access import can_any, has_web_access
        from apps.notifications.services import Category, notify
        from django.contrib.auth import get_user_model

        staff = [u for u in get_user_model().objects.filter(is_active=True) if has_web_access(u) and can_any(u, "assets.custody.return", "assets.cash.settle")]
        notify(staff, "Custody not handed back",
               f"{employee.full_name} ({employee.code}) left on {action.end_date} still holding: {', '.join(held)}.",
               category=Category.ASSET, link="/dashboard/assets", data={"type": "employee", "id": employee.id})
    if action.disable_login and employee.user.is_active:
        employee.user.is_active = False
        employee.user.save(update_fields=["is_active"])


def _undo_termination(action):
    employee = Employee.objects.select_related("user").get(pk=action.employee_id)
    employee.employment_status = action.previous_status or EmpStatus.ACTIVE
    employee.date_of_leaving = None
    employee.save(update_fields=["employment_status", "date_of_leaving", "updated_at"])
    if action.disable_login and employee.is_active and not employee.user.is_active:
        employee.user.is_active = True
        employee.user.save(update_fields=["is_active"])


def sync_employee(employee):
    """Bring employment_status in line with the suspension / end of service in force today."""
    today = local_today()
    employee = Employee.objects.select_related("user").get(pk=employee.pk)

    # scheduled end of service reached
    for term in EmployeeAction.objects.filter(
        employee=employee, action_type=Type.TERMINATION, status=Status.OPEN, end_date__lte=today
    ):
        term.status, term.closed_at = Status.CLOSED, timezone.now()
        term.save(update_fields=["status", "closed_at", "updated_at"])
        _apply_termination(term)
        employee.refresh_from_db()

    # promotions reaching their effective date
    for promo in EmployeeAction.objects.filter(
        employee=employee, action_type__in=JOB_CHANGES, status=Status.OPEN, start_date__lte=today
    ):
        promo.status, promo.closed_at = Status.CLOSED, timezone.now()
        promo.save(update_fields=["status", "closed_at", "updated_at"])
        _apply_promotion_role(promo)
        employee.refresh_from_db()

    # suspensions whose period is over
    EmployeeAction.objects.filter(
        employee=employee, action_type__in=SUSPENSIONS, status=Status.OPEN, end_date__lt=today
    ).update(status=Status.CLOSED, closed_at=timezone.now(), updated_at=timezone.now())

    if employee.employment_status in LEFT:
        return
    current = suspension_on(employee, today)
    if current is not None:
        if employee.employment_status != EmpStatus.SUSPENDED:
            current.previous_status = employee.employment_status
            current.save(update_fields=["previous_status", "updated_at"])
            employee.employment_status = EmpStatus.SUSPENDED
            employee.save(update_fields=["employment_status", "updated_at"])
        return
    if employee.employment_status == EmpStatus.SUSPENDED:
        # suspended by an action that is over → back to the status before it
        done = (
            EmployeeAction.objects.filter(employee=employee, action_type__in=SUSPENSIONS)
            .exclude(previous_status="").order_by("-start_date").first()
        )
        if done is not None:
            employee.employment_status = done.previous_status
            employee.save(update_fields=["employment_status", "updated_at"])
            done.previous_status = ""
            done.save(update_fields=["previous_status", "updated_at"])


def sync_due():
    """Daily: start / end suspensions and scheduled ends of service."""
    today = local_today()
    ids = set(
        EmployeeAction.objects.filter(
            Q(action_type__in=SUSPENSIONS, status=Status.OPEN, end_date__lt=today)
            | Q(action_type__in=SUSPENSIONS, start_date__lte=today, end_date__gte=today)
            | Q(action_type=Type.TERMINATION, status=Status.OPEN, end_date__lte=today)
            | Q(action_type__in=JOB_CHANGES, status=Status.OPEN, start_date__lte=today)
        ).exclude(status=Status.CANCELLED).values_list("employee_id", flat=True)
    )
    ids |= set(
        Employee.objects.filter(employment_status=EmpStatus.SUSPENDED, actions__action_type__in=SUSPENSIONS,
                                actions__previous_status__gt="").values_list("id", flat=True)
    )
    for employee in Employee.objects.filter(pk__in=ids):
        sync_employee(employee)
    return len(ids)


def sync_due_once_a_day():
    """Cheap guard so the web app keeps statuses right even without the Celery beat."""
    from django.core.cache import cache

    key = f"employee-actions-sync:{local_today()}"
    if cache.add(key, True, 60 * 60 * 26):
        sync_due()


# ─── Notifications ────────────────────────────────────────────────────────────

MESSAGES = {
    Type.INVESTIGATION: ("Referred to investigation",
                         "You are referred to an investigation about \"{subject}\"{when}. Ref {ref}."),
    Type.PRECAUTIONARY_SUSPENSION: ("Precautionary suspension",
                                    "You are suspended from work on full pay from {start} to {end} pending "
                                    "investigation. Ref {ref}."),
    Type.SUSPENSION: ("Suspension from work", "You are suspended from work from {start} to {end}. Ref {ref}."),
    Type.NOTICE: ("Notice", "A notice was recorded: {subject}. Ref {ref}."),
    Type.WARNING: ("Written warning", "You received a written warning: {subject}. Ref {ref}."),
    Type.DEDUCTION: ("Pay deduction", "{days} day(s) of pay will be deducted ({subject}). Ref {ref}."),
    Type.RAISE_POSTPONEMENT: ("Annual raise", "Decision on your annual raise: {subject}. Ref {ref}."),
    Type.PROMOTION_POSTPONEMENT: ("Promotion", "Your promotion is postponed: {subject}. Ref {ref}."),
    Type.REWARD: ("Reward", "You were granted a reward of {amount}: {subject}. Ref {ref}."),
    Type.PROMOTION: ("Congratulations on your promotion", "You are promoted to {job} from {start}. Ref {ref}."),
    Type.TRANSFER: ("Job transfer", "You are transferred to {job} from {start}. Ref {ref}."),
    Type.DEMOTION: ("Disciplinary demotion",
                    "As a penalty you are moved to {job} from {start}, keeping your current pay. Ref {ref}."),
    Type.TERMINATION: ("End of service", "Your last working day is {end}. Ref {ref}."),
}


def _notify(action):
    from apps.notifications.services import Category, notify

    if not action.visible_to_employee:
        return
    title, message = MESSAGES[action.action_type]
    if action.action_type == Type.TERMINATION:
        held = open_custody(action.employee)
        if held:
            message += " Please hand back your custody before then: " + ", ".join(held) + "."
    when = f" on {timezone.localtime(action.investigation_at):%Y-%m-%d %H:%M}" if action.investigation_at else ""
    notify(
        action.employee.user, title,
        message.format(subject=action.subject, ref=action.reference, when=when, start=action.start_date,
                       end=action.end_date, days=f"{action.days or 0:g}", amount=f"{action.amount or 0:,.2f}",
                       job=action.new_designation.display_title if action.new_designation_id else ""),
        category=Category.SYSTEM, data={"type": "employee_action", "id": action.id},
    )
