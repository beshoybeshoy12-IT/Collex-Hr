"""
Custom exception handler for consistent API error responses.

All errors follow the format:
{
    "success": false,
    "detail": "Human-readable message",      # kept for older clients
    "error": {
        "code": "ERROR_CODE",
        "message": "Human-readable message",
        "details": { ... }
    }
}
"""

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.exceptions import APIException
from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    """Wrap DRF exceptions in a consistent error envelope."""
    if isinstance(exc, DjangoValidationError):
        exc = exceptions.ValidationError(
            exc.message_dict if hasattr(exc, "error_dict") else exc.messages
        )

    response = exception_handler(exc, context)

    if response is not None:
        from .error_language import request_language, translate

        lang = request_language(context.get("request"))  # the dashboard's language (Accept-Language)
        message = translate(_get_error_message(exc), lang)
        response.data = {
            "success": False,
            "detail": message,
            "error": {
                "code": _get_error_code(exc),
                "message": message,
                "details": translate(response.data, lang),
            },
        }

    return response


def _get_error_code(exc):
    """Map exception type to a machine-readable error code."""
    if isinstance(exc, Http404):
        return "NOT_FOUND"
    if isinstance(exc, DjangoPermissionDenied):
        return "PERMISSION_DENIED"
    if hasattr(exc, "get_codes"):
        codes = exc.get_codes()
        if isinstance(codes, str):
            return codes.upper()
    if hasattr(exc, "default_code"):
        return str(exc.default_code).upper()
    return "UNKNOWN_ERROR"


def _first_message(detail):
    """Dig the first human-readable string out of a nested DRF error detail."""
    if isinstance(detail, str):
        return detail
    if isinstance(detail, list) and detail:
        return _first_message(detail[0])
    if isinstance(detail, dict) and detail:
        field, value = next(iter(detail.items()))
        msg = _first_message(value)
        if field in ("non_field_errors", "detail"):
            return msg
        return f"{field}: {msg}"
    return None


def _get_error_message(exc):
    """Extract a human-readable error message."""
    if isinstance(exc, Http404):
        return "Not found."
    if hasattr(exc, "detail"):
        msg = _first_message(exc.detail)
        if msg:
            return str(msg)
    return str(exc) or "An error occurred."


# ─── Custom Exceptions ────────────────────────────────────────────────────────


class PayrollCalculationError(APIException):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    default_detail = "An error occurred during payroll calculation."
    default_code = "PAYROLL_CALCULATION_ERROR"


class BiometricSyncError(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "Failed to sync with biometric device."
    default_code = "BIOMETRIC_SYNC_ERROR"


class AttendanceValidationError(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Attendance record validation failed."
    default_code = "ATTENDANCE_VALIDATION_ERROR"


class InsufficientLeaveBalance(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Insufficient leave balance."
    default_code = "INSUFFICIENT_LEAVE_BALANCE"


class PunchRejected(APIException):
    """A mobile check-in/out was refused (outside geofence, unknown device, …)."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Attendance punch rejected."
    default_code = "PUNCH_REJECTED"

    def __init__(self, detail=None, code=None, reason=None):
        super().__init__(detail, code)
        self.reason = reason or code or "REJECTED"


class WorkflowError(APIException):
    """An approval workflow action is not allowed in the current state."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "This action is not allowed in the current state."
    default_code = "WORKFLOW_ERROR"


class NoEmployeeProfile(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "Your account is not linked to an employee profile."
    default_code = "NO_EMPLOYEE_PROFILE"
