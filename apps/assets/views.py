"""Views for Asset Management."""
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from apps.core.permissions import IsHRManager
from .models import AssetCategory, Asset, AssetAssignment
from .serializers import AssetCategorySerializer, AssetSerializer, AssetAssignmentSerializer


@extend_schema(tags=["Assets"])
class AssetCategoryViewSet(viewsets.ModelViewSet):
    serializer_class = AssetCategorySerializer
    permission_classes = [IsHRManager]
    queryset = AssetCategory.objects.all()
    search_fields = ["name"]


@extend_schema(tags=["Assets"])
class AssetViewSet(viewsets.ModelViewSet):
    serializer_class = AssetSerializer
    permission_classes = [IsHRManager]
    queryset = Asset.objects.select_related("category").all()
    filterset_fields = ["category", "status", "condition"]
    search_fields = ["name", "asset_tag", "serial_number"]


@extend_schema(tags=["Assets"])
class AssetAssignmentViewSet(viewsets.ModelViewSet):
    serializer_class = AssetAssignmentSerializer
    permission_classes = [IsHRManager]
    filterset_fields = ["employee", "asset", "is_current"]

    def get_queryset(self):
        return AssetAssignment.objects.select_related("asset", "employee__user")

    def perform_create(self, serializer):
        assignment = serializer.save(assigned_by=self.request.user)
        # Mark asset as assigned
        asset = assignment.asset
        asset.status = Asset.Status.ASSIGNED
        asset.save(update_fields=["status", "updated_at"])
