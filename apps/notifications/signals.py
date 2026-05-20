from django.db.models.signals import post_save
from django.dispatch import receiver
from apps.leaves.models import LeaveRequest
from .models import Notification

@receiver(post_save, sender=LeaveRequest)
def leave_request_status_notification(sender, instance, created, **kwargs):
    """Notify employee when leave request status changes."""
    if not created:
        # Check if status has changed (simplified check for this demo)
        status_labels = dict(LeaveRequest.Status.choices)
        status_label = status_labels.get(instance.status, instance.status)
        
        Notification.objects.create(
            user=instance.employee.user,
            title="Leave Request Update",
            message=f"Your leave request from {instance.start_date} has been marked as: {status_label}.",
            link=f"/dashboard/leaves"
        )
