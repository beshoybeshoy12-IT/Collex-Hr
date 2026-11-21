"""
Employee self-service API — everything the mobile app needs, under /api/v1/me/.

Every endpoint here is scoped to the authenticated user's own data,
regardless of role (managers use the regular endpoints for their team).
"""

from datetime import date, timedelta

from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.models import MobileDevice
from apps.accounts.serializers import MobileDeviceSerializer, UserSerializer
from apps.assets.models import AssetAssignment
from apps.assets.serializers import AssetAssignmentSerializer
from apps.attendance.calendar import WorkCalendar, approved_leave_on, approved_mission_on
from apps.attendance.mobile import MobileAttendanceService, PunchInput, allowed_locations
from apps.attendance.models import AttendanceRecord, Holiday, MobilePunch
from apps.leaves.acting import acting_summary
from apps.attendance.serializers import (
    AttendanceRecordSerializer,
    HolidaySerializer,
    MobilePunchSerializer,
    MonthlySummarySerializer,
    PunchRequestSerializer,
    WorkLocationSerializer,
)
from apps.attendance.services import AttendanceService
from apps.core.access import with_app_aliases
from apps.core.permissions import can, is_hr, is_manager, managed_employees_q, no_user, require_employee
from apps.core.utils import daterange, local_today
from apps.employees.models import Employee, EmployeeDocument
from apps.employees.serializers import EmployeeDetailSerializer, EmployeeDocumentSerializer, SelfProfileUpdateSerializer
from apps.employees.views import upcoming_celebrations
from apps.hr_requests.models import EmployeeRequest
from apps.hr_requests.services import wfh_approved
from apps.hr_requests.views import EmployeeRequestViewSet
from apps.leaves.models import LeaveBalance, LeaveRequest
from apps.leaves.serializers import LeaveBalanceSerializer
from apps.leaves.services import get_balance
from apps.leaves.views import LeaveRequestViewSet
from apps.notifications.announcements import visible_announcements
from apps.notifications.models import Notification
from apps.notifications.serializers import AnnouncementSerializer
from apps.payroll import pdf
from apps.payroll.models import Payslip
from apps.payroll.serializers import LoanSerializer, PayslipSerializer
from apps.payroll.services import payslip_visible_to_employee_q
from apps.performance.models import PerformanceReview
from apps.performance.serializers import PerformanceReviewSerializer

TAG = ["Self Service"]


def _today_state(employee):
    """Everything the app's home screen needs to draw the punch button."""
    service = AttendanceService()
    today = local_today()
    now = timezone.now()
    cal = WorkCalendar(today, today)
    open_record = service.open_record(employee, now)
    today_record = AttendanceRecord.objects.filter(
        employee=employee, date=service.attendance_date_for(employee, now)
    ).first()
    record = open_record or today_record
    checked_in = bool(record and record.first_check_in)
    checked_out = bool(record and record.last_check_out)
    shift = cal.shift_for(employee, today)
    shift_start, shift_end = service.shift_window(employee, today, shift)
    holiday = cal.holiday_on(today)
    leave = approved_leave_on(employee, today)
    mission = approved_mission_on(employee, today)
    return {
        "date": today,
        "is_working_day": cal.is_working_day(employee, today),
        "holiday": holiday.name if holiday else None,
        "on_leave": leave.leave_type.name if leave else None,
        "on_mission": bool(mission),
        "work_from_home": wfh_approved(employee, today),
        "attendance_exempt": employee.attendance_exempt,
        "shift": {
            "name": shift.name if shift else "Default",
            "start": shift_start,
            "end": shift_end,
            "grace_minutes": shift.grace_period_minutes if shift else None,
        },
        "record": AttendanceRecordSerializer(record).data if record else None,
        "checked_in": checked_in,
        "checked_out": checked_out,
        # After checking out the employee may check in again (the gap becomes a break)
        "can_check_in": not checked_in or checked_out,
        "can_check_out": checked_in and not checked_out,
        "remote_punch_allowed": employee.remote_punch_allowed,
    }


class MeMixin:
    permission_classes = [IsAuthenticated]

    @property
    def employee(self):
        if not hasattr(self, "_employee"):
            self._employee = require_employee(self.request.user)
        return self._employee


# ─── Profile & home ───────────────────────────────────────────────────────────


@extend_schema(tags=TAG, responses=OpenApiTypes.OBJECT)
class MeView(MeMixin, APIView):
    """Account + employee profile of the caller."""

    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get(self, request):
        employee = getattr(request.user, "employee_profile", None)
        return Response({
            "success": True,
            "data": {
                "user": UserSerializer(request.user, context={"request": request}).data,
                "employee": EmployeeDetailSerializer(employee, context={"request": request}).data if employee else None,
                "manager": (
                    {"id": str(employee.reports_to.id), "name": employee.reports_to.full_name}
                    if employee and employee.reports_to_id else None
                ),
                "is_manager": is_manager(request.user),
                # acting employee (القائم بالعمل): whom I act for today, and requests waiting for my answer
                "acting_for": acting_summary(request.user),
                "covering_pending": LeaveRequest.objects.filter(
                    substitute__user=request.user, substitute_status="PENDING",
                    status__in=["PENDING", "MANAGER_APPROVED"]).count(),
                "is_hr": is_hr(request.user),
                "permissions": with_app_aliases(request.user.permission_codes),
            },
        })

    @extend_schema(request=SelfProfileUpdateSerializer)
    def patch(self, request):
        """Update own phone, emergency contact, address and photo."""
        serializer = SelfProfileUpdateSerializer(self.employee, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return self.get(request)


@extend_schema(tags=TAG, responses=OpenApiTypes.OBJECT)
class HomeView(MeMixin, APIView):
    """One call for the app home screen."""

    def get(self, request):
        employee = self.employee
        today = local_today()
        from apps.leaves.models import LeaveType

        balances = LeaveBalance.objects.filter(
            employee=employee, year=today.year,
            leave_type__in=LeaveType.for_employee(employee, LeaveType.objects.filter(is_active=True)),
        ).select_related("leave_type")
        summary = AttendanceService().get_employee_monthly_summary(employee, today.year, today.month)
        next_holiday = Holiday.objects.filter(Q(date__gte=today) | Q(end_date__gte=today)).order_by("date").first()
        announcements = visible_announcements(request.user)[:3]
        approvals = None
        if is_manager(request.user):
            approvals = _approvals_count(request.user)
        return Response({
            "success": True,
            "data": {
                "today": _today_state(employee),
                "month_summary": MonthlySummarySerializer(summary).data,
                "leave_balances": LeaveBalanceSerializer(balances, many=True).data,
                "pending_requests": (
                    LeaveRequest.objects.filter(employee=employee, status__in=["PENDING", "MANAGER_APPROVED"]).count()
                    + EmployeeRequest.objects.filter(employee=employee, status__in=["PENDING", "MANAGER_APPROVED"]).count()
                ),
                "unread_notifications": Notification.objects.filter(user=request.user, is_read=False).count(),
                "announcements": AnnouncementSerializer(announcements, many=True, context={"request": request}).data,
                "next_holiday": HolidaySerializer(next_holiday).data if next_holiday else None,
                "celebrations": upcoming_celebrations(
                    Employee.objects.filter(is_active=True, department=employee.department), days=7
                )[:5],
                "approvals_waiting": approvals,
                # acting employee (القائم بالعمل)
                "acting_for": acting_summary(request.user),
                "covering_pending": LeaveRequest.objects.filter(
                    substitute=employee, substitute_status="PENDING", status__in=["PENDING", "MANAGER_APPROVED"]).count(),
            },
        })


# ─── Attendance ───────────────────────────────────────────────────────────────


@extend_schema(tags=TAG)
class MyAttendanceViewSet(MeMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Own attendance history + mobile check-in / check-out."""

    serializer_class = AttendanceRecordSerializer
    filterset_fields = ["status", "date"]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_queryset(self):
        if no_user(self):
            return AttendanceRecord.objects.none()
        qs = AttendanceRecord.objects.filter(employee=self.employee).prefetch_related("breaks")
        p = self.request.query_params
        if p.get("from_date"):
            qs = qs.filter(date__gte=p["from_date"])
        if p.get("to_date"):
            qs = qs.filter(date__lte=p["to_date"])
        return qs.order_by("-date")

    def get_throttles(self):
        if self.action in ("check_in", "check_out"):
            self.throttle_scope = "punch"
            return [ScopedRateThrottle()]
        return super().get_throttles()

    @action(detail=False, methods=["get"])
    def today(self, request):
        return Response({"success": True, "data": _today_state(self.employee)})

    def _punch(self, request, punch_type):
        serializer = PunchRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        punch = MobileAttendanceService().punch(
            request.user,
            PunchInput(
                punch_type=punch_type,
                device_id=d.get("device_id", ""),
                latitude=d.get("latitude"),
                longitude=d.get("longitude"),
                accuracy=d.get("accuracy"),
                is_mock_location=d.get("is_mock_location", False),
                wifi_bssid=d.get("wifi_bssid", ""),
                selfie=d.get("selfie"),
                note=d.get("note", ""),
            ),
        )
        return Response({
            "success": True,
            "message": "Checked in." if punch_type == MobilePunch.PunchType.CHECK_IN else "Checked out.",
            "data": {
                "punch": MobilePunchSerializer(punch, context={"request": request}).data,
                "today": _today_state(self.employee),
            },
        })

    @extend_schema(request=PunchRequestSerializer)
    @action(detail=False, methods=["post"], url_path="check-in")
    def check_in(self, request):
        """Check in from the phone (GPS geofence + approved device)."""
        return self._punch(request, MobilePunch.PunchType.CHECK_IN)

    @extend_schema(request=PunchRequestSerializer)
    @action(detail=False, methods=["post"], url_path="check-out")
    def check_out(self, request):
        return self._punch(request, MobilePunch.PunchType.CHECK_OUT)

    @extend_schema(parameters=[OpenApiParameter("year", int), OpenApiParameter("month", int)])
    @action(detail=False, methods=["get"])
    def summary(self, request):
        today = local_today()
        try:
            year = int(request.query_params.get("year", today.year))
            month = int(request.query_params.get("month", today.month))
        except ValueError:
            return Response({"success": False, "detail": "Invalid year/month."}, status=400)
        if not 1 <= month <= 12:
            return Response({"success": False, "detail": "Invalid month."}, status=400)
        data = AttendanceService().get_employee_monthly_summary(self.employee, year, month)
        return Response({"success": True, "data": MonthlySummarySerializer(data).data})

    @action(detail=False, methods=["get"])
    def punches(self, request):
        """Own mobile punch attempts (including rejected ones and why)."""
        qs = MobilePunch.objects.filter(employee=self.employee).select_related("location", "device")
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(MobilePunchSerializer(page, many=True, context={"request": request}).data)


@extend_schema(tags=TAG, responses=OpenApiTypes.OBJECT)
class MyWorkLocationsView(MeMixin, APIView):
    """Sites (with geofence radius) where the caller may punch — draw them on the map."""

    def get(self, request):
        employee = self.employee
        return Response({
            "success": True,
            "data": {
                "remote_punch_allowed": employee.remote_punch_allowed or wfh_approved(employee, local_today()),
                "locations": WorkLocationSerializer(allowed_locations(employee), many=True).data,
            },
        })


# ─── Leaves & requests (own only) ─────────────────────────────────────────────


@extend_schema(tags=TAG)
class MyLeaveRequestViewSet(LeaveRequestViewSet):
    """Own leave requests: list, create, cancel; and the ones I'm asked to cover (acting employee)."""

    def get_queryset(self):
        if no_user(self):
            return LeaveRequest.objects.none()
        if self.action in ("covering", "substitute_answer"):
            return super().get_queryset()
        return super().get_queryset().filter(employee__user=self.request.user)


@extend_schema(tags=TAG, responses=OpenApiTypes.OBJECT)
class MyLeaveBalancesView(MeMixin, APIView):
    @extend_schema(parameters=[OpenApiParameter("year", int)])
    def get(self, request):
        from apps.leaves.models import LeaveType

        year = int(request.query_params.get("year", local_today().year))
        eligible = LeaveType.for_employee(self.employee, LeaveType.objects.filter(is_active=True))
        for lt in eligible:
            get_balance(self.employee, lt, year)  # make sure every eligible type has a row
        balances = LeaveBalance.objects.filter(employee=self.employee, year=year, leave_type__in=eligible)
        return Response({"success": True, "data": LeaveBalanceSerializer(balances.select_related("leave_type"), many=True).data})


@extend_schema(tags=TAG)
class MyRequestViewSet(EmployeeRequestViewSet):
    """Own permissions / missions / corrections / advances / letters."""

    def get_queryset(self):
        if no_user(self):
            return EmployeeRequest.objects.none()
        return super().get_queryset().filter(employee__user=self.request.user)


# ─── Payroll ──────────────────────────────────────────────────────────────────


@extend_schema(tags=TAG)
class MyPayslipViewSet(MeMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = PayslipSerializer

    def get_queryset(self):
        if no_user(self):
            return Payslip.objects.none()
        return (
            Payslip.objects.filter(employee__user=self.request.user)
            .filter(payslip_visible_to_employee_q())
            .select_related("payroll_run", "employee__user", "employee__department", "employee__designation")
            .prefetch_related("line_items")
            .order_by("-payroll_run__year", "-payroll_run__month")
        )

    @action(detail=True, methods=["get"])
    def download(self, request, pk=None):
        payslip = self.get_object()
        run = payslip.payroll_run
        response = HttpResponse(pdf.payslip_pdf(payslip), content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="payslip_{run.year}_{run.month:02d}.pdf"'
        return response


@extend_schema(tags=TAG, responses=OpenApiTypes.OBJECT)
class MyLoansView(MeMixin, APIView):
    def get(self, request):
        from apps.payroll.models import Loan

        loans = Loan.objects.filter(employee=self.employee).prefetch_related("installment_set")
        return Response({"success": True, "data": LoanSerializer(loans, many=True).data})


# ─── Documents, assets, holidays, reviews ─────────────────────────────────────


@extend_schema(tags=TAG, responses=OpenApiTypes.OBJECT)
class MyDocumentsView(MeMixin, APIView):
    def get(self, request):
        docs = EmployeeDocument.objects.filter(employee=self.employee, visible_to_employee=True)
        return Response({"success": True, "data": EmployeeDocumentSerializer(docs, many=True, context={"request": request}).data})


@extend_schema(tags=TAG, responses=OpenApiTypes.OBJECT)
class MyActionsView(MeMixin, APIView):
    """Administrative actions addressed to the caller (investigations, penalties, rewards...)."""

    def get(self, request):
        from apps.employees.models import EmployeeAction
        from apps.employees.serializers import EmployeeActionSerializer

        actions = EmployeeAction.objects.filter(employee=self.employee, visible_to_employee=True).exclude(
            status=EmployeeAction.Status.CANCELLED
        ).select_related("employee__user", "employee__department", "parent").prefetch_related("children")
        data = EmployeeActionSerializer(actions, many=True, context={"request": request}).data
        for row in data:  # internal fields
            for key in ("created_by_name", "closed_by_name", "children", "employment_status"):
                row.pop(key, None)
        return Response({"success": True, "data": data})


@extend_schema(tags=TAG, responses={(200, "application/pdf"): bytes})
class MyActionPdfView(MeMixin, APIView):
    def get(self, request, pk):
        from apps.core.documents import file_response, lang_of
        from apps.employees import documents
        from apps.employees.models import EmployeeAction

        action = EmployeeAction.objects.filter(employee=self.employee, visible_to_employee=True, pk=pk).first()
        if action is None:
            from rest_framework.exceptions import NotFound

            raise NotFound()
        return file_response(documents.action_letter(action, lang_of(request)), action.reference, "pdf")


@extend_schema(tags=TAG, responses=OpenApiTypes.OBJECT)
class MyAssetsView(MeMixin, APIView):
    def get(self, request):
        assignments = AssetAssignment.objects.filter(employee=self.employee, is_current=True).select_related("asset")
        return Response({"success": True, "data": AssetAssignmentSerializer(assignments, many=True).data})


@extend_schema(tags=TAG, responses=OpenApiTypes.OBJECT)
class MyHolidaysView(MeMixin, APIView):
    @extend_schema(parameters=[OpenApiParameter("year", int)])
    def get(self, request):
        year = int(request.query_params.get("year", local_today().year))
        holidays = Holiday.objects.filter(Q(date__year=year) | Q(end_date__year=year)).order_by("date")
        return Response({"success": True, "data": HolidaySerializer(holidays, many=True).data})


@extend_schema(tags=TAG, responses=OpenApiTypes.OBJECT)
class MyScheduleView(MeMixin, APIView):
    """Day-by-day work schedule (shift, weekends, holidays, leaves, missions). Max 62 days."""

    @extend_schema(parameters=[OpenApiParameter("from", OpenApiTypes.DATE), OpenApiParameter("to", OpenApiTypes.DATE)])
    def get(self, request):
        try:
            start = date.fromisoformat(request.query_params["from"]) if "from" in request.query_params else local_today()
            end = date.fromisoformat(request.query_params["to"]) if "to" in request.query_params else start + timedelta(days=13)
        except ValueError:
            raise ValidationError("Dates must be YYYY-MM-DD.")
        if end < start or (end - start).days > 61:
            raise ValidationError("'to' must be on/after 'from' and within 62 days.")

        employee = self.employee
        cal = WorkCalendar(start, end)
        service = AttendanceService()
        leaves = list(LeaveRequest.objects.filter(
            employee=employee, status=LeaveRequest.Status.APPROVED, start_date__lte=end, end_date__gte=start,
        ).select_related("leave_type"))
        missions = list(EmployeeRequest.objects.filter(
            employee=employee, request_type=EmployeeRequest.RequestType.MISSION,
            status=EmployeeRequest.Status.APPROVED, start_date__lte=end, end_date__gte=start,
        ))
        days = []
        for d in daterange(start, end):
            shift = cal.shift_for(employee, d)
            shift_start, shift_end = service.shift_window(employee, d, shift)
            holiday = cal.holiday_on(d)
            leave = next((lv for lv in leaves if lv.start_date <= d <= lv.end_date), None)
            mission = next((m for m in missions if m.start_date <= d <= (m.end_date or m.start_date)), None)
            days.append({
                "date": d,
                "weekday": d.weekday(),
                "is_working_day": cal.is_working_day(employee, d) and leave is None,
                "is_weekend": cal.is_weekend(employee, d),
                "holiday": holiday.name if holiday else None,
                "on_leave": leave.leave_type.name if leave else None,
                "on_mission": (mission.destination or "Mission") if mission else None,
                "shift": {
                    "id": shift.id if shift else None,
                    "name": shift.name if shift else "Default",
                    "start": shift_start,
                    "end": shift_end,
                    "crosses_midnight": shift_end.date() > shift_start.date(),
                },
            })
        return Response({"success": True, "data": days})


@extend_schema(tags=TAG, responses=OpenApiTypes.OBJECT)
class MyReviewsView(MeMixin, APIView):
    def get(self, request):
        reviews = PerformanceReview.objects.filter(employee=self.employee).select_related("cycle", "reviewer")
        return Response({"success": True, "data": PerformanceReviewSerializer(reviews, many=True, context={"request": request}).data})


@extend_schema(tags=TAG, responses=OpenApiTypes.OBJECT)
class MyDevicesView(MeMixin, APIView):
    def get(self, request):
        devices = MobileDevice.objects.filter(user=request.user)
        return Response({"success": True, "data": MobileDeviceSerializer(devices, many=True).data})


# ─── Manager corner (team + approvals inbox in the app) ───────────────────────


def _pending_for(user):
    """Leave and other requests waiting for `user`'s decision, by their permissions."""
    from apps.employees.hierarchy import decidable, escalate_now_and_then

    escalate_now_and_then()
    # a leave still waiting for its acting employee isn't anyone's to approve yet
    leaves = LeaveRequest.objects.exclude(employee__user=user).exclude(substitute_status__in=["PENDING", "DECLINED"])
    reqs = EmployeeRequest.objects.exclude(employee__user=user)
    team = managed_employees_q(user, "employee__")
    team_approver = can(user, "team.members.approve")

    if can(user, "leaves.requests.approve"):
        leaves = leaves.filter(status__in=["PENDING", "MANAGER_APPROVED"])
    elif team_approver:
        leaves = decidable(leaves.filter(status="PENDING").filter(team).distinct(), user)
    else:
        leaves = leaves.none()

    if can(user, "requests.all.approve"):
        reqs = reqs.filter(status__in=["PENDING", "MANAGER_APPROVED"])
    elif team_approver:
        reqs = decidable(reqs.filter(status="PENDING").exclude(request_type__in=EmployeeRequest.HR_ONLY).filter(team).distinct(), user)
    else:
        reqs = reqs.none()
    return leaves, reqs


def _approvals_count(user):
    leaves, reqs = _pending_for(user)
    return {"leaves": leaves.count(), "requests": reqs.count()}


@extend_schema(tags=TAG, responses=OpenApiTypes.OBJECT)
class MyApprovalsView(APIView):
    """Pending leave + other requests waiting for the caller's decision."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        from apps.hr_requests.serializers import EmployeeRequestSerializer
        from apps.leaves.serializers import LeaveRequestSerializer

        user = request.user
        if not is_manager(user):
            return Response({"success": True, "data": {"leaves": [], "requests": [], "counts": {"leaves": 0, "requests": 0}}})
        leaves, reqs = _pending_for(user)
        leaves = leaves.select_related("employee__user", "leave_type")
        reqs = reqs.select_related("employee__user")
        ctx = {"request": request}
        return Response({
            "success": True,
            "data": {
                "leaves": LeaveRequestSerializer(leaves[:100], many=True, context=ctx).data,
                "requests": EmployeeRequestSerializer(reqs[:100], many=True, context=ctx).data,
                "counts": {"leaves": leaves.count(), "requests": reqs.count()},
            },
        })


@extend_schema(tags=TAG, responses=OpenApiTypes.OBJECT)
class MyTeamView(APIView):
    """Today's status of the caller's team (managers)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not is_manager(request.user):
            return Response({"success": False, "detail": "Managers only."}, status=status.HTTP_403_FORBIDDEN)
        from apps.attendance.views import team_today_data

        return Response({"success": True, "data": team_today_data(request.user)})
