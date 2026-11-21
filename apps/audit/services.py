"""Audit logging helpers + model signal wiring."""

import logging

from django.apps import apps as django_apps
from django.db.models.signals import post_delete, post_save, pre_save

from . import context
from .models import AuditLog

logger = logging.getLogger(__name__)

# Models whose every change is recorded.
TRACKED_MODELS = [
    "accounts.User",
    "accounts.MobileDevice",
    "accounts.AccessRole",
    "employees.Employee",
    "employees.Department",
    "employees.EmployeeDocument",
    "attendance.AttendanceRecord",
    "attendance.Shift",
    "attendance.ShiftAssignment",
    "attendance.WorkLocation",
    "attendance.Holiday",
    "payroll.EmployeeSalary",
    "payroll.SalaryStructure",
    "payroll.SalaryComponent",
    "payroll.PayrollRun",
    "payroll.Loan",
    "payroll.PayrollPolicy",
    "payroll.PayrollSettings",
    "core.SystemSettings",
    "leaves.LeaveRequest",
    "leaves.LeaveBalance",
    "hr_requests.EmployeeRequest",
]

IGNORED_FIELDS = {"created_at", "updated_at", "created_by", "updated_by", "last_login", "last_seen_at"}
SECRET_FIELDS = {"password", "fcm_token"}
MASKED_FIELDS = {"bank_account_number", "national_id"}


def _value(instance, field):
    value = field.value_from_object(instance)
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if hasattr(value, "name"):  # FieldFile
        return value.name or None
    return str(value)


def _snapshot(instance):
    data = {}
    for field in instance._meta.concrete_fields:
        if field.name in IGNORED_FIELDS:
            continue
        data[field.attname] = _value(instance, field)
    return data


def _diff(old, new):
    changes = {}
    for key, new_val in new.items():
        old_val = old.get(key)
        if old_val != new_val:
            name = key[:-3] if key.endswith("_id") else key
            if name in SECRET_FIELDS:
                changes[name] = ["***", "***"]
            elif name in MASKED_FIELDS:
                changes[name] = ["(hidden)", "(changed)"]
            else:
                changes[key] = [old_val, new_val]
    return changes


def log(action, instance=None, *, model=None, object_id=None, changes=None, message="", actor=None):
    """Write one audit entry. Never raises — auditing must not break business flows."""
    try:
        AuditLog.objects.create(
            actor=actor or context.get_current_user(),
            action=action,
            model=model or instance._meta.label,
            object_id=str(object_id or instance.pk),
            object_repr=str(instance)[:255] if instance is not None else "",
            changes=changes or {},
            message=message[:255],
            ip_address=context.get_current_ip(),
            user_agent=context.get_current_agent(),
        )
    except Exception:  # pragma: no cover - defensive
        logger.exception("Failed to write audit log")


# ─── Signal handlers ──────────────────────────────────────────────────────────


def _pre_save(sender, instance, raw=False, **kwargs):
    if raw or instance._state.adding:
        instance._audit_old = None
        return
    try:
        old = sender._base_manager.get(pk=instance.pk)
        instance._audit_old = _snapshot(old)
    except sender.DoesNotExist:
        instance._audit_old = None


def _post_save(sender, instance, created, raw=False, **kwargs):
    if raw:
        return
    new = _snapshot(instance)
    if created:
        log(AuditLog.Action.CREATE, instance, changes={k: [None, v] for k, v in new.items() if v not in (None, "")})
        return
    old = getattr(instance, "_audit_old", None) or {}
    changes = _diff(old, new)
    if changes:
        log(AuditLog.Action.UPDATE, instance, changes=changes)


def _post_delete(sender, instance, **kwargs):
    log(AuditLog.Action.DELETE, instance)


def _fill_created_updated_by(sender, instance, raw=False, **kwargs):
    """Populate TimeStampedModel.created_by / updated_by from the request user."""
    if raw:
        return
    user = context.get_current_user()
    if user is None:
        return
    if hasattr(instance, "updated_by_id"):
        instance.updated_by = user
    if instance._state.adding and hasattr(instance, "created_by_id") and instance.created_by_id is None:
        instance.created_by = user


def connect_signals():
    from apps.core.models import TimeStampedModel

    for model in django_apps.get_models():
        if issubclass(model, TimeStampedModel):
            pre_save.connect(_fill_created_updated_by, sender=model, dispatch_uid=f"audit_by_{model._meta.label}")

    for label in TRACKED_MODELS:
        try:
            model = django_apps.get_model(label)
        except LookupError:
            continue
        uid = f"audit_{label}"
        pre_save.connect(_pre_save, sender=model, dispatch_uid=f"{uid}_pre")
        post_save.connect(_post_save, sender=model, dispatch_uid=f"{uid}_post")
        post_delete.connect(_post_delete, sender=model, dispatch_uid=f"{uid}_del")
