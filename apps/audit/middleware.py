"""Captures request metadata for the audit trail."""

from . import context


def client_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


class AuditContextMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        context.clear()
        context.set_request_meta(client_ip(request), request.META.get("HTTP_USER_AGENT", "")[:255])
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            # Session-authenticated requests (Django admin)
            context.set_current_user(user)
        try:
            return self.get_response(request)
        finally:
            context.clear()
