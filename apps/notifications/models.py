from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.models import TimeStampedModel


class Notification(TimeStampedModel):
    """In-app notification (also pushed to the user's phones when FCM is configured)."""

    class Category(models.TextChoices):
        LEAVE = "LEAVE", "Leave"
        REQUEST = "REQUEST", "Request"
        ATTENDANCE = "ATTENDANCE", "Attendance"
        PAYROLL = "PAYROLL", "Payroll"
        ANNOUNCEMENT = "ANNOUNCEMENT", "Announcement"
        DOCUMENT = "DOCUMENT", "Document"
        DEVICE = "DEVICE", "Device"
        PERFORMANCE = "PERFORMANCE", "Performance"
        CELEBRATION = "CELEBRATION", "Celebration"
        ASSET = "ASSET", "Asset"
        SYSTEM = "SYSTEM", "System"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    title = models.CharField(max_length=255)
    message = models.TextField()
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.SYSTEM, db_index=True)
    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)
    link = models.CharField(max_length=255, blank=True, null=True, help_text="Relative URL to redirect to (web)")
    data = models.JSONField(
        default=dict,
        blank=True,
        help_text='Deep-link payload for the mobile app, e.g. {"type": "leave_request", "id": "..."}',
    )
    push_sent = models.BooleanField(default=False)

    class Meta:
        db_table = "notifications_notification"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "is_read"])]

    def __str__(self):
        return f"{self.user.email} | {self.title} | {'Read' if self.is_read else 'Unread'}"


class Announcement(TimeStampedModel):
    """Company-wide or department-targeted announcement."""

    class Audience(models.TextChoices):
        ALL = "ALL", "All employees"
        DEPARTMENTS = "DEPARTMENTS", "Selected departments"

    title = models.CharField(max_length=255)
    body = models.TextField()
    audience = models.CharField(max_length=20, choices=Audience.choices, default=Audience.ALL)
    departments = models.ManyToManyField("employees.Department", blank=True, related_name="announcements")
    is_pinned = models.BooleanField(default=False)
    publish_at = models.DateTimeField(db_index=True, default=timezone.now)
    expires_at = models.DateTimeField(null=True, blank=True)
    attachment = models.FileField(upload_to="announcements/", null=True, blank=True)
    send_push = models.BooleanField(default=True)
    # also into the bell of everyone who uses the web dashboard, even outside the audience
    notify_web = models.BooleanField(default=True)
    notified = models.BooleanField(default=False, help_text="Recipients have been notified")

    class Meta:
        db_table = "notifications_announcement"
        ordering = ["-is_pinned", "-publish_at"]

    def __str__(self):
        return self.title


class AnnouncementRead(models.Model):
    announcement = models.ForeignKey(Announcement, on_delete=models.CASCADE, related_name="reads")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="announcement_reads")
    read_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "notifications_announcement_read"
        unique_together = ["announcement", "user"]
