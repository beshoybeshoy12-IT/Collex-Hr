"""
Access control: DRF permission classes and data-scope helpers.

What a user may do comes from their permission codes (apps.core.access);
how far their data reaches comes from their level:

  * a company-wide permission for the module (e.g. "attendance.records.view") → everything
  * "team.members.view" → their own records + their team
  * otherwise → their own records only
"""

from django.db.models import Q
from rest_framework.permissions import SAFE_METHODS, BasePermission

from .access import can, can_any, permissions_of  # noqa: F401  (re-exported)

HR_ROLES = ("SUPER_ADMIN", "HR_MANAGER")
MANAGER_ROLES = ("SUPER_ADMIN", "HR_MANAGER", "DEPT_MANAGER")


def is_hr(user):
    """Back-office level (Super Admin or HR). Prefer `can(user, code)` for access decisions."""
    return bool(user and user.is_authenticated and user.role in HR_ROLES)


def is_manager(user):
    """Anyone who oversees other employees: team managers and back-office users."""
    return bool(user and user.is_authenticated and (can(user, "team.members.view") or is_hr(user)))


def is_super_admin(user):
    return bool(user and user.is_authenticated and user.role == "SUPER_ADMIN")


def no_user(view):
    """True during OpenAPI schema generation or for anonymous requests (return an empty queryset)."""
    if getattr(view, "swagger_fake_view", False):
        return True
    user = getattr(getattr(view, "request", None), "user", None)
    return not (user and user.is_authenticated)


def get_employee(user):
    """Return the user's Employee profile or None."""
    if not user or not user.is_authenticated:
        return None
    return getattr(user, "employee_profile", None)


def require_employee(user):
    """Return the user's Employee profile or raise a 403."""
    from apps.core.exceptions import NoEmployeeProfile

    employee = get_employee(user)
    if employee is None:
        raise NoEmployeeProfile()
    return employee


def managed_employees_q(user, prefix=""):
    """
    Q filter selecting the employees a manager is responsible for: everyone in
    the units they head and the units under those (a directorate head sees
    every department of the directorate), plus their direct reports.

    `prefix` is the lookup path to the Employee from the queried model,
    e.g. "employee__" for AttendanceRecord.
    """
    from apps.employees.hierarchy import headed_unit_ids

    from apps.leaves.acting import absent_for

    q = Q(pk__in=[])
    # while acting for someone on leave, their team too
    for person in [user, *absent_for(user)]:
        profile = get_employee(person)
        q |= Q(**{f"{prefix}department__in": headed_unit_ids(person)})
        if profile is not None:
            q |= Q(**{f"{prefix}reports_to": profile})
    return q


def can_decide_as_manager(user, employee, since):
    """
    True if `user` may approve / reject, as a manager, a request `employee` made at `since`:
    the first in the employee's chain, or a head above once the request has waited long enough.
    """
    if employee is None or employee.user_id == user.id or not can(user, "team.members.approve"):
        return False
    from apps.employees.hierarchy import may_decide

    return may_decide(user, employee, since)


def scope_to_user(qs, user, perm, prefix="employee__"):
    """
    Restrict a queryset of employee-owned records to what `user` may see:
    everything with the company-wide `perm`, own + team with "team.members.view",
    otherwise only their own records.
    """
    if can(user, perm):
        return qs
    own = Q(**{f"{prefix}user": user})
    if can(user, "team.members.view"):
        return qs.filter(own | managed_employees_q(user, prefix)).distinct()
    return qs.filter(own)


def can_manage_employee(user, employee, perm):
    """True if `user` may approve / act on records of `employee` (company-wide `perm`, or team approval)."""
    if can(user, perm):
        return True
    if employee is None or employee.user_id == user.id or not can(user, "team.members.approve"):
        return False
    from apps.employees.models import Employee

    return Employee.objects.filter(pk=employee.pk).filter(managed_employees_q(user)).exists()


def can_view_employee(user, employee, perm):
    """True if `user` may see records of `employee` (self, company-wide `perm`, or their team)."""
    if employee is None:
        return False
    if employee.user_id == user.id or can(user, perm):
        return True
    if not can(user, "team.members.view"):
        return False
    from apps.employees.models import Employee

    return Employee.objects.filter(pk=employee.pk).filter(managed_employees_q(user)).exists()


# ─── DRF permission classes ───────────────────────────────────────────────────

_cache = {}


def require(*codes, read=None):
    """
    Permission class requiring any of `codes`.

    `read` relaxes safe (GET) requests: "any" = any signed-in user,
    or a tuple of codes, any of which suffices for reading.
    """
    key = (codes, read if not isinstance(read, list) else tuple(read))
    if key in _cache:
        return _cache[key]

    class _Require(BasePermission):
        message = "You do not have permission to perform this action."

        def has_permission(self, request, view):
            user = request.user
            if not (user and user.is_authenticated):
                return False
            if read is not None and request.method in SAFE_METHODS:
                return read == "any" or can_any(user, *read)
            return can_any(user, *codes)

    _Require.__name__ = "Require_" + "_".join(c.replace(".", "_") for c in codes)
    _cache[key] = _Require
    return _Require


_WRITE_ACTIONS = {"create": "create", "update": "edit", "partial_update": "edit", "destroy": "delete"}


def require_actions(read=None, create=None, edit=None, delete=None, **custom):
    """
    Permission class choosing the required codes by the viewset action:
    list / retrieve → `read`, create → `create`, update → `edit`, destroy → `delete`,
    and any custom @action by its name (e.g. `settle=("assets.cash.settle",)`).
    Each value is a code, a tuple of codes (any suffices), or "any" (any signed-in user).
    An action with no entry is refused.
    """
    as_tuple = lambda v: v if v is None or v == "any" or isinstance(v, tuple) else (v,)  # noqa: E731
    table = {"read": as_tuple(read), "create": as_tuple(create), "edit": as_tuple(edit), "delete": as_tuple(delete)}
    table.update({k: as_tuple(v) for k, v in custom.items()})

    class _RequireActions(BasePermission):
        message = "You do not have permission to perform this action."

        def has_permission(self, request, view):
            user = request.user
            if not (user and user.is_authenticated):
                return False
            name = getattr(view, "action", None)
            if name in table:
                codes = table[name]
            elif name in ("list", "retrieve", "metadata") or (name is None and request.method in SAFE_METHODS):
                codes = table["read"]
            else:
                codes = table.get(_WRITE_ACTIONS.get(name, ""))
            if codes is None:
                return False
            return codes == "any" or can_any(user, *codes)

    return _RequireActions


class IsSuperAdmin(BasePermission):
    """Allows access only to Super Admins."""

    message = "Super Admin privileges required."

    def has_permission(self, request, view):
        return is_super_admin(request.user)


class IsEmployee(BasePermission):
    """Any authenticated user."""

    message = "Employee access required."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)


class IsOwnerOr(BasePermission):
    """
    Object-level: the owner of the record, or a user with the view's `owner_or_perm`.
    List access must be restricted separately via get_queryset().
    """

    message = "You can only access your own records."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        perms = getattr(view, "owner_or_perm", ())
        if can_any(request.user, *([perms] if isinstance(perms, str) else perms)):
            return True
        if hasattr(obj, "employee"):
            return obj.employee.user_id == request.user.id
        if hasattr(obj, "user"):
            return obj.user_id == request.user.id
        return False
