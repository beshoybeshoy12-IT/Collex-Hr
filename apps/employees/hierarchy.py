"""
The organisation tree — sector (قطاع) → directorate (إدارة) → department (قسم) —
and who decides for whom.

An employee's approval chain is their direct manager (if HR set one), then the
head of their unit and of every unit above it, skipping the employee: a
department head's own request goes straight to the directorate head, and so on.

The first in the chain decides. A request still waiting after
SystemSettings.approval_escalation_hours may also be decided by the next head
up, after twice that by the one above, and so on — when escalation is switched
on (SystemSettings.approval_escalation_enabled) and on for the employee's unit
(Department.escalation_enabled). Nobody in the chain → HR.
"""

from datetime import timedelta

from django.utils import timezone

from .models import Department

MAX_DEPTH = 20  # guards against a parent loop in bad data


def units_up(unit):
    """`unit` and the units above it, nearest first."""
    out, seen = [], set()
    while unit is not None and unit.pk not in seen and len(out) < MAX_DEPTH:
        out.append(unit)
        seen.add(unit.pk)
        unit = unit.parent
    return out


def subtree_ids(root_ids) -> set:
    """The given units and everything under them."""
    root_ids = set(root_ids)
    if not root_ids:
        return set()
    children = {}
    for pk, parent in Department.objects.values_list("id", "parent_id"):
        children.setdefault(parent, []).append(pk)
    out, todo = set(), list(root_ids)
    while todo:
        pk = todo.pop()
        if pk in out:
            continue
        out.add(pk)
        todo.extend(children.get(pk, []))
    return out


def headed_unit_ids(user) -> set:
    """Units `user` heads, with everything under them."""
    if user is None or not getattr(user, "pk", None):
        return set()
    return subtree_ids(Department.objects.filter(head=user).values_list("id", flat=True))


def approval_chain(employee) -> list:
    """Users who decide for `employee`, nearest first (never the employee)."""
    chain = []

    def add(user):
        if user is not None and user.pk != employee.user_id and user.is_active and user not in chain:
            chain.append(user)

    if employee.reports_to_id:
        add(employee.reports_to.user)
    unit = employee.department if employee.department_id else None
    for u in units_up(unit):
        add(u.head)
    return chain


def escalation_hours() -> int:
    """Hours before a request goes up a level; 0 = escalation switched off."""
    from apps.core.models import SystemSettings

    settings = SystemSettings.load()
    return settings.approval_escalation_hours if settings.approval_escalation_enabled else 0


def hours_for(employee, hours) -> int:
    """`hours`, or 0 when the employee's unit doesn't escalate."""
    unit = employee.department if employee.department_id else None
    return hours if unit is None or unit.escalation_enabled else 0


def reach(chain, since, now=None, hours=None) -> int:
    """How many of the chain may decide a request waiting since `since` (at least the first)."""
    if not chain:
        return 0
    hours = escalation_hours() if hours is None else hours
    if not hours or since is None:
        return 1
    waited = (now or timezone.now()) - since
    return min(len(chain), 1 + int(waited / timedelta(hours=hours)))


def may_decide(user, employee, since, hours=None) -> bool:
    """True if `user` is in the part of `employee`'s chain that may decide a request waiting since `since`."""
    chain = approval_chain(employee)
    hours = hours_for(employee, escalation_hours() if hours is None else hours)
    allowed = chain[: reach(chain, since, hours=hours)]
    if user in allowed:
        return True
    # the acting employee of someone in the chain who is on leave
    from apps.leaves.acting import absent_for

    return any(person in allowed for person in absent_for(user) if person.pk != employee.user_id)


def decidable(qs, user):
    """The requests in `qs` (leaves or other requests) that `user` may decide as a manager now."""
    hours = escalation_hours()
    items = qs.select_related("employee__user", "employee__department", "employee__reports_to__user")
    ids = [o.pk for o in items if may_decide(user, o.employee, o.created_at, hours=hours)]
    return qs.filter(pk__in=ids)


def promote_head(user):
    """A unit head approves for their people: an employee-level account becomes a department manager."""
    if user is not None and user.role == "EMPLOYEE":
        user.role = "DEPT_MANAGER"
        user.access_role = None
        user.save(update_fields=["role", "access_role"])


# ─── Escalation ───────────────────────────────────────────────────────────────


def escalate_pending():
    """
    Tell the next head up when a request has waited too long at the one below.
    Each step is announced once (escalation_level). Returns how many were escalated.
    """
    from apps.hr_requests.models import EmployeeRequest
    from apps.leaves.models import LeaveRequest
    from apps.notifications.services import Category, notify

    hours = escalation_hours()
    if not hours:
        return 0
    cutoff = timezone.now() - timedelta(hours=hours)
    count = 0
    sources = (
        (LeaveRequest.objects.filter(status="PENDING", created_at__lte=cutoff)
         .exclude(substitute_status__in=["PENDING", "DECLINED"]), Category.LEAVE, "leave_request", "/dashboard/leaves"),
        (EmployeeRequest.objects.filter(status="PENDING", created_at__lte=cutoff)
         .exclude(request_type__in=EmployeeRequest.HR_ONLY), Category.REQUEST, "hr_request", "/dashboard/requests"),
    )
    for qs, category, kind, link in sources:
        for obj in qs.select_related("employee__user", "employee__department", "employee__reports_to__user"):
            unit_hours = hours_for(obj.employee, hours)
            if not unit_hours:
                continue
            chain = approval_chain(obj.employee)
            level = reach(chain, obj.created_at, hours=unit_hours) - 1
            if level <= obj.escalation_level:
                continue
            notify(
                chain[level],
                "Request waiting for a decision",
                f"{obj.employee.full_name}'s request has been waiting more than {unit_hours * level} hours "
                f"for their manager. You can decide it now.",
                category=category,
                link=link,
                data={"type": kind, "id": obj.pk, "action": "approve"},
            )
            obj.escalation_level = level
            obj.save(update_fields=["escalation_level"])
            count += 1
    return count


def escalate_now_and_then():
    """Run the escalation at most every 15 minutes from busy endpoints (works without the Celery beat)."""
    from django.core.cache import cache

    if cache.add("approval-escalation-run", True, 15 * 60):
        escalate_pending()
