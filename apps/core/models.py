"""
Base models providing common fields for all HRMS models.

Every model in the system inherits from TimeStampedModel to get
consistent created_at / updated_at tracking.
"""

import uuid

from django.conf import settings
from django.db import models


class TimeStampedModel(models.Model):
    """Abstract base model with UUID primary key, timestamps, and audit logs."""

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        help_text="Unique identifier (UUID v4)",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="%(app_label)s_%(class)s_created",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="%(app_label)s_%(class)s_updated",
    )

    class Meta:
        abstract = True
        ordering = ["-created_at"]

    def __str__(self):
        return str(self.id)


class SoftDeleteModel(TimeStampedModel):
    """
    Abstract model supporting soft-delete pattern.

    Records are never truly deleted — they're flagged as inactive.
    Use `objects` for active records, `all_objects` for everything.
    """

    is_active = models.BooleanField(default=True, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        abstract = True

    def soft_delete(self):
        """Mark this record as deleted without removing from the database."""
        from django.utils import timezone

        self.is_active = False
        self.deleted_at = timezone.now()
        self.save(update_fields=["is_active", "deleted_at", "updated_at"])

    def restore(self):
        """Restore a soft-deleted record."""
        self.is_active = True
        self.deleted_at = None
        self.save(update_fields=["is_active", "deleted_at", "updated_at"])


class SystemSettings(TimeStampedModel):
    """
    Company-wide display preferences (single row — use SystemSettings.load()).
    The web dashboard, the mobile app and the PDFs all read them.
    """

    TIME_24H = "24h"
    TIME_12H = "12h"
    TIME_FORMATS = [(TIME_24H, "24-hour (14:30)"), (TIME_12H, "12-hour (2:30 PM)")]

    time_format = models.CharField(max_length=3, choices=TIME_FORMATS, default=TIME_24H)
    # a request waiting this long at one manager may also be decided by the next head up
    # (only when switched on, and only for units with Department.escalation_enabled)
    approval_escalation_enabled = models.BooleanField(default=True)
    approval_escalation_hours = models.PositiveSmallIntegerField(default=48)
    # on every report, form and letter (Arabic documents use the Arabic name, English ones the English)
    company_name_ar = models.CharField(max_length=150, blank=True)
    company_name_en = models.CharField(max_length=150, blank=True)
    logo = models.ImageField(upload_to="branding/", null=True, blank=True)

    class Meta:
        db_table = "core_system_settings"
        verbose_name = "System settings"
        verbose_name_plural = "System settings"

    @classmethod
    def load(cls):
        obj = cls.objects.order_by("created_at").first()
        return obj or cls.objects.create()
