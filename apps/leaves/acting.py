"""
The acting employee (القائم بالعمل) of a leave.

An employee going on leave names a colleague who covers their work. The
colleague accepts or declines first; only then does the request go to the
approvers. While the approved leave runs, the acting employee holds the absent
person's approval powers: they see and decide what the absent manager would
(their team, their place in approval chains). The powers end with the leave.
"""

from apps.core.utils import local_today


def _covering(day=None):
    from .models import LeaveRequest

    day = day or local_today()
    return LeaveRequest.objects.filter(
        status=LeaveRequest.Status.APPROVED,
        substitute__isnull=False,
        substitute_status=LeaveRequest.SubstituteStatus.ACCEPTED,
        start_date__lte=day,
        end_date__gte=day,
    )


def absent_for(user, day=None) -> list:
    """The users `user` is acting for today (their approved leave runs and `user` covers it)."""
    if user is None or not getattr(user, "pk", None):
        return []
    cached = getattr(user, "_acting_cache", None)
    key = day or local_today()
    if cached and cached[0] == key:
        return cached[1]
    from django.contrib.auth import get_user_model

    ids = _covering(day).filter(substitute__user=user).values_list("employee__user_id", flat=True)
    users = list(get_user_model().objects.filter(pk__in=list(ids), is_active=True))
    user._acting_cache = (key, users)
    return users


def acting_user_of(user, day=None):
    """Who acts for `user` today, if they are on leave with an accepted substitute; else None."""
    if user is None or not getattr(user, "pk", None):
        return None
    leave = _covering(day).filter(employee__user=user).select_related("substitute__user").first()
    return leave.substitute.user if leave is not None and leave.substitute.user.is_active else None


def acting_summary(user, day=None) -> list[dict]:
    """For the dashboard and the app: whom `user` acts for, until when."""
    if user is None or not getattr(user, "pk", None):
        return []
    rows = _covering(day).filter(substitute__user=user).select_related("employee__user", "leave_type")
    return [{"leave": str(r.id), "employee": str(r.employee_id), "name": r.employee.full_name,
             "start_date": r.start_date, "end_date": r.end_date} for r in rows]
