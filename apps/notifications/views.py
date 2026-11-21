from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.permissions import no_user, require

from .announcements import notify_announcement, visible_announcements
from .models import Announcement, AnnouncementRead, Notification
from .serializers import AnnouncementSerializer, NotificationSerializer


@extend_schema(tags=["Notifications"])
class NotificationViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """The authenticated user's own notifications."""

    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["is_read", "category"]

    def get_queryset(self):
        if no_user(self):
            return Notification.objects.none()
        return Notification.objects.filter(user=self.request.user)

    @action(detail=False, methods=["get"], url_path="unread-count")
    def unread_count(self, request):
        count = self.get_queryset().filter(is_read=False).count()
        return Response({"success": True, "data": {"unread": count}})

    @action(detail=False, methods=["post"], url_path="mark-all-read")
    def mark_all_read(self, request):
        updated = self.get_queryset().filter(is_read=False).update(is_read=True, read_at=timezone.now())
        return Response({"success": True, "data": {"updated": updated}}, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="mark-read")
    def mark_read(self, request, pk=None):
        notification = self.get_object()
        if not notification.is_read:
            notification.is_read = True
            notification.read_at = timezone.now()
            notification.save(update_fields=["is_read", "read_at", "updated_at"])
        return Response({"success": True}, status=status.HTTP_200_OK)


@extend_schema(tags=["Notifications"])
class AnnouncementViewSet(viewsets.ModelViewSet):
    """Everyone reads announcements addressed to them; HR creates and manages them."""

    serializer_class = AnnouncementSerializer
    permission_classes = [require("organization.announcements.publish", read="any")]
    search_fields = ["title", "body"]

    def get_queryset(self):
        if no_user(self):
            return Announcement.objects.none()
        return visible_announcements(self.request.user).select_related("created_by").prefetch_related("departments")

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        if self.request.user.is_authenticated:
            ctx["read_ids"] = set(
                AnnouncementRead.objects.filter(user=self.request.user).values_list("announcement_id", flat=True)
            )
        return ctx

    def perform_create(self, serializer):
        ann = serializer.save()
        if ann.publish_at <= timezone.now():
            notify_announcement(ann)

    @action(detail=True, methods=["post"], url_path="mark-read", permission_classes=[IsAuthenticated])
    def mark_read(self, request, pk=None):
        AnnouncementRead.objects.get_or_create(announcement=self.get_object(), user=request.user)
        return Response({"success": True})
