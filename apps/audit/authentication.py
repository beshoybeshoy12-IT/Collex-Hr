"""JWT authentication that also records the user for the audit trail."""

from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication

from . import context


class AuditedJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        result = super().authenticate(request)
        if result is not None:
            user, token = result
            # a session opened on the web or in the app ends once HR closes that side
            from apps.core.access import has_app_access, has_web_access

            client = token.get("client")
            if (client == "web" and not has_web_access(user)) or (client == "app" and not has_app_access(user)):
                raise AuthenticationFailed("Sign-in is not allowed here for this account.", code="access_closed")
            context.set_current_user(user)
        return result
