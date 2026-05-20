"""
Payroll Calculation Engine — Service Layer.

Formula: Net Salary = Base + Allowances - Deductions - Taxes
Integrates with Attendance for working days / overtime.
"""
import logging
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from apps.core.exceptions import PayrollCalculationError
from apps.employees.models import Employee
from apps.attendance.services import AttendanceService
from .models import (
    EmployeeSalary, PayrollRun, Payslip, PayslipLineItem,
    SalaryComponent, StructureComponent,
)

logger = logging.getLogger(__name__)


class PayrollService:
    """Encapsulates all payroll calculation and generation logic."""

    def __init__(self):
        self.attendance_service = AttendanceService()

    @transaction.atomic
    def generate_monthly_payroll(self, year: int, month: int, processed_by=None) -> PayrollRun:
        """Generate payroll for all active employees for a given month."""
        # Prevent duplicate runs
        if PayrollRun.objects.filter(year=year, month=month).exclude(status="CANCELLED").exists():
            raise PayrollCalculationError(f"Payroll for {year}-{month:02d} already exists.")

        payroll_run = PayrollRun.objects.create(
            title=f"Payroll - {year}-{month:02d}",
            year=year, month=month,
            status=PayrollRun.Status.PROCESSING,
            processed_by=processed_by,
        )

        active_employees = Employee.objects.filter(
            employment_status="ACTIVE", is_active=True
        ).select_related("user")

        total_gross = Decimal("0")
        total_deductions = Decimal("0")
        total_net = Decimal("0")
        count = 0

        for employee in active_employees:
            try:
                payslip = self._generate_employee_payslip(payroll_run, employee, year, month)
                total_gross += payslip.gross_salary
                total_deductions += payslip.total_deductions + payslip.total_tax
                total_net += payslip.net_salary
                count += 1
            except Exception as e:
                logger.error("Payroll error for %s: %s", employee.employee_id, str(e), exc_info=True)

        payroll_run.total_gross = total_gross
        payroll_run.total_deductions = total_deductions
        payroll_run.total_net = total_net
        payroll_run.employee_count = count
        payroll_run.status = PayrollRun.Status.COMPLETED
        payroll_run.save()

        logger.info("Payroll %s-%02d complete: %d employees, net=%.2f", year, month, count, total_net)
        return payroll_run

    def _generate_employee_payslip(self, payroll_run, employee, year, month):
        """Calculate and create a payslip for a single employee."""
        # Get current salary assignment
        salary_assignment = EmployeeSalary.objects.filter(
            employee=employee, is_current=True
        ).select_related("salary_structure").first()

        if not salary_assignment:
            raise PayrollCalculationError(f"No salary structure for {employee.employee_id}")

        structure = salary_assignment.salary_structure
        base_salary = salary_assignment.base_salary

        # Get attendance summary
        attendance = self.attendance_service.get_employee_monthly_summary(employee, year, month)
        working_days = attendance["present_days"] + attendance["absent_days"] + attendance["half_days"]
        present_days = attendance["present_days"]
        absent_days = attendance["absent_days"]

        # Pro-rate base salary for absent days
        if working_days > 0:
            daily_rate = base_salary / Decimal(str(working_days))
            effective_base = daily_rate * Decimal(str(present_days))
            effective_base += daily_rate * Decimal("0.5") * Decimal(str(attendance["half_days"]))
        else:
            effective_base = base_salary
            daily_rate = Decimal("0")

        # Late minutes penalty (deduct 0.5 days if > 120 mins)
        late_penalty_amount = Decimal("0")
        if attendance.get("total_late_minutes", 0) > 120 and daily_rate > 0:
            late_penalty_amount = daily_rate * Decimal("0.5")

        # Calculate components
        earnings, deductions, taxes = self._calculate_components(structure, effective_base)

        gross_salary = effective_base + sum(e["amount"] for e in earnings)
        total_deductions_amt = sum(d["amount"] for d in deductions) + late_penalty_amount
        total_tax_amt = sum(t["amount"] for t in taxes)

        # Overtime pay
        overtime_hours = Decimal(str(attendance["total_overtime_hours"]))
        hourly_rate = base_salary / Decimal("176")  # ~22 days * 8 hours
        overtime_pay = overtime_hours * hourly_rate * Decimal("1.5")
        gross_salary += overtime_pay

        net_salary = gross_salary - total_deductions_amt - total_tax_amt

        # Create payslip
        payslip = Payslip.objects.create(
            payroll_run=payroll_run, employee=employee,
            salary_structure=structure, base_salary=effective_base,
            gross_salary=gross_salary, total_deductions=total_deductions_amt,
            total_tax=total_tax_amt, net_salary=net_salary,
            working_days=working_days, present_days=present_days,
            absent_days=absent_days, overtime_hours=overtime_hours,
            overtime_pay=overtime_pay,
        )

        # Create line items
        all_items = (
            [{"name": "Base Salary", "type": "EARNING", "amount": effective_base, "component": None}]
            + earnings + deductions + taxes
        )
        if overtime_pay > 0:
            all_items.append({"name": "Overtime Pay", "type": "EARNING", "amount": overtime_pay, "component": None})
        if late_penalty_amount > 0:
            all_items.append({"name": "Late Attendance Penalty", "type": "DEDUCTION", "amount": late_penalty_amount, "component": None})

        PayslipLineItem.objects.bulk_create([
            PayslipLineItem(
                payslip=payslip,
                component=item.get("component"),
                component_name=item["name"],
                component_type=item["type"],
                amount=item["amount"],
            )
            for item in all_items
        ])

        return payslip

    def _calculate_components(self, structure, base_salary):
        """Calculate all component amounts from a salary structure."""
        earnings, deductions, taxes = [], [], []
        structure_components = StructureComponent.objects.filter(
            structure=structure
        ).select_related("component").filter(component__is_active=True)

        for sc in structure_components:
            comp = sc.component
            # Determine amount
            if sc.override_amount is not None:
                amount = sc.override_amount
            elif comp.calculation_method == SalaryComponent.CalculationMethod.PERCENTAGE:
                pct = sc.override_percentage or comp.percentage_of_base
                amount = base_salary * pct / Decimal("100")
            else:
                amount = comp.default_amount

            item = {"name": comp.name, "type": comp.component_type, "amount": amount, "component": comp}

            if comp.component_type == SalaryComponent.ComponentType.EARNING:
                earnings.append(item)
            elif comp.component_type == SalaryComponent.ComponentType.DEDUCTION:
                deductions.append(item)
            elif comp.component_type == SalaryComponent.ComponentType.TAX:
                taxes.append(item)

        return earnings, deductions, taxes
