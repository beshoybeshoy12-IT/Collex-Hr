"""PDF generation for payslips and HR letters (reportlab)."""

import io

from django.conf import settings
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas

TYPE_LABELS = {"EARNING": "Earning", "DEDUCTION": "Deduction", "TAX": "Tax"}


def _company():
    """These documents are in English."""
    from apps.core.utils import company_name

    return company_name("en")


def _money(value):
    return f"{settings.CURRENCY} {value:,.2f}"


def _header(p, width, height, title, subtitle=""):
    p.setFillColor(colors.HexColor("#4c1d95"))
    p.rect(0, height - 1.1 * inch, width, 1.1 * inch, stroke=0, fill=1)
    p.setFillColor(colors.white)
    p.setFont("Helvetica-Bold", 16)
    p.drawString(0.8 * inch, height - 0.6 * inch, _company())
    p.setFont("Helvetica", 11)
    p.drawRightString(width - 0.8 * inch, height - 0.6 * inch, title)
    if subtitle:
        p.setFont("Helvetica", 9)
        p.drawRightString(width - 0.8 * inch, height - 0.85 * inch, subtitle)
    p.setFillColor(colors.black)


def payslip_pdf(payslip) -> bytes:
    employee = payslip.employee
    run = payslip.payroll_run
    buffer = io.BytesIO()
    p = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    _header(p, width, height, "PAYSLIP", f"Period: {run.year}-{run.month:02d}")

    y = height - 1.6 * inch
    p.setFont("Helvetica-Bold", 12)
    p.drawString(0.8 * inch, y, employee.full_name)
    p.setFont("Helvetica", 9)
    info = [
        ("Employee ID", employee.code),
        ("Department", employee.department_name),
        ("Designation", employee.designation_title),
        ("Working days", str(payslip.working_days)),
        ("Present days", str(payslip.present_days)),
        ("Unpaid days", str(payslip.unpaid_days)),
        ("Overtime hours", str(payslip.overtime_hours)),
    ]
    for i, (label, value) in enumerate(info):
        col = 0.8 * inch if i % 2 == 0 else width / 2
        row = y - 0.25 * inch * (i // 2 + 1)
        p.drawString(col, row, f"{label}: {value}")

    y = y - 0.25 * inch * (len(info) // 2 + 2) - 0.2 * inch
    p.setFont("Helvetica-Bold", 10)
    p.drawString(0.8 * inch, y, "Component")
    p.drawString(4.2 * inch, y, "Type")
    p.drawRightString(width - 0.8 * inch, y, "Amount")
    y -= 0.1 * inch
    p.line(0.8 * inch, y, width - 0.8 * inch, y)
    y -= 0.22 * inch

    p.setFont("Helvetica", 10)
    for item in payslip.line_items.all().order_by("component_type", "created_at"):
        p.drawString(0.8 * inch, y, item.component_name[:60])
        p.drawString(4.2 * inch, y, TYPE_LABELS.get(item.component_type, item.component_type))
        sign = "-" if item.component_type in ("DEDUCTION", "TAX") else ""
        p.drawRightString(width - 0.8 * inch, y, f"{sign}{item.amount:,.2f}")
        y -= 0.22 * inch
        if y < 1.5 * inch:
            p.showPage()
            y = height - 1 * inch
            p.setFont("Helvetica", 10)

    y -= 0.15 * inch
    p.line(0.8 * inch, y, width - 0.8 * inch, y)
    y -= 0.25 * inch
    for label, value, bold in (
        ("Gross salary", payslip.gross_salary, False),
        ("Total deductions", payslip.total_deductions, False),
        ("Tax", payslip.total_tax, False),
        ("NET SALARY", payslip.net_salary, True),
    ):
        p.setFont("Helvetica-Bold" if bold else "Helvetica", 12 if bold else 10)
        p.drawString(0.8 * inch, y, label)
        p.drawRightString(width - 0.8 * inch, y, _money(value))
        y -= 0.25 * inch

    p.setFont("Helvetica-Oblique", 8)
    p.setFillColor(colors.grey)
    p.drawString(0.8 * inch, 0.6 * inch, f"Generated {timezone.localtime():%Y-%m-%d %H:%M} — computer-generated document.")
    p.showPage()
    p.save()
    return buffer.getvalue()


def letter_pdf(employee, title, paragraphs, addressed_to="") -> bytes:
    """Generic one-page HR letter (salary certificate, experience letter)."""
    buffer = io.BytesIO()
    p = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    _header(p, width, height, title.upper(), f"Date: {timezone.localdate():%Y-%m-%d}")

    y = height - 1.8 * inch
    p.setFont("Helvetica-Bold", 11)
    p.drawString(0.8 * inch, y, f"To: {addressed_to or 'Whom It May Concern'}")
    y -= 0.5 * inch
    p.setFont("Helvetica", 11)
    max_chars = 90
    for para in paragraphs:
        words, line = para.split(), ""
        for word in words:
            if len(line) + len(word) + 1 > max_chars:
                p.drawString(0.8 * inch, y, line)
                y -= 0.22 * inch
                line = word
            else:
                line = f"{line} {word}".strip()
        if line:
            p.drawString(0.8 * inch, y, line)
            y -= 0.22 * inch
        y -= 0.18 * inch

    y -= 0.6 * inch
    p.setFont("Helvetica-Bold", 11)
    p.drawString(0.8 * inch, y, "Human Resources Department")
    p.setFont("Helvetica", 10)
    p.drawString(0.8 * inch, y - 0.22 * inch, _company())
    p.showPage()
    p.save()
    return buffer.getvalue()


def salary_certificate(employee, addressed_to="") -> bytes:
    from .models import EmployeeSalary

    current = EmployeeSalary.objects.filter(employee=employee, is_current=True).first()
    base = current.base_salary if current else employee.base_salary
    paragraphs = [
        f"This is to certify that {employee.full_name} (Employee ID {employee.code}) has been "
        f"employed by {_company()} since {employee.date_of_joining:%d %B %Y} and currently "
        f"holds the position of {employee.designation_title} in the {employee.department_name} department.",
        f"The employee's current monthly basic salary is {_money(base)}.",
        "This certificate has been issued upon the employee's request without any liability on the company.",
    ]
    return letter_pdf(employee, "Salary Certificate", paragraphs, addressed_to)


def experience_letter(employee, addressed_to="") -> bytes:
    until = f"until {employee.date_of_leaving:%d %B %Y}" if employee.date_of_leaving else "to date"
    paragraphs = [
        f"This is to certify that {employee.full_name} (Employee ID {employee.code}) has worked at "
        f"{_company()} from {employee.date_of_joining:%d %B %Y} {until}, "
        f"as {employee.designation_title} in the {employee.department_name} department.",
        "This letter has been issued upon the employee's request.",
    ]
    return letter_pdf(employee, "Experience Letter", paragraphs, addressed_to)
