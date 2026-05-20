"""Views for Attendance — thin views delegating to the Service Layer."""
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db import models

from apps.core.permissions import IsDepartmentManager, IsHRManager
from apps.employees.models import Employee

from .models import AttendanceRecord, BiometricDevice
from .serializers import AttendanceRecordSerializer, MonthlySummarySerializer, BiometricDeviceSerializer
from .services import AttendanceService, BiometricService


from django_filters import rest_framework as filters

class AttendanceFilter(filters.FilterSet):
    from_date = filters.DateFilter(field_name="date", lookup_expr="gte")
    to_date = filters.DateFilter(field_name="date", lookup_expr="lte")

    class Meta:
        model = AttendanceRecord
        fields = ["employee", "date", "status", "is_late_entry"]

@extend_schema(tags=["Attendance"])
class AttendanceViewSet(viewsets.ModelViewSet):
    serializer_class = AttendanceRecordSerializer
    permission_classes = [IsDepartmentManager]
    filterset_class = AttendanceFilter
    search_fields = ["employee__employee_id", "employee__user__first_name"]
    ordering_fields = ["date", "status"]

    def get_queryset(self):
        qs = AttendanceRecord.objects.select_related("employee__user")
        user = self.request.user
        if user.role == "EMPLOYEE":
            qs = qs.filter(employee__user=user)
        elif user.role == "DEPT_MANAGER":
            profile = getattr(user, "employee_profile", None)
            if profile:
                subordinate_ids = profile.direct_reports.values_list('id', flat=True)
                qs = qs.filter(models.Q(employee_id__in=subordinate_ids) | models.Q(employee=profile))
        return qs

    @action(detail=False, methods=["get"], url_path="monthly-summary/(?P<emp_id>[^/.]+)/(?P<year>\\d{4})/(?P<month>\\d{1,2})")
    def monthly_summary(self, request, emp_id, year, month):
        """Get monthly attendance summary for an employee."""
        try:
            employee = Employee.objects.get(employee_id=emp_id)
        except Employee.DoesNotExist:
            return Response({"error": "Employee not found"}, status=status.HTTP_404_NOT_FOUND)
        service = AttendanceService()
        summary = service.get_employee_monthly_summary(employee, int(year), int(month))
        serializer = MonthlySummarySerializer(summary)
        return Response({"success": True, "data": serializer.data})


@extend_schema(tags=["Biometrics"])
class BiometricDeviceViewSet(viewsets.ModelViewSet):
    queryset = BiometricDevice.objects.all()
    serializer_class = BiometricDeviceSerializer
    permission_classes = [IsHRManager]

    @action(detail=True, methods=["post"], url_path="sync")
    def sync(self, request, pk=None):
        """Manually trigger sync for a specific device."""
        device = self.get_object()
        service = BiometricService()
        result = service.sync_device(device)
        return Response(result)

    @action(detail=False, methods=["post"], url_path="sync-all")
    def sync_all(self, request):
        """Trigger sync for all active devices."""
        service = BiometricService()
        result = service.sync_all_devices()
        return Response(result)
