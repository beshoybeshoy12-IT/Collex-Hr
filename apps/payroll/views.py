"""Views for the Payroll module."""
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.permissions import IsHRManager, IsSuperAdmin, IsOwnerOrHR

from .models import (
    SalaryComponent, SalaryStructure, EmployeeSalary,
    PayrollRun, Payslip,
)
from .serializers import (
    SalaryComponentSerializer, SalaryStructureSerializer,
    EmployeeSalarySerializer, PayrollRunSerializer,
    PayslipSerializer, GeneratePayrollSerializer,
)
from .services import PayrollService


@extend_schema(tags=["Payroll"])
class SalaryComponentViewSet(viewsets.ModelViewSet):
    serializer_class = SalaryComponentSerializer
    permission_classes = [IsHRManager]
    queryset = SalaryComponent.objects.all()
    filterset_fields = ["component_type", "is_active"]
    search_fields = ["name", "code"]


@extend_schema(tags=["Payroll"])
class SalaryStructureViewSet(viewsets.ModelViewSet):
    serializer_class = SalaryStructureSerializer
    permission_classes = [IsHRManager]
    queryset = SalaryStructure.objects.prefetch_related("structure_components__component").all()
    search_fields = ["name"]


@extend_schema(tags=["Payroll"])
class EmployeeSalaryViewSet(viewsets.ModelViewSet):
    serializer_class = EmployeeSalarySerializer
    permission_classes = [IsHRManager]
    filterset_fields = ["employee", "is_current"]

    def get_queryset(self):
        return EmployeeSalary.objects.select_related(
            "employee__user", "salary_structure"
        )


@extend_schema(tags=["Payroll"])
class PayrollRunViewSet(viewsets.ModelViewSet):
    serializer_class = PayrollRunSerializer
    permission_classes = [IsHRManager]
    queryset = PayrollRun.objects.all()
    filterset_fields = ["year", "month", "status"]

    @action(detail=False, methods=["post"], url_path="generate", permission_classes=[IsSuperAdmin])
    def generate(self, request):
        """Trigger payroll generation for a specific month."""
        serializer = GeneratePayrollSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        service = PayrollService()
        payroll_run = service.generate_monthly_payroll(
            year=serializer.validated_data["year"],
            month=serializer.validated_data["month"],
            processed_by=request.user,
        )
        return Response(
            {"success": True, "data": PayrollRunSerializer(payroll_run).data},
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"], url_path="approve", permission_classes=[IsSuperAdmin])
    def approve(self, request, pk=None):
        """Approve a completed payroll run."""
        payroll_run = self.get_object()
        if payroll_run.status != PayrollRun.Status.COMPLETED:
            return Response({"error": "Only completed payrolls can be approved."}, status=400)
        payroll_run.status = PayrollRun.Status.APPROVED
        payroll_run.approved_by = request.user
        payroll_run.save()
        return Response({"success": True, "data": PayrollRunSerializer(payroll_run).data})


import io
from django.http import FileResponse
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import inch

@extend_schema(tags=["Payroll"])
class PayslipViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = PayslipSerializer

    def get_queryset(self):
        qs = Payslip.objects.select_related("employee__user", "payroll_run").prefetch_related("line_items")
        user = self.request.user
        if user.role == "EMPLOYEE":
            qs = qs.filter(employee__user=user)
        return qs

    def get_permissions(self):
        return [IsOwnerOrHR()]

    @action(detail=True, methods=["get"], url_path="download")
    def download_pdf(self, request, pk=None):
        """Generate and download a PDF payslip."""
        payslip = self.get_object()
        employee = payslip.employee

        # Create a file-like buffer to receive PDF data.
        buffer = io.BytesIO()

        # Create the PDF object, using the buffer as its "file."
        p = canvas.Canvas(buffer, pagesize=A4)
        width, height = A4

        # Header
        p.setFont("Helvetica-Bold", 16)
        p.drawCentredString(width/2, height - 1*inch, "COLLEX ERP - PAYSLIP")
        
        p.setFont("Helvetica", 10)
        p.drawCentredString(width/2, height - 1.3*inch, f"Payroll Period: {payslip.payroll_run.year}-{payslip.payroll_run.month:02d}")

        # Employee Info
        p.setFont("Helvetica-Bold", 12)
        p.drawString(1*inch, height - 2*inch, f"Employee: {employee.full_name}")
        p.setFont("Helvetica", 10)
        p.drawString(1*inch, height - 2.2*inch, f"ID: {employee.employee_id}")
        p.drawString(1*inch, height - 2.4*inch, f"Department: {employee.department_name}")
        p.drawString(1*inch, height - 2.6*inch, f"Designation: {employee.designation_title}")

        # Table Header
        y = height - 3.5*inch
        p.setFont("Helvetica-Bold", 10)
        p.drawString(1*inch, y, "Component")
        p.drawString(4*inch, y, "Type")
        p.drawRightString(width - 1*inch, y, "Amount")
        
        y -= 0.1*inch
        p.line(1*inch, y, width - 1*inch, y)
        y -= 0.2*inch

        # Line Items
        p.setFont("Helvetica", 10)
        for item in payslip.line_items.all():
            p.drawString(1*inch, y, item.component_name)
            p.drawString(4*inch, y, item.component_type)
            p.drawRightString(width - 1*inch, y, f"{item.amount:,.2f}")
            y -= 0.2*inch
            if y < 1*inch:
                p.showPage()
                y = height - 1*inch

        # Summary
        y -= 0.4*inch
        p.line(1*inch, y, width - 1*inch, y)
        y -= 0.2*inch
        p.setFont("Helvetica-Bold", 11)
        p.drawString(1*inch, y, "Net Salary")
        p.drawRightString(width - 1*inch, y, f"AED {payslip.net_salary:,.2f}")

        # Finalize PDF
        p.showPage()
        p.save()

        # FileResponse sets the Content-Disposition header so that browsers
        # present the option to save the file.
        buffer.seek(0)
        filename = f"payslip_{employee.employee_id}_{payslip.payroll_run.year}_{payslip.payroll_run.month}.pdf"
        return FileResponse(buffer, as_attachment=True, filename=filename)
