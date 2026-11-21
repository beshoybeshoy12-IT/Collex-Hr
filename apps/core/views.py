"""Company-wide display settings (time format) — read by everyone, changed by organization managers."""

from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.models import SystemSettings
from apps.core.permissions import require
from apps.core.utils import _time_format_cache


class SystemSettingsSerializer(serializers.ModelSerializer):
    # the units whose late requests go up the tree (all others don't)
    escalation_unit_ids = serializers.ListField(child=serializers.UUIDField(), required=False)

    class Meta:
        model = SystemSettings
        fields = ["time_format", "approval_escalation_enabled", "approval_escalation_hours", "escalation_unit_ids",
                  "company_name_ar", "company_name_en", "has_logo", "updated_at"]
        read_only_fields = ["updated_at"]

    has_logo = serializers.SerializerMethodField()

    def get_has_logo(self, obj) -> bool:
        return bool(obj.logo)

    def to_representation(self, instance):
        from apps.employees.models import Department

        data = super().to_representation(instance)
        data["escalation_unit_ids"] = [str(pk) for pk in Department.objects.filter(escalation_enabled=True).values_list("id", flat=True)]
        return data

    def update(self, instance, validated_data):
        from apps.employees.models import Department

        ids = validated_data.pop("escalation_unit_ids", None)
        if ids is not None:
            Department.objects.filter(id__in=ids).update(escalation_enabled=True)
            Department.objects.exclude(id__in=ids).update(escalation_enabled=False)
        return super().update(instance, validated_data)


@extend_schema(tags=["Organization"], request=SystemSettingsSerializer, responses=SystemSettingsSerializer)
class SystemSettingsView(APIView):
    """`time_format`: "24h" (14:30) or "12h" (2:30 PM) — the web, the app and the PDFs follow it."""

    permission_classes = [require("organization.general.edit", read="any")]

    def get(self, request):
        return Response(SystemSettingsSerializer(SystemSettings.load()).data)

    def patch(self, request):
        serializer = SystemSettingsSerializer(SystemSettings.load(), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save(updated_by=request.user)
        _time_format_cache["value"] = None  # PDFs pick the new clock at once
        return Response(serializer.data)


LOGO_MAX_BYTES = 2 * 1024 * 1024
LOGO_MAX_SIDE = 800


@extend_schema(tags=["Organization"])
class CompanyLogoView(APIView):
    """The organization's logo on reports and letters. GET the image; POST `logo` (≤ 2 MB) to set it; DELETE."""

    permission_classes = [require("organization.general.edit", read="any")]

    def get(self, request):
        from django.http import FileResponse, Http404

        logo = SystemSettings.load().logo
        if not logo:
            raise Http404
        return FileResponse(logo.open("rb"), content_type="image/png")

    def post(self, request):
        from io import BytesIO
        from uuid import uuid4

        from django.core.files.base import ContentFile
        from PIL import Image, ImageOps

        file = request.FILES.get("logo")
        if file is None:
            raise serializers.ValidationError({"logo": "Choose the logo image."})
        if file.size > LOGO_MAX_BYTES:
            raise serializers.ValidationError({"logo": "The logo must be 2 MB or smaller."})
        try:
            img = ImageOps.exif_transpose(Image.open(file))
            img.load()
        except Exception:
            raise serializers.ValidationError({"logo": "The logo must be a PNG, JPG or WEBP image."})
        img = img.convert("RGBA")  # keeps a transparent background
        img.thumbnail((LOGO_MAX_SIDE, LOGO_MAX_SIDE), Image.LANCZOS)
        out = BytesIO()
        img.save(out, "PNG", optimize=True)
        s = SystemSettings.load()
        if s.logo:
            s.logo.delete(save=False)
        s.logo.save(f"logo-{uuid4().hex[:8]}.png", ContentFile(out.getvalue()), save=False)
        s.updated_by = request.user
        s.save()
        return Response(SystemSettingsSerializer(s).data)

    def delete(self, request):
        s = SystemSettings.load()
        if s.logo:
            s.logo.delete(save=False)
            s.logo = None
            s.updated_by = request.user
            s.save()
        return Response(SystemSettingsSerializer(s).data)


@extend_schema(tags=["Organization"])
class BrandingView(APIView):
    """
    Public: the organization's names and whether it has a logo (the login page
    shows them before anyone signs in). `version` changes when the logo does.
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        s = SystemSettings.load()
        return Response({
            "company_name_ar": s.company_name_ar, "company_name_en": s.company_name_en,
            "has_logo": bool(s.logo), "version": s.updated_at.timestamp() if s.updated_at else 0,
        })


@extend_schema(tags=["Organization"])
class BrandingLogoView(APIView):
    """Public: the organization's logo image."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        from django.http import FileResponse, Http404

        logo = SystemSettings.load().logo
        if not logo:
            raise Http404
        response = FileResponse(logo.open("rb"), content_type="image/png")
        response["Cache-Control"] = "public, max-age=300"
        return response
