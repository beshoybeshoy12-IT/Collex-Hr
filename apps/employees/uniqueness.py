"""
Who already uses an employee code / e-mail / mobile number / national ID / biometric ID.
The code, the e-mail and the mobile number are also sign-in names (apps.accounts.identity).

Archived (soft-deleted) employees count: their values stay reserved, and HR is
told so they can restore the employee instead of creating a duplicate.
Codes and e-mails compare case-insensitively.
"""

from django.contrib.auth import get_user_model

from .models import Employee

FIELDS = ("employee_id", "email", "phone", "national_id", "biometric_id")

MESSAGES = {
    "employee_id": "This employee code is already used by {owner}.",
    "email": "This e-mail is already used by {owner}.",
    "phone": "This mobile number is already used by {owner}.",
    "national_id": "This national ID is already registered for {owner}.",
    "biometric_id": "This biometric ID is already assigned to {owner}.",
}


def _describe(employee=None, user=None):
    if employee is not None:
        return {
            "taken": True,
            "employee": str(employee.id),
            "name": employee.full_name,
            "code": employee.employee_id,
            "archived": not employee.is_active,
        }
    return {"taken": True, "employee": None, "name": user.get_full_name() or user.email, "code": None,
            "archived": False}


def find(field: str, value, exclude=None):
    """None if free, else who holds it. `exclude`: the employee being edited."""
    value = (value or "").strip()
    if not value:
        return None
    employees = Employee.objects.select_related("user")
    if exclude is not None:
        employees = employees.exclude(pk=exclude.pk)
    if field == "email":
        users = get_user_model().objects.filter(email__iexact=value)
        if exclude is not None:
            users = users.exclude(pk=exclude.user_id)
        user = users.first()
        if user is None:
            return None
        return _describe(employees.filter(user=user).first(), user)
    if field == "phone":
        from apps.accounts.identity import employees_with_phone

        same = employees_with_phone(value, exclude)
        return _describe(same[0]) if same else None
    lookup = {"employee_id": "employee_id__iexact"}.get(field, field)
    employee = employees.filter(**{lookup: value}).first()
    return _describe(employee) if employee is not None else None


def message(field, holder):
    owner = f"{holder['name']} ({holder['code']})" if holder.get("code") else holder["name"]
    text = MESSAGES[field].format(owner=owner)
    if holder.get("archived"):
        text += " The employee is archived; restore them instead of adding a new one."
    return text
