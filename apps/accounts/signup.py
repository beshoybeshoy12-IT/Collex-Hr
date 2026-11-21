"""
Account requests (تسجيل حساب): someone fills their details and a password; the
request waits for HR. HR accepts it by adding the employee from it (one place
creates people: Employees → add employee) or rejects it. Signing in while it
waits says so; after a rejection, too.
"""

from django.contrib.auth.hashers import check_password, make_password
from django.db import transaction
from django.utils import timezone

from .identity import employees_with_phone, phone_key
from .models import SignupRequest, User

Status = SignupRequest.Status


def taken(field, value, exclude=None):
    """A message if an employee or an open request already uses this phone / e-mail / national ID."""
    from apps.employees.models import Employee

    value = (value or "").strip()
    if not value:
        return None
    open_requests = SignupRequest.objects.filter(status=Status.PENDING)
    if exclude is not None:
        open_requests = open_requests.exclude(pk=exclude.pk)
    if field == "phone_number":
        key = phone_key(value)
        if employees_with_phone(value) or any(phone_key(r.phone_number) == key for r in open_requests):
            return "This mobile number is already registered."
    elif field == "email":
        if User.objects.filter(email__iexact=value).exists() or open_requests.filter(email__iexact=value).exists():
            return "This e-mail is already registered."
    elif field == "national_id":
        if Employee.objects.filter(national_id=value).exists() or open_requests.filter(national_id=value).exists():
            return "This national ID is already registered."
    return None


@transaction.atomic
def submit(data, channel, ip=None):
    from apps.notifications.services import Category, notify_hr

    req = SignupRequest.objects.create(
        first_name=data["first_name"].strip(), last_name=data["last_name"].strip(),
        phone_number=data["phone_number"], email=(data.get("email") or "").strip(),
        national_id=data.get("national_id") or "", job_note=(data.get("job_note") or "").strip(),
        password_hash=make_password(data["password"]), channel=channel, ip_address=ip,
    )
    notify_hr(
        "New account request",
        f"{req.full_name} ({req.phone_number}) asked for an account{': ' + req.job_note if req.job_note else ''}.",
        perm="employees.files.create", category="SYSTEM", link="/dashboard/employees",
        data={"type": "signup_request", "id": str(req.id)},
    )
    return req


def state_for_login(identifier, password, client):
    """PENDING / REJECTED when these sign-in details belong to a request (not an account yet); else None."""
    ident = (identifier or "").strip()
    if not ident or not password:
        return None
    qs = SignupRequest.objects.filter(status__in=[Status.PENDING, Status.REJECTED], channel=client)
    if "@" in ident:
        candidates = qs.filter(email__iexact=ident)
    else:
        key = phone_key(ident)
        candidates = [r for r in qs if phone_key(r.phone_number) == key]
    for r in candidates:
        if check_password(password, r.password_hash):
            return r.status
    return None


@transaction.atomic
def reject(req, user, note=""):
    from apps.core.exceptions import WorkflowError

    req = SignupRequest.objects.select_for_update().get(pk=req.pk)
    if req.status != Status.PENDING:
        raise WorkflowError("This request was already reviewed.")
    req.status, req.reviewed_by, req.reviewed_at, req.review_note = Status.REJECTED, user, timezone.now(), (note or "")[:500]
    req.save()
    return req


def accept(req, employee, user):
    """Called when the employee is added from the request."""
    req.status, req.reviewed_by, req.reviewed_at, req.employee = Status.APPROVED, user, timezone.now(), employee
    req.save()
