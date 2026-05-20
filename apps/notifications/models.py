from django.db import models
from django.conf import settings
from apps.core.models import TimeStampedModel

class Notification(TimeStampedModel):
    """Simple notification system for users."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    title = models.CharField(max_length=255)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    link = models.CharField(max_length=255, blank=True, null=True, help_text="Relative URL to redirect to")
    
    class Meta:
        db_table = "notifications_notification"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.email} | {self.title} | {'Read' if self.is_read else 'Unread'}"
