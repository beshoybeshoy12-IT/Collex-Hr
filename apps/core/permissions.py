"""
Role-Based Access Control (RBAC) Permission Classes.

Defines four role tiers:
  1. SuperAdmin   — Full system access
  2. HR_Manager   — HR operations (employees, payroll, attendance)
  3. Dept_Manager — Department-scoped access
  4. Employee     — Self-service only
"""

from rest_framework.permissions import BasePermission


class IsSuperAdmin(BasePermission):
    """Allows access only to SuperAdmin users."""

    message = "SuperAdmin privileges required."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == "SUPER_ADMIN"
        )


class IsHRManager(BasePermission):
    """Allows access to HR Managers and above."""

    message = "HR Manager privileges required."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role in ("SUPER_ADMIN", "HR_MANAGER")
        )


class IsDepartmentManager(BasePermission):
    """Allows access to Department Managers and above."""

    message = "Department Manager privileges required."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role
            in ("SUPER_ADMIN", "HR_MANAGER", "DEPT_MANAGER")
        )


class IsEmployee(BasePermission):
    """Allows access to any authenticated employee (all roles)."""

    message = "Employee access required."

    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated


class IsOwnerOrHR(BasePermission):
    """
    Object-level permission: allows if the user owns the object OR is HR+.

    The object must have an `employee` or `user` field pointing to the user.
    """

    message = "You can only access your own records unless you are HR staff."

    def has_object_permission(self, request, view, obj):
        if request.user.role in ("SUPER_ADMIN", "HR_MANAGER"):
            return True

        # Check common ownership fields
        if hasattr(obj, "employee"):
            return obj.employee.user == request.user
        if hasattr(obj, "user"):
            return obj.user == request.user

        return False


class IsDepartmentMember(BasePermission):
    """
    Object-level permission: Department Managers can only access records
    within their department.
    """

    message = "You can only access records within your department."

    def has_object_permission(self, request, view, obj):
        if request.user.role in ("SUPER_ADMIN", "HR_MANAGER"):
            return True

        if request.user.role == "DEPT_MANAGER":
            user_dept = getattr(request.user, "employee_profile", None)
            if user_dept and hasattr(obj, "employee"):
                return obj.employee.department == user_dept.department
            if hasattr(obj, "department"):
                return obj.department == user_dept.department

        return False
