"""
Who is signing in. One account answers to three names: its e-mail, the
employee code, or the employee's mobile number. Used by login and by
"forgot password".
"""

import re

from django.contrib.auth import get_user_model
from django.db.models import Q
from django.contrib.auth.backends import ModelBackend


def phone_key(value) -> str:
    """An Egyptian mobile number in any spelling (+20, 0020, spaces, dashes) → 01XXXXXXXXX."""
    digits = re.sub(r"\D", "", value or "")
    if digits.startswith("0020"):
        digits = "0" + digits[4:]
    elif digits.startswith("20") and len(digits) == 12:
        digits = "0" + digits[2:]
    elif digits.startswith("1") and len(digits) == 10:
        digits = "0" + digits
    return digits


def employees_with_phone(value, exclude=None):
    """Active-or-archived employees whose mobile number is `value` (any spelling)."""
    from apps.employees.models import Employee

    key = phone_key(value)
    if len(key) < 8:
        return []
    employees = Employee.objects.select_related("user").exclude(phone_number="")
    if exclude is not None:
        employees = employees.exclude(pk=exclude.pk)
    return [e for e in employees if phone_key(e.phone_number) == key]


def find_user(identifier):
    """The account an e-mail, employee code or mobile number names; None if none (or several)."""
    from apps.employees.models import Employee

    ident = (identifier or "").strip()
    if not ident:
        return None
    if "@" in ident:
        return get_user_model().objects.filter(email__iexact=ident).first()
    from apps.employees.models import parse_employee_number

    number = parse_employee_number(ident)
    by_code = Employee.objects.select_related("user").filter(
        Q(employee_id__iexact=ident) | Q(employee_id=number or ident), is_active=True).first()
    if by_code is not None:
        return by_code.user
    by_phone = [e for e in employees_with_phone(ident) if e.is_active]
    return by_phone[0].user if len(by_phone) == 1 else None


class IdentifierBackend(ModelBackend):
    """Django's backend, but the "e-mail" typed at login may also be an employee code or a mobile number."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        user = find_user(kwargs.get(get_user_model().USERNAME_FIELD) or username)
        if user is None:
            get_user_model()().set_password(password)  # same work as a real check: no timing hint
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
