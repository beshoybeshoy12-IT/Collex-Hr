from django.contrib import admin

from .models import Announcement, Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("user", "title", "category", "is_read", "push_sent", "created_at")
    list_filter = ("category", "is_read", "push_sent")
    search_fields = ("user__email", "title")


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ("title", "audience", "is_pinned", "publish_at", "expires_at", "notified")
    list_filter = ("audience", "is_pinned")
    filter_horizontal = ("departments",)
