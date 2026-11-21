"""Views for Leave Management."""
from django.db.models import Q
from django_filters import rest_framework as filters
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from django.db import transaction
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.permissions import (
    IsOwnerOr,
    can,
    managed_employees_q,
    no_user,
    require,
    scope_to_user,
)

from apps.core.access import can_any
from apps.core.documents import export_kind, file_response, lang_of

from . import documents, services
from .models import LeaveBalance, LeaveRequest, LeaveType
from .serializers import (
    LeaveActionSerializer,
    LeaveBalanceSerializer,
    LeaveRequestSerializer,
    LeaveTypeSerializer,
    SubstituteAnswerSerializer,
    SubstituteSerializer,
)


@extend_schema(tags=["Leaves"])
class LeaveTypeViewSet(viewsets.ModelViewSet):
    """Everyone can list leave types (needed for the request form); HR manages them."""

    serializer_class = LeaveTypeSerializer
    permission_classes = [require("leaves.types.edit", read="any")]

    def get_queryset(self):
        if no_user(self):
            return LeaveType.objects.none()
        qs = LeaveType.objects.all().order_by("name")
        if not can(self.request.user, "leaves.types.edit"):
            from apps.core.permissions import get_employee

            qs = LeaveType.for_employee(get_employee(self.request.user), qs.filter(is_active=True))
        return qs


@extend_schema(tags=["Leaves"])
class LeaveBalanceViewSet(viewsets.ModelViewSet):
    """Balances: read scoped to the caller; HR can edit allocations and run yearly allocation."""

    serializer_class = LeaveBalanceSerializer
    filterset_fields = ["employee", "leave_type", "year"]
    owner_or_perm = "leaves.requests.view"

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsOwnerOr()]
        return [require("leaves.balances.edit")()]

    def get_queryset(self):
        if no_user(self):
            return LeaveBalance.objects.none()
        qs = LeaveBalance.objects.select_related("employee__user", "leave_type")
        return scope_to_user(qs, self.request.user, "leaves.requests.view")

    @action(detail=False, methods=["post"], url_path="allocate")
    def allocate(self, request):
        """Create balances for every active employee for `year` (with carry-forward)."""
        try:
            year = int(request.data.get("year"))
        except (TypeError, ValueError):
            return Response({"success": False, "detail": "year is required."}, status=status.HTTP_400_BAD_REQUEST)
        created = services.allocate_year(year)
        return Response({"success": True, "data": {"created": created}})


class LeaveRequestFilter(filters.FilterSet):
    from_date = filters.DateFilter(field_name="end_date", lookup_expr="gte")
    to_date = filters.DateFilter(field_name="start_date", lookup_expr="lte")
    department = filters.UUIDFilter(field_name="employee__department")
    awaiting_my_approval = filters.BooleanFilter(method="filter_awaiting")

    class Meta:
        model = LeaveRequest
        fields = ["employee", "status", "leave_type"]

    def filter_awaiting(self, qs, name, value):
        if not value:
            return qs
        user = self.request.user
        # a request still waiting for its acting employee isn't anyone's to approve yet
        qs = qs.exclude(substitute_status__in=[LeaveRequest.SubstituteStatus.PENDING, LeaveRequest.SubstituteStatus.DECLINED])
        if can(user, "leaves.requests.approve"):
            return qs.filter(status__in=[LeaveRequest.Status.PENDING, LeaveRequest.Status.MANAGER_APPROVED]).exclude(
                employee__user=user
            )
        from apps.employees.hierarchy import decidable

        return decidable(
            qs.filter(status=LeaveRequest.Status.PENDING).filter(managed_employees_q(user, "employee__")).exclude(
                employee__user=user
            ).distinct(),
            user,
        )


@extend_schema(tags=["Leaves"])
class LeaveRequestViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """
    Leave requests. Employees file for themselves; managers & HR approve/reject.

    Leave administrators (`leaves.manage`) may also file for any employee
    (`employee` + optional `approve_now`) and PATCH a request after submission —
    an approved one too, with `leaves.approve`. Employees can't edit; they cancel
    and re-submit.
    """

    http_method_names = ["get", "post", "patch", "head", "options"]

    serializer_class = LeaveRequestSerializer
    permission_classes = [IsAuthenticated]
    filterset_class = LeaveRequestFilter
    ordering_fields = ["start_date", "created_at"]
    search_fields = ["employee__employee_id", "employee__user__first_name", "employee__user__last_name"]

    def get_queryset(self):
        if no_user(self):
            return LeaveRequest.objects.none()
        qs = LeaveRequest.objects.select_related(
            "employee__user", "employee__department", "leave_type", "reviewed_by", "manager_approved_by",
            "substitute__user", "substitute__department",
        )
        user = self.request.user
        if can(user, "leaves.requests.view"):
            return qs
        # own + team, and the requests this user is asked to cover
        scoped = scope_to_user(qs, user, "leaves.requests.view")
        return qs.filter(Q(pk__in=scoped.values("pk")) | Q(substitute__user=user))

    def perform_create(self, serializer):
        approve_now = serializer.validated_data.pop("approve_now", False)
        with transaction.atomic():
            leave = serializer.save(created_by=self.request.user)
            if approve_now:
                services.approve(leave, self.request.user, "Recorded by HR")
        if approve_now:
            serializer.instance = LeaveRequest.objects.get(pk=leave.pk)
        else:
            services.submit(leave)

    def update(self, request, *args, **kwargs):
        if not can(request.user, "leaves.requests.create"):
            raise PermissionDenied("Only leave administrators can edit a request.")
        kwargs["partial"] = True
        return super().update(request, *args, **kwargs)

    def perform_update(self, serializer):
        serializer.instance = services.update(serializer.instance, serializer.validated_data, self.request.user)

    def _respond(self, leave, message):
        leave.refresh_from_db()
        return Response(
            {"success": True, "message": message,
             "data": LeaveRequestSerializer(leave, context=self.get_serializer_context()).data}
        )

    @extend_schema(request=LeaveActionSerializer)
    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        """Manager approval (→ MANAGER_APPROVED) or HR final approval (→ APPROVED)."""
        leave = services.approve(self.get_object(), request.user, request.data.get("remarks", ""))
        return self._respond(leave, "Request approved.")

    @extend_schema(request=LeaveActionSerializer)
    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        leave = services.reject(self.get_object(), request.user, request.data.get("remarks", ""))
        return self._respond(leave, "Request rejected.")

    # ─── Acting employee (القائم بالعمل) ───────────────────────────────────

    @extend_schema(parameters=[OpenApiParameter(f, str) for f in ("employee", "start_date", "end_date")])
    @action(detail=False, methods=["get"])
    def substitutes(self, request):
        """Who may act for the employee (default: me), and whether each is free in the dates."""
        from datetime import date

        from apps.core.permissions import get_employee
        from apps.employees.models import Employee

        admin = can(request.user, "leaves.requests.create")
        employee = get_employee(request.user)
        if admin and request.query_params.get("employee"):
            employee = Employee.objects.filter(pk=request.query_params["employee"]).first()
        if employee is None:
            return Response({"success": True, "data": []})
        try:
            start = date.fromisoformat(request.query_params.get("start_date", ""))
            end = date.fromisoformat(request.query_params.get("end_date", "") or str(start))
        except ValueError:
            start = end = None
        rows = []
        for e in services.substitute_candidates(employee, admin=admin):
            busy = None
            if start and end:
                if services.overlapping(e, start, end):
                    busy = "on_leave"
                elif services.covering_for(e, start, end).exists():
                    busy = "acting"
            rows.append({
                "id": str(e.id), "full_name": e.full_name, "employee_code": e.code,
                "designation_title": e.designation.display_title if e.designation_id else None,
                "department_name": e.department_name, "same_unit": e.department_id == employee.department_id,
                "is_manager": e.pk == employee.reports_to_id, "busy": busy,
            })
        rows.sort(key=lambda r: (r["busy"] is not None, not r["same_unit"], r["full_name"]))
        return Response({"success": True, "data": rows})

    @action(detail=False, methods=["get"])
    def covering(self, request):
        """Requests in which I am (or am asked to be) the acting employee, newest first."""
        from apps.core.utils import local_today

        qs = self.get_queryset().filter(
            substitute__user=request.user, status__in=services.ACTIVE, end_date__gte=local_today(),
        ).exclude(substitute_status=LeaveRequest.SubstituteStatus.DECLINED).order_by("start_date")
        return Response({"success": True, "data": LeaveRequestSerializer(qs, many=True, context=self.get_serializer_context()).data})

    @extend_schema(request=SubstituteAnswerSerializer)
    @action(detail=True, methods=["post"], url_path="substitute-answer")
    def substitute_answer(self, request, pk=None):
        """The acting employee accepts or declines."""
        body = SubstituteAnswerSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        leave = services.respond_substitute(self.get_object(), request.user, body.validated_data["accept"],
                                            body.validated_data.get("note", ""))
        return self._respond(leave, "Answer saved.")

    @extend_schema(request=SubstituteSerializer)
    @action(detail=True, methods=["post"])
    def substitute(self, request, pk=None):
        """Name another acting employee (or none)."""
        from apps.employees.models import Employee

        body = SubstituteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        sub = body.validated_data["substitute"]
        person = Employee.objects.filter(pk=sub).first() if sub else None
        if sub and person is None:
            raise PermissionDenied()
        leave = services.change_substitute(self.get_object(), request.user, person)
        return self._respond(leave, "Acting employee updated.")

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        leave = services.cancel(self.get_object(), request.user)
        return self._respond(leave, "Request cancelled.")

    # ─── Printable form & report ──────────────────────────────────────────

    @extend_schema(parameters=[OpenApiParameter("lang", str, description="ar | en")], responses={(200, "application/pdf"): bytes})
    @action(detail=True, methods=["get"])
    def pdf(self, request, pk=None):
        """The request as a filled, signable leave form."""
        leave = self.get_object()
        return file_response(documents.leave_form(leave, lang_of(request)),
                             f"leave_{leave.employee.code}_{leave.start_date}", "pdf")

    @extend_schema(parameters=[OpenApiParameter("lang", str)], responses={(200, "application/pdf"): bytes})
    @action(detail=False, methods=["get"], url_path="blank-form")
    def blank_form(self, request):
        """Empty leave form to print and fill by hand."""
        return file_response(documents.blank_leave_form(lang_of(request)), "leave_form", "pdf")

    @extend_schema(
        parameters=[OpenApiParameter("output", str, description="pdf | xlsx"), OpenApiParameter("lang", str)],
        responses={(200, "application/octet-stream"): bytes},
    )
    @action(detail=False, methods=["get"])
    def export(self, request):
        """Leave report with the list filters applied (from_date, to_date, status, leave_type, department, search)."""
        if not can_any(request.user, "leaves.requests.view", "team.members.view"):
            raise PermissionDenied("You can't export leave reports.")
        kind = export_kind(request)
        content, stem = documents.leaves_report(
            self.filter_queryset(self.get_queryset()), lang_of(request), kind,
            request.query_params.get("from_date"), request.query_params.get("to_date"),
        )
        return file_response(content, stem, kind)
