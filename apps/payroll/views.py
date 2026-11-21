"""Views for the Payroll module."""
from django.db.models import Count, Q
from django.http import HttpResponse
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsOwnerOr, can, can_any, no_user, require

ELEMENTS = require("payroll.elements.manage")
RUNS = require("payroll.runs.prepare", read=("payroll.runs.view",))
PREPARE = require("payroll.runs.prepare")
LOANS = require("payroll.loans.manage")
POLICIES = require("payroll.policies.manage")
STATUTORY = require("payroll.statutory.manage")

from . import pdf
from apps.employees.models import Employee

from .models import (
    EmployeeSalary,
    Loan,
    PayrollPolicy,
    PayrollRun,
    PayrollSettings,
    Payslip,
    SalaryComponent,
    SalaryStructure,
)
from .serializers import (
    EmployeeSalarySerializer,
    GeneratePayrollSerializer,
    LoanSerializer,
    PayrollPolicySerializer,
    PayrollRunSerializer,
    PayrollSettingsSerializer,
    PolicyAssignSerializer,
    StructureAssignSerializer,
    PayslipSerializer,
    SalaryComponentSerializer,
    SalaryStructureSerializer,
)
from .services import PayrollService, create_loan, payslip_visible_to_employee_q


@extend_schema(tags=["Payroll"])
class SalaryComponentViewSet(viewsets.ModelViewSet):
    serializer_class = SalaryComponentSerializer
    permission_classes = [ELEMENTS]
    queryset = SalaryComponent.objects.all()
    filterset_fields = ["component_type", "is_active"]
    search_fields = ["name", "code"]


@extend_schema(tags=["Payroll"])
class SalaryStructureViewSet(viewsets.ModelViewSet):
    serializer_class = SalaryStructureSerializer
    permission_classes = [ELEMENTS]
    search_fields = ["name"]

    def get_queryset(self):
        current = Q(employeesalary__is_current=True, employeesalary__employee__is_active=True)
        return (
            SalaryStructure.objects.prefetch_related("structure_components__component")
            .annotate(employee_count=Count("employeesalary", filter=current))
            .order_by("name")
        )

    @extend_schema(request=StructureAssignSerializer)
    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        """Put employees (and/or departments) on this structure from a date; keeps each one's basic salary."""
        from django.db import transaction

        structure = self.get_object()
        s = StructureAssignSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        employees = Employee.objects.filter(is_active=True).filter(
            Q(id__in=d["employees"]) | Q(department__in=d["departments"])
        )
        count = 0
        with transaction.atomic():
            for employee in employees:
                EmployeeSalary.objects.filter(employee=employee, is_current=True).update(
                    is_current=False, effective_to=d["effective_from"]
                )
                EmployeeSalary.objects.create(
                    employee=employee, salary_structure=structure,
                    base_salary=employee.base_salary if employee.base_salary > 0 else structure.base_salary,
                    effective_from=d["effective_from"], is_current=True,
                )
                count += 1
        return Response({"success": True, "count": count})


@extend_schema(tags=["Payroll"])
class EmployeeSalaryViewSet(viewsets.ModelViewSet):
    serializer_class = EmployeeSalarySerializer
    permission_classes = [ELEMENTS]
    filterset_fields = ["employee", "is_current"]

    def get_queryset(self):
        return EmployeeSalary.objects.select_related("employee__user", "salary_structure")

    def perform_create(self, serializer):
        salary = serializer.save()
        if salary.is_current:
            # Only one current assignment per employee
            EmployeeSalary.objects.filter(employee=salary.employee, is_current=True).exclude(pk=salary.pk).update(
                is_current=False, effective_to=salary.effective_from
            )


@extend_schema(tags=["Payroll"])
class PayrollRunViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin,
                        viewsets.GenericViewSet):
    """Payroll runs. Use the `generate` action to create one (no direct POST)."""

    serializer_class = PayrollRunSerializer
    permission_classes = [RUNS]
    queryset = PayrollRun.objects.select_related("processed_by", "approved_by")
    filterset_fields = ["year", "month", "status"]

    def _ok(self, run, code=status.HTTP_200_OK):
        return Response({"success": True, "data": PayrollRunSerializer(run).data}, status=code)

    @extend_schema(request=GeneratePayrollSerializer)
    @action(detail=False, methods=["post"], url_path="generate", permission_classes=[PREPARE])
    def generate(self, request):
        """Generate (or regenerate an unapproved) payroll for a month."""
        serializer = GeneratePayrollSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        run = PayrollService().generate_monthly_payroll(
            year=serializer.validated_data["year"],
            month=serializer.validated_data["month"],
            processed_by=request.user,
            regenerate=serializer.validated_data["regenerate"],
        )
        return self._ok(run, status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="approve", permission_classes=[require("payroll.runs.approve")])
    def approve(self, request, pk=None):
        """Approve a completed run — payslips become visible to employees."""
        return self._ok(PayrollService().approve(self.get_object(), request.user))

    @action(detail=True, methods=["post"], url_path="mark-paid", permission_classes=[PREPARE])
    def mark_paid(self, request, pk=None):
        return self._ok(PayrollService().mark_paid(self.get_object()))

    @action(detail=True, methods=["post"], url_path="cancel", permission_classes=[PREPARE])
    def cancel(self, request, pk=None):
        return self._ok(PayrollService().cancel(self.get_object()))

    @action(detail=True, methods=["get"], url_path="export")
    def export(self, request, pk=None):
        """
        Bank / accounting export of the run: CSV by default, or the full payroll
        report with `?output=xlsx` (with a bank sheet) / `?output=pdf`.
        """
        import csv
        import io

        from apps.core.documents import export_kind, file_response, lang_of

        from . import documents

        run = self.get_object()
        if request.query_params.get("output"):
            kind = export_kind(request)
            content, stem = documents.payroll_report(run, lang_of(request), kind)
            return file_response(content, stem, kind)
        out = io.StringIO()
        out.write("﻿")  # Excel-friendly UTF-8
        writer = csv.writer(out)
        writer.writerow([
            "Employee ID", "Name", "Department", "Bank", "Account", "Gross", "Deductions",
            "Tax", "Net", "Insurance (employee)", "Insurance (employer)",
        ])
        for s in run.payslips.select_related("employee__user", "employee__department"):
            e = s.employee
            writer.writerow([
                e.code, e.full_name, e.department_name, e.bank_name, e.bank_account_number,
                s.gross_salary, s.total_deductions, s.total_tax, s.net_salary,
                s.insurance_employee, s.insurance_employer,
            ])
        response = HttpResponse(out.getvalue(), content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="payroll_{run.year}_{run.month:02d}.csv"'
        return response


@extend_schema(tags=["Payroll"])
class PayslipViewSet(viewsets.ReadOnlyModelViewSet):
    """
    payroll.view / payroll.manage see every payslip; everybody else (including
    managers) sees only their own, and only once the run is approved.
    """

    serializer_class = PayslipSerializer
    permission_classes = [IsOwnerOr]
    owner_or_perm = ("payroll.payslips.view",)
    filterset_fields = ["employee", "payroll_run", "payroll_run__year", "payroll_run__month"]

    def get_queryset(self):
        if no_user(self):
            return Payslip.objects.none()
        qs = Payslip.objects.select_related(
            "employee__user", "employee__department", "employee__designation", "payroll_run"
        ).prefetch_related("line_items").order_by("-payroll_run__year", "-payroll_run__month")
        user = self.request.user
        if not can(user, "payroll.payslips.view"):
            qs = qs.filter(employee__user=user).filter(payslip_visible_to_employee_q())
        return qs

    @action(detail=True, methods=["get"], url_path="download")
    def download_pdf(self, request, pk=None):
        """Download the payslip as PDF."""
        payslip = self.get_object()
        run = payslip.payroll_run
        response = HttpResponse(pdf.payslip_pdf(payslip), content_type="application/pdf")
        filename = f"payslip_{payslip.employee.code}_{run.year}_{run.month:02d}.pdf"
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


@extend_schema(tags=["Payroll"])
class LoanViewSet(viewsets.ModelViewSet):
    """Salary advances / loans (HR). Usually created automatically from approved requests."""

    serializer_class = LoanSerializer
    permission_classes = [LOANS]
    filterset_fields = ["employee", "status"]

    def get_queryset(self):
        return Loan.objects.select_related("employee__user").prefetch_related("installment_set")

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        loan = create_loan(
            d["employee"], d["amount"], d.get("installments_count", 1),
            start=(d["start_year"], d["start_month"]), notes=d.get("notes", ""),
        )
        return Response(LoanSerializer(loan).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        loan = self.get_object()
        loan.status = Loan.Status.CANCELLED
        loan.save(update_fields=["status", "updated_at"])
        loan.installment_set.filter(is_paid=False).delete()
        return Response(LoanSerializer(loan).data)


@extend_schema(tags=["Payroll"])
class PayrollPolicyViewSet(viewsets.ModelViewSet):
    """
    Payroll policies: company rules per employee group (day/hour value,
    overtime, absence and lateness penalties, insurance / tax switches).
    Each employee follows one policy; employees without one follow the default.
    """

    serializer_class = PayrollPolicySerializer
    permission_classes = [POLICIES]
    search_fields = ["name"]

    def get_queryset(self):
        active = Q(employees__is_active=True)
        return PayrollPolicy.objects.annotate(employee_count=Count("employees", filter=active)).order_by(
            "-is_default", "name"
        )

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        # Employees without a policy (or on an inactive one) follow the default
        fallback = Employee.objects.filter(is_active=True).filter(
            Q(payroll_policy__isnull=True) | Q(payroll_policy__is_active=False)
        ).count()
        for row in response.data.get("results", response.data):
            if row["is_default"]:
                row["employee_count"] += fallback
        return response

    def perform_destroy(self, instance):
        from apps.core.exceptions import WorkflowError

        if instance.is_default:
            raise WorkflowError("The default policy cannot be deleted.")
        instance.employees.update(payroll_policy=None)  # back to the default policy
        instance.delete()

    @extend_schema(request=PolicyAssignSerializer)
    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        """Move employees (and/or whole departments) to this policy."""
        policy = self.get_object()
        s = PolicyAssignSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        employees = Employee.objects.filter(
            Q(id__in=s.validated_data["employees"]) | Q(department__in=s.validated_data["departments"])
        )
        count = 0
        for employee in employees:  # one by one so the audit log records each change
            employee.payroll_policy = None if policy.is_default else policy
            employee.save(update_fields=["payroll_policy", "updated_at"])
            count += 1
        return Response({"success": True, "count": count})

    @action(detail=True, methods=["get"])
    def members(self, request, pk=None):
        """Active employees following this policy."""
        policy = self.get_object()
        qs = Employee.objects.filter(is_active=True).select_related("user", "department")
        if policy.is_default:
            qs = qs.filter(Q(payroll_policy=policy) | Q(payroll_policy__isnull=True) | Q(payroll_policy__is_active=False))
        else:
            qs = qs.filter(payroll_policy=policy)
        data = [
            {"id": e.id, "employee_id": e.employee_id, "employee_code": e.code, "full_name": e.full_name,
             "department_name": e.department_name, "is_insured": e.is_insured}
            for e in qs.order_by("employee_id")
        ]
        return Response({"success": True, "count": len(data), "data": data})


@extend_schema(tags=["Payroll"], request=PayrollSettingsSerializer, responses=PayrollSettingsSerializer)
class PayrollSettingsView(APIView):
    """Statutory figures for everyone: social insurance rates and wage limits, income tax brackets."""

    permission_classes = [STATUTORY]

    def get(self, request):
        return Response(PayrollSettingsSerializer(PayrollSettings.load()).data)

    def patch(self, request):
        serializer = PayrollSettingsSerializer(PayrollSettings.load(), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
