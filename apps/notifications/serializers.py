from rest_framework import serializers

from .models import Announcement, Notification


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "title", "message", "category", "is_read", "read_at", "link", "data", "created_at"]
        read_only_fields = fields


class AnnouncementSerializer(serializers.ModelSerializer):
    is_read = serializers.SerializerMethodField()
    created_by_name = serializers.CharField(source="created_by.get_full_name", read_only=True, default=None)

    class Meta:
        model = Announcement
        fields = [
            "id", "title", "body", "audience", "departments", "is_pinned",
            "publish_at", "expires_at", "attachment", "send_push", "notify_web",
            "is_read", "created_by_name", "created_at",
        ]
        read_only_fields = ["id", "is_read", "created_by_name", "created_at"]

    def get_is_read(self, obj) -> bool:
        request = self.context.get("request")
        if not request:
            return False
        read_ids = self.context.get("read_ids")
        if read_ids is not None:
            return obj.id in read_ids
        return obj.reads.filter(user=request.user).exists()

    def validate(self, attrs):
        audience = attrs.get("audience", getattr(self.instance, "audience", Announcement.Audience.ALL))
        departments = attrs.get("departments")
        if audience == Announcement.Audience.DEPARTMENTS and departments is not None and not departments:
            raise serializers.ValidationError({"departments": "Select at least one department."})
        return attrs
