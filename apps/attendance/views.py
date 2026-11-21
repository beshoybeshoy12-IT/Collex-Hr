"""Views for Attendance — thin views delegating to the Service Layer."""

from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django_filters import rest_framework as filters
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.permissions import (
    can,
    can_any,
    can_view_employee,
    managed_employees_q,
    no_user,
    require,
    scope_to_user,
)

SCHEDULE_READ = ("employees.shifts.view", "attendance.records.view", "team.members.view")
from apps.core.utils import local_today
from apps.employees.hierarchy import subtree_ids
from apps.employees.models import Employee

from .calendar import shift_for
from .models import (
    AttendanceRecord,
    BiometricDevice,
    Holiday,
    MobilePunch,
    Shift,
    ShiftAssignment,
    WorkLocation,
)
from .serializers import (
    AttendanceAdjustSerializer,
    AttendanceRecordSerializer,
    BiometricDeviceSerializer,
    HolidaySerializer,
    MobilePunchSerializer,
    MonthlySummarySerializer,
    ShiftAssignmentBulkSerializer,
    ShiftAssignmentSerializer,
    ShiftSerializer,
    WorkLocationSerializer,
)
from .services import AttendanceService, BiometricService


class AttendanceFilter(filters.FilterSet):
    from_date = filters.DateFilter(field_name="date", lookup_expr="gte")
    to_date = filters.DateFilter(field_name="date", lookup_expr="lte")
    department = filters.UUIDFilter(field_name="employee__department")

    class Meta:
        model = AttendanceRecord
        fields = ["employee", "date", "status", "is_late_entry", "is_early_exit"]


@extend_schema(tags=["Attendance"])
class AttendanceViewSet(viewsets.ModelViewSet):
    """
    Attendance records.

    - Read: everyone, scoped (own; team with team.view; all with attendance.view)
    - Create / edit / delete: attendance.manage (edits recompute late/overtime automatically)
    """

    filterset_class = AttendanceFilter
    search_fields = ["employee__employee_id", "employee__user__first_name", "employee__user__last_name"]
    ordering_fields = ["date", "status", "first_check_in"]

    def get_queryset(self):
        if no_user(self):
            return AttendanceRecord.objects.none()
        qs = AttendanceRecord.objects.select_related(
            "employee__user", "employee__department", "employee__shift"
        ).prefetch_related("breaks")
        return scope_to_user(qs, self.request.user, "attendance.records.view")

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [require("attendance.records.edit")()]
        if self.action == "team_today":
            return [require("attendance.records.view", "team.members.view")()]
        return [IsAuthenticated()]

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return AttendanceAdjustSerializer
        return AttendanceRecordSerializer

    def _adjust(self, record, data):
        AttendanceService().manual_adjust(
            record,
            check_in=data.get("first_check_in"),
            check_out=data.get("last_check_out"),
            status=data.get("status"),
            remarks=data.get("remarks"),
            user=self.request.user,
        )
        record.refresh_from_db()
        return Response(AttendanceRecordSerializer(record).data)

    def create(self, request, *args, **kwargs):
        serializer = AttendanceAdjustSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        record = AttendanceRecord.objects.create(
            employee=data["employee"], date=data["date"], shift=shift_for(data["employee"], data["date"])
        )
        response = self._adjust(record, data)
        response.status_code = status.HTTP_201_CREATED
        return response

    def update(self, request, *args, **kwargs):
        record = self.get_object()
        serializer = AttendanceAdjustSerializer(record, data=request.data, partial=kwargs.get("partial", False))
        serializer.is_valid(raise_exception=True)
        return self._adjust(record, serializer.validated_data)

    @extend_schema(parameters=[
        OpenApiParameter("emp_id", str, OpenApiParameter.PATH, description="Employee code or UUID"),
        OpenApiParameter("year", int, OpenApiParameter.PATH),
        OpenApiParameter("month", int, OpenApiParameter.PATH),
    ])
    @action(detail=False, methods=["get"], url_path="monthly-summary/(?P<emp_id>[^/.]+)/(?P<year>\\d{4})/(?P<month>\\d{1,2})")
    def monthly_summary(self, request, emp_id, year, month):
        """Monthly attendance summary for an employee (by employee code or UUID)."""
        lookup = Q(employee_id=emp_id)
        try:
            import uuid

            lookup |= Q(pk=uuid.UUID(str(emp_id)))
        except ValueError:
            pass
        employee = get_object_or_404(Employee.objects.select_related("shift"), lookup)
        user = request.user
        if not can_view_employee(user, employee, "attendance.records.view"):
            return Response({"success": False, "detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        month = int(month)
        if not 1 <= month <= 12:
            return Response({"success": False, "detail": "Invalid month."}, status=status.HTTP_400_BAD_REQUEST)
        summary = AttendanceService().get_employee_monthly_summary(employee, int(year), month)
        return Response({"success": True, "data": MonthlySummarySerializer(summary).data})

    @action(detail=False, methods=["get"], url_path="team-today")
    def team_today(self, request):
        """Today's status for every employee the caller manages (who is in, late, absent, on leave)."""
        return Response({"success": True, "data": team_today_data(request.user)})


def team_today_data(user):
    from apps.attendance.calendar import WorkCalendar, approved_leave_on

    today = local_today()
    cal = WorkCalendar(today, today)
    employees = Employee.objects.filter(is_active=True).select_related("user", "department", "shift")
    if not can(user, "attendance.records.view"):
        employees = employees.filter(managed_employees_q(user)).exclude(user=user).distinct()
    records = {r.employee_id: r for r in AttendanceRecord.objects.filter(date=today, employee__in=employees)}
    rows = []
    counts = {"present": 0, "late": 0, "not_checked_in": 0, "on_leave": 0, "day_off": 0, "checked_out": 0}
    for emp in employees:
        rec = records.get(emp.id)
        if rec and rec.first_check_in:
            state = "late" if rec.is_late_entry else "present"
            if rec.last_check_out:
                counts["checked_out"] += 1
        elif approved_leave_on(emp, today):
            state = "on_leave"
        elif not cal.is_working_day(emp, today):
            state = "day_off"
        else:
            state = "not_checked_in"
        counts[state] += 1
        rows.append({
            "employee": str(emp.id),
            "employee_code": emp.code,
            "employee_name": emp.full_name,
            "department_name": emp.department_name,
            "state": state,
            "first_check_in": rec.first_check_in if rec else None,
            "last_check_out": rec.last_check_out if rec else None,
            "late_entry_minutes": rec.late_entry_minutes if rec else 0,
        })
    return {"date": today, "counts": counts, "employees": rows}


@extend_schema(tags=["Attendance"])
class ShiftViewSet(viewsets.ModelViewSet):
    serializer_class = ShiftSerializer
    permission_classes = [require("organization.shifts.edit", read="any")]
    queryset = Shift.objects.annotate(
        employee_count=Count("employees", filter=Q(employees__is_active=True))
    ).order_by("start_time")
    search_fields = ["name"]


class ShiftAssignmentFilter(filters.FilterSet):
    department = filters.UUIDFilter(field_name="employee__department")
    active_on = filters.DateFilter(method="filter_active_on")
    ends_after = filters.DateFilter(method="filter_ends_after")

    class Meta:
        model = ShiftAssignment
        fields = ["employee", "shift"]

    def filter_active_on(self, qs, name, value):
        return qs.filter(start_date__lte=value).filter(Q(end_date__isnull=True) | Q(end_date__gte=value))

    def filter_ends_after(self, qs, name, value):
        """Current and upcoming assignments (not finished before `value`)."""
        return qs.filter(Q(end_date__isnull=True) | Q(end_date__gte=value))


@extend_schema(tags=["Attendance"])
class ShiftAssignmentViewSet(viewsets.ModelViewSet):
    """
    Shift schedule: which shift an employee works on which dates (overrides the
    employee's default shift). Read: attendance / organization staff, and team
    managers for their team. Write: organization.manage or attendance.manage.
    Past attendance in the affected range is recalculated automatically.
    """

    serializer_class = ShiftAssignmentSerializer
    filterset_class = ShiftAssignmentFilter
    search_fields = ["employee__employee_id", "employee__user__first_name", "employee__user__last_name", "note"]
    ordering_fields = ["start_date", "end_date"]

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [require(*SCHEDULE_READ)()]
        return [require("employees.shifts.edit")()]

    def get_queryset(self):
        qs = ShiftAssignment.objects.select_related("employee__user", "employee__department", "shift")
        if no_user(self):
            return qs.none()
        user = self.request.user
        if can_any(user, "employees.shifts.view", "attendance.records.view"):
            return qs
        return qs.filter(managed_employees_q(user, "employee__"))

    def _recalculate(self, employee_ids, start, end):
        today = local_today()
        if start > today:
            return
        service = AttendanceService()
        records = AttendanceRecord.objects.filter(
            employee_id__in=employee_ids, date__gte=start, date__lte=min(end or today, today),
        ).select_related("employee", "employee__shift")
        for record in records:
            service.recalculate(record)

    def perform_create(self, serializer):
        a = serializer.save(created_by=self.request.user)
        self._recalculate([a.employee_id], a.start_date, a.end_date)

    def perform_update(self, serializer):
        old = serializer.instance
        old_range = (old.employee_id, old.start_date, old.end_date)
        a = serializer.save()
        self._recalculate([old_range[0]], old_range[1], old_range[2])
        self._recalculate([a.employee_id], a.start_date, a.end_date)

    def perform_destroy(self, instance):
        employee_id, start, end = instance.employee_id, instance.start_date, instance.end_date
        instance.delete()
        self._recalculate([employee_id], start, end)

    @extend_schema(request=ShiftAssignmentBulkSerializer, responses=ShiftAssignmentSerializer(many=True))
    @action(detail=False, methods=["post"])
    def bulk(self, request):
        s = ShiftAssignmentBulkSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        employees = Employee.objects.filter(is_active=True).filter(
            Q(id__in=d["employees"]) | Q(department__in=subtree_ids(d["departments"]))
        )
        with transaction.atomic():  # one by one so every assignment lands in the audit log
            created = [
                ShiftAssignment.objects.create(
                    employee=e, shift=d["shift"], start_date=d["start_date"], end_date=d.get("end_date"),
                    note=d["note"], created_by=request.user,
                )
                for e in employees
            ]
        self._recalculate([a.employee_id for a in created], d["start_date"], d.get("end_date"))
        qs = self.get_queryset().filter(id__in=[a.id for a in created])
        return Response(
            {"success": True, "count": len(created), "data": ShiftAssignmentSerializer(qs, many=True).data},
            status=status.HTTP_201_CREATED,
        )


@extend_schema(tags=["Attendance"])
class WorkLocationViewSet(viewsets.ModelViewSet):
    """Company sites with GPS geofences used by mobile check-in."""

    serializer_class = WorkLocationSerializer
    permission_classes = [require("organization.locations.edit", read=("organization.locations.view", "employees.files.create", "employees.files.edit"))]
    queryset = WorkLocation.objects.all()
    filterset_fields = ["is_active"]
    search_fields = ["name", "address"]

    @action(detail=False, methods=["post"], url_path="map-link")
    def map_link(self, request):
        """A Google Maps link (short ones too) or "lat, lng" → the point, for the location form."""
        from .maplink import from_link

        found = from_link(str(request.data.get("url", ""))[:2000])
        if found is None:
            raise ValidationError({"url": "No location found in this link. Copy the link of a place or a dropped pin from Google Maps."})
        lat, lng, url = found
        return Response({"success": True, "data": {"latitude": f"{lat:.6f}", "longitude": f"{lng:.6f}", "url": url}})


class HolidayFilter(filters.FilterSet):
    year = filters.NumberFilter(field_name="date", lookup_expr="year")

    class Meta:
        model = Holiday
        fields = ["is_paid"]


@extend_schema(tags=["Attendance"])
class HolidayViewSet(viewsets.ModelViewSet):
    serializer_class = HolidaySerializer
    permission_classes = [require("organization.holidays.edit", read="any")]
    queryset = Holiday.objects.all()
    filterset_class = HolidayFilter


class MobilePunchFilter(filters.FilterSet):
    from_date = filters.DateFilter(field_name="timestamp", lookup_expr="date__gte")
    to_date = filters.DateFilter(field_name="timestamp", lookup_expr="date__lte")

    class Meta:
        model = MobilePunch
        fields = ["employee", "result", "punch_type", "location", "rejection_reason"]


@extend_schema(tags=["Attendance"])
class MobilePunchViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Audit log of mobile punches (accepted + rejected). Managers see their team."""

    serializer_class = MobilePunchSerializer
    permission_classes = [require("attendance.punches.view", "team.members.view")]
    filterset_class = MobilePunchFilter
    search_fields = ["employee__employee_id", "employee__user__first_name", "employee__user__last_name"]

    def get_queryset(self):
        if no_user(self):
            return MobilePunch.objects.none()
        qs = MobilePunch.objects.select_related("employee__user", "location", "device")
        return scope_to_user(qs, self.request.user, "attendance.punches.view")


@extend_schema(tags=["Biometrics"])
class BiometricDeviceViewSet(viewsets.ModelViewSet):
    queryset = BiometricDevice.objects.all()
    serializer_class = BiometricDeviceSerializer
    permission_classes = [require("biometrics.devices.manage", read=("biometrics.devices.view",))]

    @action(detail=True, methods=["post"], url_path="sync")
    def sync(self, request, pk=None):
        """Manually trigger sync for a specific device."""
        device = self.get_object()
        result = BiometricService().sync_device(device)
        return Response(result, status=status.HTTP_200_OK if result.get("success") else status.HTTP_502_BAD_GATEWAY)

    @action(detail=False, methods=["post"], url_path="sync-all")
    def sync_all(self, request):
        """Trigger sync for all active devices."""
        return Response(BiometricService().sync_all_devices())
