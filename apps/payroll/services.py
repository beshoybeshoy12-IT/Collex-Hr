"""
Payroll Calculation Engine — Service Layer.

Per employee and month:

    gross        = contract base + earning components + overtime pay
    deductions   = absence + lateness + deduction components + loan installments
                   + employee social insurance
    tax          = TAX components + (optional) Egyptian salary tax
    net          = gross − deductions − tax

Attendance comes from AttendanceService.get_employee_monthly_summary().
Company rules come from the employee's PayrollPolicy (day/hour value, overtime
rates, absence and lateness penalties); statutory figures (insurance rates and
limits, tax brackets) come from PayrollSettings.

Run lifecycle: PROCESSING → COMPLETED → APPROVED → PAID (or CANCELLED).
Employees only see payslips of APPROVED / PAID runs.
"""

import logging
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.attendance.services import AttendanceService
from apps.core.exceptions import PayrollCalculationError, WorkflowError
from apps.core.utils import month_bounds
from apps.employees.models import Employee

from .models import (
    EmployeeSalary,
    Loan,
    LoanInstallment,
    PayrollPolicy,
    PayrollRun,
    PayrollSettings,
    Payslip,
    PayslipLineItem,
    SalaryComponent,
    StructureComponent,
)

logger = logging.getLogger(__name__)

ZERO = Decimal("0")
CENT = Decimal("0.01")


def q(value) -> Decimal:
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def annual_tax(taxable_annual: Decimal, brackets) -> Decimal:
    """Progressive tax on an annual taxable amount."""
    tax = ZERO
    lower = ZERO
    for bracket in brackets or PayrollSettings.DEFAULT_BRACKETS:
        upper = bracket.get("up_to")
        rate = Decimal(str(bracket.get("rate", 0))) / 100
        if upper is None:
            tax += max(taxable_annual - lower, ZERO) * rate
            break
        upper = Decimal(str(upper))
        if taxable_annual > lower:
            tax += (min(taxable_annual, upper) - lower) * rate
        lower = upper
    return tax


class PayrollService:
    """Encapsulates all payroll calculation and generation logic."""

    def __init__(self):
        self.attendance_service = AttendanceService()
        self.settings = PayrollSettings.load()  # statutory
        self.default_policy = PayrollPolicy.default()

    # ─── Run lifecycle ────────────────────────────────────────────────────

    @transaction.atomic
    def generate_monthly_payroll(self, year: int, month: int, processed_by=None, regenerate=False) -> PayrollRun:
        """Generate payroll for all active employees for a given month."""
        existing = PayrollRun.objects.select_for_update().filter(year=year, month=month).first()
        if existing is not None:
            if existing.status == PayrollRun.Status.CANCELLED or (
                regenerate and existing.status in (PayrollRun.Status.COMPLETED, PayrollRun.Status.DRAFT)
            ):
                self._discard_payslips(existing)
                payroll_run = existing
                payroll_run.status = PayrollRun.Status.PROCESSING
                payroll_run.processed_by = processed_by
                payroll_run.approved_by = None
                payroll_run.approved_at = None
            else:
                raise PayrollCalculationError(
                    f"Payroll for {year}-{month:02d} already exists ({existing.status})."
                )
        else:
            payroll_run = PayrollRun.objects.create(
                title=f"Payroll - {year}-{month:02d}",
                year=year, month=month,
                status=PayrollRun.Status.PROCESSING,
                processed_by=processed_by,
            )

        first, last = month_bounds(year, month)
        employees = (
            Employee.objects.filter(is_active=True, date_of_joining__lte=last)
            .filter(Q(date_of_leaving__isnull=True) | Q(date_of_leaving__gte=first))
            .exclude(employment_status__in=["TERMINATED", "RESIGNED"], date_of_leaving__isnull=True)
            .select_related("user", "shift", "department", "designation", "payroll_policy")
        )

        totals = {"gross": ZERO, "deductions": ZERO, "net": ZERO, "employer": ZERO}
        count = 0
        errors = []
        for employee in employees:
            try:
                with transaction.atomic():
                    payslip = self._generate_employee_payslip(payroll_run, employee, year, month)
            except Exception as e:
                logger.error("Payroll error for %s: %s", employee.employee_id, str(e), exc_info=True)
                errors.append({"employee": employee.employee_id, "error": str(getattr(e, "detail", e))})
                continue
            totals["gross"] += payslip.gross_salary
            totals["deductions"] += payslip.total_deductions + payslip.total_tax
            totals["net"] += payslip.net_salary
            totals["employer"] += payslip.gross_salary + payslip.insurance_employer
            count += 1

        payroll_run.total_gross = totals["gross"]
        payroll_run.total_deductions = totals["deductions"]
        payroll_run.total_net = totals["net"]
        payroll_run.total_employer_cost = totals["employer"]
        payroll_run.employee_count = count
        payroll_run.errors = errors
        payroll_run.status = PayrollRun.Status.COMPLETED
        payroll_run.save()

        logger.info("Payroll %s-%02d complete: %d employees, net=%.2f, %d errors",
                    year, month, count, totals["net"], len(errors))
        return payroll_run

    def _discard_payslips(self, run):
        LoanInstallment.objects.filter(payslip__payroll_run=run, is_paid=False).update(payslip=None)
        run.payslips.all().delete()

    @transaction.atomic
    def approve(self, run, user):
        run = PayrollRun.objects.select_for_update().get(pk=run.pk)
        if run.status != PayrollRun.Status.COMPLETED:
            raise WorkflowError("Only completed payrolls can be approved.")
        run.status = PayrollRun.Status.APPROVED
        run.approved_by = user
        run.approved_at = timezone.now()
        run.save()
        self._notify_employees(run, "Your payslip is ready",
                               f"Your payslip for {run.year}-{run.month:02d} is now available.")
        return run

    @transaction.atomic
    def mark_paid(self, run):
        run = PayrollRun.objects.select_for_update().get(pk=run.pk)
        if run.status != PayrollRun.Status.APPROVED:
            raise WorkflowError("Only approved payrolls can be marked as paid.")
        run.status = PayrollRun.Status.PAID
        run.paid_at = timezone.now()
        run.save()
        installments = LoanInstallment.objects.filter(payslip__payroll_run=run, is_paid=False)
        loan_ids = set(installments.values_list("loan_id", flat=True))
        installments.update(is_paid=True)
        for loan in Loan.objects.filter(id__in=loan_ids):
            if not loan.installment_set.filter(is_paid=False).exists():
                loan.status = Loan.Status.PAID
                loan.save(update_fields=["status", "updated_at"])
        self._notify_employees(run, "Salary paid 💰", f"Your salary for {run.year}-{run.month:02d} has been paid.")
        return run

    @transaction.atomic
    def cancel(self, run):
        run = PayrollRun.objects.select_for_update().get(pk=run.pk)
        if run.status == PayrollRun.Status.PAID:
            raise WorkflowError("A paid payroll cannot be cancelled.")
        self._discard_payslips(run)
        run.status = PayrollRun.Status.CANCELLED
        run.total_gross = run.total_net = run.total_deductions = run.total_employer_cost = ZERO
        run.employee_count = 0
        run.save()
        return run

    def _notify_employees(self, run, title, message):
        from apps.notifications.services import Category, notify

        for slip in run.payslips.select_related("employee__user"):
            notify(
                slip.employee.user, title, message,
                category=Category.PAYROLL,
                link="/dashboard/payroll",
                data={"type": "payslip", "id": slip.id},
            )

    # ─── Per-employee calculation ─────────────────────────────────────────

    def _generate_employee_payslip(self, payroll_run, employee, year, month):
        """Calculate and create a payslip for a single employee."""
        statutory = self.settings
        policy = PayrollPolicy.for_employee(employee, self.default_policy)
        # the assignment in force for this month (a raise may start later),
        # else the current one
        salaries = EmployeeSalary.objects.filter(employee=employee).select_related("salary_structure")
        salary_assignment = (
            salaries.filter(effective_from__lte=month_bounds(year, month)[1]).order_by("-effective_from", "-created_at").first()
            or salaries.filter(is_current=True).first()
        )
        structure = salary_assignment.salary_structure if salary_assignment else None
        base = Decimal(salary_assignment.base_salary if salary_assignment else employee.base_salary or 0)
        if base <= 0:
            raise PayrollCalculationError(f"No salary defined for {employee.employee_id}")

        first, last = month_bounds(year, month)
        att = self.attendance_service.get_employee_monthly_summary(employee, year, month)

        # Components (percentages apply to the contract base)
        earnings, deductions, taxes = self._calculate_components(structure, base) if structure else ([], [], [])

        # Value of a day / hour: basic salary, or basic + fixed allowances (total wage)
        rate_wage = base
        if policy.rate_base == PayrollPolicy.RateBase.TOTAL:
            rate_wage += sum((e["amount"] for e in earnings), ZERO)
        daily_rate = rate_wage / policy.daily_rate_divisor
        hourly_rate = rate_wage / policy.hourly_rate_divisor

        # Not employed for part of the month (joined / left mid-month) → calendar days unpaid
        not_employed_days = 0
        if employee.date_of_joining and employee.date_of_joining > first:
            not_employed_days += (employee.date_of_joining - first).days
        if employee.date_of_leaving and employee.date_of_leaving < last:
            not_employed_days += (last - employee.date_of_leaving).days

        unpaid_days = Decimal(not_employed_days)
        if not employee.attendance_exempt:
            if policy.deduct_absences:
                unpaid_days += Decimal(att["absent_days"]) * policy.absence_penalty_days
            unpaid_days += Decimal(att["unpaid_leave_days"]) + Decimal(att["half_days"]) * Decimal("0.5")
        absence_deduction = q(min(daily_rate * unpaid_days, rate_wage))

        # Administrative actions: suspension without (full) pay, deduction penalties, rewards
        from apps.employees.actions import payroll_actions

        suspension_days = Decimal(att.get("suspension_unpaid_days") or 0)
        suspension_deduction = q(daily_rate * suspension_days)
        charged = payroll_actions(employee, year, month)
        penalties = [a for a in charged if a.action_type == "DEDUCTION"]
        rewards = [a for a in charged if a.action_type == "REWARD"]
        penalty_deduction = q(sum((daily_rate * a.days for a in penalties), ZERO))
        reward_total = q(sum((a.amount for a in rewards), ZERO))

        # Lateness
        late_minutes = att["total_late_minutes"] + att["total_early_exit_minutes"]
        late_deduction = ZERO
        late_penalty_days = ZERO
        if not employee.attendance_exempt:
            mode = policy.late_penalty_mode
            if mode == PayrollPolicy.LatePenaltyMode.TIERED:
                late_penalty_days = self._tiered_late_days(employee, first, last, policy)
                late_deduction = q(daily_rate * late_penalty_days)
            elif late_minutes > policy.late_allowance_minutes:
                if mode == PayrollPolicy.LatePenaltyMode.HALF_DAY_OVER_LIMIT:
                    late_penalty_days = policy.late_penalty_days
                    late_deduction = q(daily_rate * late_penalty_days)
                elif mode == PayrollPolicy.LatePenaltyMode.PER_MINUTE:
                    late_deduction = q(hourly_rate / 60 * (late_minutes - policy.late_allowance_minutes))

        # Overtime: normal days vs weekly rest days / holidays
        overtime_hours = Decimal(str(att["total_overtime_hours"]))
        rest_hours = self._rest_day_overtime(employee, first, last)
        normal_hours = max(overtime_hours - rest_hours, ZERO)
        normal_ot_pay = q(normal_hours * hourly_rate * policy.overtime_multiplier)
        rest_ot_pay = q(rest_hours * hourly_rate * policy.rest_day_multiplier)
        overtime_pay = q(normal_ot_pay + rest_ot_pay)

        gross = q(base + sum((e["amount"] for e in earnings), ZERO) + overtime_pay + reward_total)

        # Social insurance
        ins_emp = ins_er = ZERO
        if policy.apply_social_insurance and employee.is_insured:
            wage = Decimal(employee.insurable_wage or base)
            wage = min(max(wage, statutory.insurance_min_wage), statutory.insurance_max_wage)
            ins_emp = q(wage * statutory.insurance_employee_rate / 100)
            ins_er = q(wage * statutory.insurance_employer_rate / 100)

        # Loan installments due this month
        installments = list(
            LoanInstallment.objects.filter(
                loan__employee=employee, loan__status=Loan.Status.ACTIVE,
                year=year, month=month, is_paid=False,
            ).select_related("loan")
        )
        loan_deduction = q(sum((i.amount for i in installments), ZERO))

        component_deductions = q(sum((d["amount"] for d in deductions), ZERO))
        action_deductions = q(suspension_deduction + penalty_deduction)
        total_deductions = q(absence_deduction + late_deduction + component_deductions + loan_deduction + ins_emp
                             + action_deductions)

        # Income tax
        component_tax = q(sum((t["amount"] for t in taxes), ZERO))
        salary_tax = ZERO
        if policy.apply_income_tax and not employee.is_tax_exempt:
            non_taxable = sum((e["amount"] for e in earnings if e["component"] and not e["component"].is_taxable), ZERO)
            taxable_monthly = gross - non_taxable - absence_deduction - late_deduction - action_deductions - ins_emp
            taxable_annual = max(taxable_monthly * 12 - statutory.personal_exemption_annual, ZERO)
            salary_tax = q(annual_tax(taxable_annual, statutory.tax_brackets) / 12)
        total_tax = q(component_tax + salary_tax)

        net_salary = q(gross - total_deductions - total_tax)

        payslip = Payslip.objects.create(
            payroll_run=payroll_run, employee=employee,
            salary_structure=structure,
            base_salary=q(base), contract_salary=q(base),
            gross_salary=gross, total_deductions=total_deductions,
            total_tax=total_tax, net_salary=net_salary,
            working_days=att["working_days"], present_days=att["present_days"] + att["half_days"],
            absent_days=att["absent_days"], unpaid_days=unpaid_days,
            paid_leave_days=att["paid_leave_days"], unpaid_leave_days=att["unpaid_leave_days"],
            overtime_hours=overtime_hours, overtime_pay=overtime_pay,
            absence_deduction=absence_deduction, late_deduction=late_deduction,
            loan_deduction=loan_deduction, insurance_employee=ins_emp, insurance_employer=ins_er,
            late_minutes=late_minutes,
            policy=policy, policy_name=policy.name, rest_day_overtime_hours=rest_hours,
        )
        for inst in installments:
            inst.payslip = payslip
            inst.save(update_fields=["payslip", "updated_at"])

        E, D, T = (SalaryComponent.ComponentType.EARNING, SalaryComponent.ComponentType.DEDUCTION,
                   SalaryComponent.ComponentType.TAX)
        items = [{"name": "Basic Salary", "type": E, "amount": q(base), "component": None}]
        items += [{**e, "amount": q(e["amount"])} for e in earnings]
        if normal_ot_pay > 0:
            items.append({"name": f"Overtime ({normal_hours} h × {policy.overtime_multiplier})", "type": E,
                          "amount": normal_ot_pay, "component": None})
        if rest_ot_pay > 0:
            items.append({"name": f"Rest-day / holiday work ({rest_hours} h × {policy.rest_day_multiplier})",
                          "type": E, "amount": rest_ot_pay, "component": None})
        if absence_deduction > 0:
            items.append({"name": f"Unpaid days ({unpaid_days})", "type": D, "amount": absence_deduction, "component": None})
        for a in rewards:
            items.append({"name": f"Reward {a.reference}: {a.subject}"[:100], "type": E, "amount": q(a.amount),
                          "component": None})
        if suspension_deduction > 0:
            items.append({"name": f"Suspension from work ({suspension_days:g} unpaid days)", "type": D,
                          "amount": suspension_deduction, "component": None})
        for a in penalties:
            items.append({"name": f"Penalty {a.reference}: {a.days:g} day(s)", "type": D,
                          "amount": q(daily_rate * a.days), "component": None})
        if late_deduction > 0:
            label = f"{late_penalty_days} days" if late_penalty_days else f"{late_minutes} min"
            items.append({"name": f"Late / early exit penalty ({label})", "type": D, "amount": late_deduction,
                          "component": None})
        items += [{**d, "amount": q(d["amount"])} for d in deductions]
        if ins_emp > 0:
            items.append({"name": "Social insurance (employee share)", "type": D, "amount": ins_emp, "component": None})
        if loan_deduction > 0:
            items.append({"name": "Loan / advance installment", "type": D, "amount": loan_deduction, "component": None})
        items += [{**t, "amount": q(t["amount"])} for t in taxes]
        if salary_tax > 0:
            items.append({"name": "Salary income tax", "type": T, "amount": salary_tax, "component": None})

        PayslipLineItem.objects.bulk_create([
            PayslipLineItem(
                payslip=payslip,
                component=item.get("component"),
                component_name=item["name"],
                component_type=item["type"],
                amount=item["amount"],
            )
            for item in items
        ])
        return payslip

    def _tiered_late_days(self, employee, first, last, policy):
        """
        Penalty schedule: each late day is penalised by the highest tier its
        late + early-exit minutes reach; the first N such days are forgiven.
        """
        from apps.attendance.models import AttendanceRecord

        tiers = sorted(policy.late_tiers or PayrollPolicy.DEFAULT_LATE_TIERS, key=lambda t: t["from_minutes"])
        forgiven = policy.late_forgiven_times
        days = ZERO
        records = AttendanceRecord.objects.filter(
            employee=employee, date__range=(first, last)
        ).filter(Q(late_entry_minutes__gt=0) | Q(early_exit_minutes__gt=0)).order_by("date")
        for record in records:
            minutes = record.late_entry_minutes + record.early_exit_minutes
            tier = next((t for t in reversed(tiers) if minutes >= t["from_minutes"]), None)
            if tier is None:
                continue
            if forgiven > 0:
                forgiven -= 1
                continue
            days += Decimal(str(tier["days"]))
        return days

    def _rest_day_overtime(self, employee, first, last):
        """Hours worked on weekly rest days / holidays (paid at the rest-day rate)."""
        from apps.attendance.calendar import WorkCalendar
        from apps.attendance.models import AttendanceRecord

        cal = WorkCalendar(first, last)
        hours = ZERO
        for record in AttendanceRecord.objects.filter(
            employee=employee, date__range=(first, last), overtime_hours__gt=0
        ).only("date", "overtime_hours"):
            if not cal.is_working_day(employee, record.date):
                hours += Decimal(record.overtime_hours)
        return hours

    def _calculate_components(self, structure, base_salary):
        """Calculate all component amounts from a salary structure."""
        earnings, deductions, taxes = [], [], []
        structure_components = StructureComponent.objects.filter(
            structure=structure
        ).select_related("component").filter(component__is_active=True)

        for sc in structure_components:
            comp = sc.component
            if sc.override_amount is not None:
                amount = sc.override_amount
            elif comp.calculation_method == SalaryComponent.CalculationMethod.PERCENTAGE:
                pct = sc.override_percentage if sc.override_percentage is not None else comp.percentage_of_base
                amount = base_salary * pct / Decimal("100")
            else:
                amount = comp.default_amount

            item = {"name": comp.name, "type": comp.component_type, "amount": Decimal(amount), "component": comp}
            if comp.component_type == SalaryComponent.ComponentType.EARNING:
                earnings.append(item)
            elif comp.component_type == SalaryComponent.ComponentType.DEDUCTION:
                deductions.append(item)
            elif comp.component_type == SalaryComponent.ComponentType.TAX:
                taxes.append(item)

        return earnings, deductions, taxes


# ─── Loans ────────────────────────────────────────────────────────────────────


def next_month(year, month):
    return (year + 1, 1) if month == 12 else (year, month + 1)


@transaction.atomic
def create_loan(employee, amount, installments, *, request=None, start=None, notes=""):
    """Create a loan and its installment schedule (starting next month by default)."""
    amount = q(amount)
    installments = max(int(installments or 1), 1)
    if start is None:
        today = timezone.localdate()
        start = next_month(today.year, today.month)
    loan = Loan.objects.create(
        employee=employee, request=request, amount=amount, installments_count=installments,
        start_year=start[0], start_month=start[1], notes=notes,
    )
    each = q(amount / installments)
    year, month = start
    for i in range(installments):
        value = each if i < installments - 1 else amount - each * (installments - 1)
        LoanInstallment.objects.create(loan=loan, year=year, month=month, amount=value)
        year, month = next_month(year, month)
    return loan


def payslip_visible_to_employee_q():
    return Q(payroll_run__status__in=[PayrollRun.Status.APPROVED, PayrollRun.Status.PAID])
