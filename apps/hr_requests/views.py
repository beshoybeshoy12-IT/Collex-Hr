from django_filters import rest_framework as filters
from django.db.models import Q
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, viewsets
from django.db import transaction
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.permissions import can, managed_employees_q, no_user, scope_to_user

from apps.core.access import can_any
from apps.core.documents import export_kind, file_response, lang_of

from . import documents, services
from .models import EmployeeRequest
from .serializers import EmployeeRequestSerializer, RequestActionSerializer


class RequestFilter(filters.FilterSet):
    from_date = filters.DateFilter(method="filter_from")
    to_date = filters.DateFilter(method="filter_to")
    department = filters.UUIDFilter(field_name="employee__department")
    awaiting_my_approval = filters.BooleanFilter(method="filter_awaiting")

    # dated requests by their date, the rest (advances, letters…) by submission date
    def filter_from(self, qs, name, value):
        return qs.filter(Q(start_date__gte=value) | Q(start_date__isnull=True, created_at__date__gte=value))

    def filter_to(self, qs, name, value):
        return qs.filter(Q(start_date__lte=value) | Q(start_date__isnull=True, created_at__date__lte=value))

    class Meta:
        model = EmployeeRequest
        fields = ["employee", "request_type", "status"]

    def filter_awaiting(self, qs, name, value):
        if not value:
            return qs
        user = self.request.user
        S = EmployeeRequest.Status
        qs = qs.exclude(employee__user=user)
        if can(user, "requests.all.approve"):
            return qs.filter(status__in=[S.PENDING, S.MANAGER_APPROVED])
        from apps.employees.hierarchy import decidable

        return decidable(
            qs.filter(status=S.PENDING)
            .exclude(request_type__in=EmployeeRequest.HR_ONLY)
            .filter(managed_employees_q(user, "employee__"))
            .distinct(),
            user,
        )


@extend_schema(tags=["Requests"])
class EmployeeRequestViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """
    Permissions (أذونات), missions, WFH, attendance corrections, salary advances,
    salary increases and HR letters. Employees file for themselves; managers/HR approve.
    Use `?awaiting_my_approval=true` for an approver's inbox.

    HR (`requests.approve`) may file for any employee (`employee` + optional
    `approve_now`) and PATCH a request until it is finally approved.
    """

    http_method_names = ["get", "post", "patch", "head", "options"]

    serializer_class = EmployeeRequestSerializer
    permission_classes = [IsAuthenticated]
    filterset_class = RequestFilter
    search_fields = ["employee__employee_id", "employee__user__first_name", "employee__user__last_name", "reason"]
    ordering_fields = ["created_at", "start_date"]

    def get_queryset(self):
        if no_user(self):
            return EmployeeRequest.objects.none()
        qs = EmployeeRequest.objects.select_related(
            "employee__user", "reviewed_by", "manager_approved_by"
        )
        return scope_to_user(qs, self.request.user, "requests.all.view")

    def perform_create(self, serializer):
        approve_now = serializer.validated_data.pop("approve_now", False)
        with transaction.atomic():
            req = serializer.save(created_by=self.request.user)
            if approve_now:
                services.approve(req, self.request.user, "Recorded by HR")
        if approve_now:
            serializer.instance = EmployeeRequest.objects.get(pk=req.pk)
        else:
            services.submit(req)

    def update(self, request, *args, **kwargs):
        if not can(request.user, "requests.all.approve"):
            raise PermissionDenied("Only HR can edit a request.")
        kwargs["partial"] = True
        return super().update(request, *args, **kwargs)

    def perform_update(self, serializer):
        serializer.instance = services.update(serializer.instance, serializer.validated_data, self.request.user)

    def _respond(self, req, message):
        req.refresh_from_db()
        return Response({"success": True, "message": message,
                         "data": EmployeeRequestSerializer(req, context=self.get_serializer_context()).data})

    @extend_schema(request=RequestActionSerializer)
    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._respond(services.approve(self.get_object(), request.user, request.data.get("remarks", "")),
                             "Request approved.")

    @extend_schema(request=RequestActionSerializer)
    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self._respond(services.reject(self.get_object(), request.user, request.data.get("remarks", "")),
                             "Request rejected.")

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        return self._respond(services.cancel(self.get_object(), request.user), "Request cancelled.")

    # ─── Printable forms & report ─────────────────────────────────────────

    @extend_schema(parameters=[OpenApiParameter("lang", str, description="ar | en")], responses={(200, "application/pdf"): bytes})
    @action(detail=True, methods=["get"])
    def pdf(self, request, pk=None):
        """The request as a filled, signable form."""
        req = self.get_object()
        return file_response(documents.request_form(req, lang_of(request), request.user),
                             f"request_{req.request_type.lower()}_{req.employee.code}", "pdf")

    @extend_schema(
        parameters=[OpenApiParameter("request_type", str, required=True), OpenApiParameter("lang", str)],
        responses={(200, "application/pdf"): bytes},
    )
    @action(detail=False, methods=["get"], url_path="blank-form")
    def blank_form(self, request):
        """Empty form of a request type, to print and fill by hand."""
        rtype = request.query_params.get("request_type", "")
        if rtype not in EmployeeRequest.RequestType.values:
            raise ValidationError({"request_type": "Unknown request type."})
        return file_response(documents.blank_request_form(rtype, lang_of(request)), f"form_{rtype.lower()}", "pdf")

    @extend_schema(
        parameters=[OpenApiParameter("output", str, description="pdf | xlsx"), OpenApiParameter("lang", str)],
        responses={(200, "application/octet-stream"): bytes},
    )
    @action(detail=False, methods=["get"])
    def export(self, request):
        """Requests report with the list filters applied (from_date, to_date, request_type, status, department)."""
        if not can_any(request.user, "requests.all.view", "team.members.view"):
            raise PermissionDenied("You can't export request reports.")
        kind = export_kind(request)
        content, stem = documents.requests_report(
            self.filter_queryset(self.get_queryset()), lang_of(request), kind, request.user,
            request.query_params.get("from_date"), request.query_params.get("to_date"),
        )
        return file_response(content, stem, kind)

    @action(detail=False, methods=["get"])
    def types(self, request):
        """Request types with labels (for building the mobile form)."""
        return Response({"success": True, "data": [
            {"value": v, "label": label} for v, label in EmployeeRequest.RequestType.choices
        ], "permission_kinds": [
            {"value": v, "label": label} for v, label in EmployeeRequest.PermissionKind.choices
        ]})
