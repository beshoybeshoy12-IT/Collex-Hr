"""Tell drf-spectacular that our JWT authentication is plain Bearer JWT."""

from drf_spectacular.contrib.rest_framework_simplejwt import SimpleJWTScheme


class AuditedJWTScheme(SimpleJWTScheme):
    target_class = "apps.audit.authentication.AuditedJWTAuthentication"
    name = "jwtAuth"
