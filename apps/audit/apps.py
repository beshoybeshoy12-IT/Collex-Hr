from django.apps import AppConfig


class AuditConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.audit"
    verbose_name = "Audit Trail"

    def ready(self):
        from . import schema  # noqa: F401  (registers the OpenAPI auth extension)
        from .services import connect_signals

        connect_signals()
