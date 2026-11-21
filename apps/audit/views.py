"""Read-only audit trail API (HR only)."""

from django_filters import rest_framework as filters
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, viewsets

from apps.core.permissions import require

from .models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source="actor.get_full_name", read_only=True, default=None)
    actor_email = serializers.CharField(source="actor.email", read_only=True, default=None)

    class Meta:
        model = AuditLog
        fields = [
            "id", "timestamp", "actor", "actor_name", "actor_email", "action",
            "model", "object_id", "object_repr", "changes", "message", "ip_address",
        ]


class AuditLogFilter(filters.FilterSet):
    from_date = filters.DateFilter(field_name="timestamp", lookup_expr="date__gte")
    to_date = filters.DateFilter(field_name="timestamp", lookup_expr="date__lte")

    class Meta:
        model = AuditLog
        fields = ["actor", "action", "model", "object_id"]


@extend_schema(tags=["Audit"])
class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AuditLogSerializer
    permission_classes = [require("reports.audit.view")]
    queryset = AuditLog.objects.select_related("actor")
    filterset_class = AuditLogFilter
    search_fields = ["object_repr", "message", "actor__email"]
