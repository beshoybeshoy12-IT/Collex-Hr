"""
Custom exception handler for consistent API error responses.

All errors follow the format:
{
    "success": false,
    "error": {
        "code": "ERROR_CODE",
        "message": "Human-readable message",
        "details": { ... }
    }
}
"""

from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    """Wrap DRF exceptions in a consistent error envelope."""
    response = exception_handler(exc, context)

    if response is not None:
        error_payload = {
            "success": False,
            "error": {
                "code": _get_error_code(exc),
                "message": _get_error_message(exc),
                "details": response.data,
            },
        }
        response.data = error_payload

    return response


def _get_error_code(exc):
    """Map exception type to a machine-readable error code."""
    if hasattr(exc, "default_code"):
        return exc.default_code.upper()
    return "UNKNOWN_ERROR"


def _get_error_message(exc):
    """Extract a human-readable error message."""
    if hasattr(exc, "detail"):
        if isinstance(exc.detail, str):
            return exc.detail
        if isinstance(exc.detail, list):
            return exc.detail[0] if exc.detail else "An error occurred."
    return str(exc)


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
