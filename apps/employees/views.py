"""Views for Employee Management."""

from apps.core.language import localized
from datetime import timedelta

from django.db.models import Count, F, ProtectedError, Q
from django_filters import rest_framework as filters
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.core.access import DIRECTORY
from apps.core.documents import export_kind, file_response, lang_of
from apps.core.permissions import (
    can,
    can_any,
    managed_employees_q,
    require,
    no_user,
)
from apps.core.utils import local_today

from . import actions as action_service
from . import documents
from .models import Company, Department, Designation, Employee, EmployeeAction, EmployeeDocument, JobGrade, employee_code, next_employee_number
from .serializers import (
    CancelActionSerializer,
    CloseInvestigationSerializer,
    CompanySerializer,
    DepartmentSerializer,
    DesignationSerializer,
    EmployeeCreateSerializer,
    EmployeeDetailSerializer,
    EmployeeActionSerializer,
    EmployeeDocumentSerializer,
    EmployeeListSerializer,
    JobGradeSerializer,
    LiftSuspensionSerializer,
)


@extend_schema(tags=["Employees"])
class CompanyViewSet(viewsets.ModelViewSet):
    serializer_class = CompanySerializer
    permission_classes = [require("structure.units.edit", read=("structure.units.view",))]
    queryset = Company.objects.all()


@extend_schema(tags=["Employees"])
class DepartmentViewSet(viewsets.ModelViewSet):
    """CRUD operations for Departments (everyone may read)."""

    serializer_class = DepartmentSerializer
    permission_classes = [require("structure.units.edit", read="any")]
    filterset_fields = ["is_active", "company"]
    search_fields = ["name", "code"]

    def get_queryset(self):
        return Department.objects.annotate(
            employee_count=Count("employees", filter=Q(employees__is_active=True))
        ).select_related("head", "parent")

    def perform_destroy(self, instance):
        # units under it would silently become top-level: they are moved first, on purpose
        under = list(instance.sub_departments.values_list("name", flat=True)[:5])
        if under:
            raise ValidationError({"detail": f"Units sit under this one ({', '.join(under)}). Move them before deleting it."})
        protected_destroy(instance, "department")


def protected_destroy(instance, label):
    """Delete unless employees still point at it (archived ones too): say so instead of a 500."""
    try:
        instance.delete()
    except ProtectedError:
        used = Employee.objects.filter(**{label: instance}).count()
        name = "job title" if label == "designation" else label
        hint = " Deactivate it instead." if label == "department" else ""
        where = f"{used} employee(s) (archived included)" if used else "other records (e.g. administrative actions)"
        raise ValidationError({"detail": f"This {name} is used by {where} and can't be deleted.{hint}"})


@extend_schema(tags=["Employees"])
class JobGradeViewSet(viewsets.ModelViewSet):
    """Job levels the company names itself, in order (everyone may read)."""

    serializer_class = JobGradeSerializer
    permission_classes = [require("structure.units.edit", read="any")]
    pagination_class = None

    def get_queryset(self):
        return JobGrade.objects.annotate(designation_count=Count("designations")).order_by("rank", "name")

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError:
            used = instance.designations.count()
            raise ValidationError({"detail": f"This job level is used by {used} job title(s) and can't be deleted."})

    @action(detail=True, methods=["post"])
    def move(self, request, pk=None):
        """{"direction": "up" | "down"}: swap with the neighbouring level."""
        grade = self.get_object()
        ordered = list(JobGrade.objects.order_by("rank", "name"))
        for i, g in enumerate(ordered, 1):  # tidy ranks to 1..n first
            if g.rank != i:
                JobGrade.objects.filter(pk=g.pk).update(rank=i)
                g.rank = i
        index = next(i for i, g in enumerate(ordered) if g.pk == grade.pk)
        other = index - 1 if request.data.get("direction") == "up" else index + 1
        if 0 <= other < len(ordered):
            a, b = ordered[index], ordered[other]
            JobGrade.objects.filter(pk=a.pk).update(rank=b.rank)
            JobGrade.objects.filter(pk=b.pk).update(rank=a.rank)
        return Response(JobGradeSerializer(self.get_queryset(), many=True).data)


@extend_schema(tags=["Employees"])
class DesignationViewSet(viewsets.ModelViewSet):
    """CRUD operations for Designations (everyone may read)."""

    serializer_class = DesignationSerializer
    permission_classes = [require("structure.units.edit", read="any")]
    search_fields = ["title"]

    def get_queryset(self):
        # an aggregate drops Meta.ordering: by job level (highest first), titles without one last
        return Designation.objects.select_related("grade").annotate(
            employee_count=Count("employees", filter=Q(employees__is_active=True))
        ).order_by(F("grade__rank").asc(nulls_last=True), "title")

    def perform_destroy(self, instance):
        protected_destroy(instance, "designation")


class EmployeeFilter(filters.FilterSet):
    birthday_month = filters.NumberFilter(field_name="date_of_birth", lookup_expr="month")
    joined_after = filters.DateFilter(field_name="date_of_joining", lookup_expr="gte")
    # ?no_job=true: employees whose job was deleted and who wait for a new one
    no_job = filters.BooleanFilter(field_name="designation", lookup_expr="isnull")

    class Meta:
        model = Employee
        fields = ["department", "designation", "employment_status", "employment_type", "shift", "reports_to"]


@extend_schema_view(
    list=extend_schema(tags=["Employees"]),
    retrieve=extend_schema(tags=["Employees"]),
    create=extend_schema(tags=["Employees"]),
    update=extend_schema(tags=["Employees"]),
    partial_update=extend_schema(tags=["Employees"]),
    destroy=extend_schema(tags=["Employees"]),
)
class EmployeeViewSet(viewsets.ModelViewSet):
    """
    Full CRUD for employee profiles.

    - List/Retrieve: Department Managers and above (managers see their team only,
      without salary/bank/ID fields)
    - Create/Update/Delete: HR Managers and above (delete = soft delete)
    """

    filterset_class = EmployeeFilter
    search_fields = [
        "employee_id",
        "user__first_name",
        "user__last_name",
        "user__email",
        "phone_number",
    ]
    ordering_fields = ["employee_id", "date_of_joining", "employment_status"]

    def get_queryset(self):
        if no_user(self):
            return Employee.objects.none()
        qs = Employee.objects.select_related(
            "user", "department", "designation", "reports_to__user", "shift"
        ).prefetch_related("work_locations")
        user = self.request.user
        # archived (soft-deleted) employees: HR only, via ?archived=true or the restore action
        if self.action == "restore":
            qs = qs.filter(is_active=False)
        elif self.request.query_params.get("archived") in ("1", "true") and can(user, "employees.files.archive"):
            qs = qs.filter(is_active=False)
        else:
            qs = qs.filter(is_active=True)
        if self.action == "list":
            action_service.sync_due_once_a_day()
            qs = qs.annotate(open_investigations=Count("actions", filter=Q(
                actions__action_type=EmployeeAction.ActionType.INVESTIGATION,
                actions__status=EmployeeAction.Status.OPEN,
            ))).order_by("employee_id")

        if not can_any(user, *DIRECTORY):
            qs = qs.filter(managed_employees_q(user) | Q(user=user)).distinct()
        return qs

    def get_serializer_class(self):
        if self.action == "list":
            return EmployeeListSerializer
        if self.action == "create":
            return EmployeeCreateSerializer
        return EmployeeDetailSerializer

    def get_permissions(self):
        if self.action == "create":
            return [require("employees.files.create")()]
        if self.action in ("update", "partial_update"):
            return [require("employees.files.edit")()]
        if self.action in ("destroy", "restore"):
            return [require("employees.files.archive")()]
        return [require(*DIRECTORY, "team.members.view")()]

    def perform_destroy(self, instance):
        """Soft-delete instead of hard delete; the login is disabled too."""
        instance.soft_delete()
        instance.user.is_active = False
        instance.user.save(update_fields=["is_active"])

    @action(detail=False, methods=["get"], url_path="next-number")
    def next_number(self, request):
        """The number the next new employee will get (shown in the form; given for real on save)."""
        if not can(request.user, "employees.files.create"):
            raise PermissionDenied()
        return Response({"success": True, "data": {"number": next_employee_number()}})

    @extend_schema(parameters=[OpenApiParameter(f, str) for f in ("employee_id", "email", "national_id",
                                                                   "biometric_id", "exclude")])
    @action(detail=False, methods=["get"], url_path="check-unique")
    def check_unique(self, request):
        """Live check while filling the form: who already uses each given value (archived included)."""
        from .uniqueness import FIELDS, find

        if not can_any(request.user, "employees.files.create", "employees.files.edit"):
            raise PermissionDenied()
        exclude = None
        if request.query_params.get("exclude"):
            exclude = Employee.objects.filter(pk=request.query_params["exclude"]).first()
        data = {f: find(f, request.query_params[f], exclude) for f in FIELDS if f in request.query_params}
        return Response({"success": True, "data": data})

    @action(detail=True, methods=["post"])
    def restore(self, request, pk=None):
        """Bring an archived employee back to the lists (login re-enabled unless they left)."""
        employee = self.get_object()
        employee.restore()
        if employee.employment_status not in action_service.LEFT and not employee.user.is_active:
            employee.user.is_active = True
            employee.user.save(update_fields=["is_active"])
        return Response({"success": True, "data": EmployeeListSerializer(employee, context={"request": request}).data})

    @action(detail=False, methods=["get"], url_path="org-chart")
    def org_chart(self, request):
        """Flat list with reports_to links — build the tree client-side."""
        rows = self.get_queryset().values(
            "id", "employee_id", "department__code", "user__first_name", "user__last_name", "reports_to",
            "department__name", "department__name_en", "designation__title", "designation__title_en",
        )
        return Response({"success": True, "data": [
            {
                "id": r["id"], "employee_id": r["employee_id"],
                "employee_code": employee_code(r["department__code"], r["employee_id"]),
                "name": f"{r['user__first_name']} {r['user__last_name']}".strip(),
                "reports_to": r["reports_to"], "department": localized(r["department__name"], r["department__name_en"]),
                "designation": localized(r["designation__title"], r["designation__title_en"]),
            }
            for r in rows
        ]})

    @action(detail=False, methods=["get"])
    def celebrations(self, request):
        """Birthdays and work anniversaries in the next N days (default 30)."""
        days = min(int(request.query_params.get("days", 30)), 90)
        return Response({"success": True, "data": upcoming_celebrations(self.get_queryset(), days)})


def upcoming_celebrations(queryset, days=30):
    today = local_today()
    end = today + timedelta(days=days)
    result = []
    for emp in queryset.select_related("user", "department"):
        for kind, base in (("birthday", emp.date_of_birth), ("anniversary", emp.date_of_joining)):
            if base is None:
                continue
            for year in (today.year, today.year + 1):
                try:
                    occurrence = base.replace(year=year)
                except ValueError:  # 29 Feb
                    occurrence = base.replace(year=year, day=28)
                if today <= occurrence <= end:
                    years = year - base.year
                    if kind == "anniversary" and years < 1:
                        break
                    result.append({
                        "type": kind,
                        "date": occurrence,
                        "years": years if kind == "anniversary" else None,
                        "employee": str(emp.id),
                        "employee_name": emp.full_name,
                        "department_name": emp.department_name,
                        "profile_picture": emp.profile_picture.url if emp.profile_picture else None,
                    })
                    break
    return sorted(result, key=lambda r: r["date"])


class DocumentFilter(filters.FilterSet):
    expiring_within_days = filters.NumberFilter(method="filter_expiring")

    class Meta:
        model = EmployeeDocument
        fields = ["employee", "doc_type"]

    def filter_expiring(self, qs, name, value):
        today = local_today()
        return qs.filter(expiry_date__gte=today, expiry_date__lte=today + timedelta(days=int(value)))


@extend_schema(tags=["Employees"])
class EmployeeDocumentViewSet(viewsets.ModelViewSet):
    """Employee documents (HR). Employees see their own via /me/documents/."""

    serializer_class = EmployeeDocumentSerializer
    permission_classes = [require("employees.files.edit", read=("employees.files.view",))]
    filterset_class = DocumentFilter
    search_fields = ["title", "document_number", "employee__employee_id", "employee__user__first_name"]

    def get_queryset(self):
        return EmployeeDocument.objects.select_related("employee__user")


class ActionFilter(filters.FilterSet):
    from_date = filters.DateFilter(field_name="action_date", lookup_expr="gte")
    to_date = filters.DateFilter(field_name="action_date", lookup_expr="lte")
    department = filters.UUIDFilter(field_name="employee__department")

    class Meta:
        model = EmployeeAction
        fields = ["employee", "action_type", "status", "parent"]


ACTION_READ = ("employees.actions.view", "team.members.view")


@extend_schema(tags=["Employees"])
class EmployeeActionViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin,
                            mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    Administrative actions: investigation, suspension, penalties, rewards, end of service.
    HR (employees.manage) records them; employees.view / team managers read them.
    """

    serializer_class = EmployeeActionSerializer
    permission_classes = [require("employees.actions.manage", read=ACTION_READ)]
    filterset_class = ActionFilter
    search_fields = ["reference", "subject", "employee__employee_id", "employee__user__first_name",
                     "employee__user__last_name"]
    ordering_fields = ["action_date", "created_at", "action_type", "status"]
    http_method_names = ["get", "post", "patch"]

    def get_queryset(self):
        if no_user(self):
            return EmployeeAction.objects.none()
        qs = EmployeeAction.objects.select_related(
            "employee__user", "employee__department", "employee__designation", "parent", "created_by", "closed_by",
            "new_designation", "new_department", "previous_designation", "previous_department",
        ).prefetch_related("children")
        user = self.request.user
        if not can(user, "employees.actions.view"):
            qs = qs.filter(managed_employees_q(user, "employee__")).exclude(employee__user=user).distinct()
        if self.action == "list":
            action_service.sync_due_once_a_day()
        return qs

    def perform_create(self, serializer):
        serializer.instance = action_service.create(serializer.validated_data, self.request.user)

    def perform_update(self, serializer):
        serializer.instance = action_service.update(serializer.instance, serializer.validated_data, self.request.user)

    def _done(self, obj):
        obj = self.get_queryset().get(pk=obj.pk)
        return Response({"success": True, "data": EmployeeActionSerializer(obj, context={"request": self.request}).data})

    @extend_schema(request=CloseInvestigationSerializer)
    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        """Close an investigation: CLEARED, or PENALIZED with `penalty` (a new action's fields)."""
        investigation = self.get_object()
        body = CloseInvestigationSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        penalty = None
        if body.validated_data["outcome"] == EmployeeAction.Outcome.PENALIZED:
            raw = body.validated_data.get("penalty") or {}
            if raw.get("action_type") not in action_service.PENALTIES:
                raise ValidationError({"penalty": "Choose the penalty to impose."})
            data = {**raw, "employee": str(investigation.employee_id)}
            data.setdefault("subject", investigation.subject)
            data.setdefault("action_date", str(action_service.local_today()))
            check = EmployeeActionSerializer(data=data, context={"request": request})
            if not check.is_valid():
                raise ValidationError({"penalty": check.errors})
            penalty = {k: v for k, v in check.validated_data.items() if k not in ("employee", "parent", "suspend")}
        action_service.close_investigation(
            investigation, request.user, body.validated_data["outcome"], body.validated_data["outcome_notes"], penalty,
        )
        return self._done(investigation)

    @extend_schema(request=LiftSuspensionSerializer)
    @action(detail=True, methods=["post"])
    def lift(self, request, pk=None):
        """End a running suspension; the employee returns on `return_date` (default today)."""
        body = LiftSuspensionSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        obj = action_service.lift_suspension(self.get_object(), request.user, body.validated_data.get("return_date"))
        return self._done(obj)

    @extend_schema(request=CancelActionSerializer)
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        """Cancel an action and undo its effects (status, payroll, login)."""
        body = CancelActionSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        obj = action_service.cancel(self.get_object(), request.user, body.validated_data["reason"])
        return self._done(obj)

    @extend_schema(parameters=[OpenApiParameter("lang", str)], responses={(200, "application/pdf"): bytes})
    @action(detail=True, methods=["get"])
    def pdf(self, request, pk=None):
        """The action as a signable letter / decision (investigation notice, penalty, end of service...)."""
        obj = self.get_object()
        return file_response(documents.action_letter(obj, lang_of(request)),
                             f"{obj.reference}_{obj.employee.code}", "pdf")

    @extend_schema(parameters=[OpenApiParameter("lang", str)], responses={(200, "application/pdf"): bytes})
    @action(detail=True, methods=["get"])
    def minutes(self, request, pk=None):
        """Investigation minutes to fill in during the session."""
        obj = self.get_object()
        if obj.action_type != EmployeeAction.ActionType.INVESTIGATION:
            raise ValidationError({"detail": "Only for investigations."})
        return file_response(documents.investigation_minutes(obj, lang_of(request)), f"{obj.reference}_minutes", "pdf")

    @extend_schema(
        parameters=[OpenApiParameter("output", str, description="pdf | xlsx"), OpenApiParameter("lang", str)],
        responses={(200, "application/octet-stream"): bytes},
    )
    @action(detail=False, methods=["get"])
    def export(self, request):
        """Actions report with the list filters applied."""
        if not can_any(request.user, *ACTION_READ):
            raise PermissionDenied()
        kind = export_kind(request)
        content, stem = documents.actions_report(
            self.filter_queryset(self.get_queryset()), lang_of(request), kind,
            request.query_params.get("from_date"), request.query_params.get("to_date"),
            show_amounts=can(request.user, "employees.sensitive.view"),
        )
        return file_response(content, stem, kind)
