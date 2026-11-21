"""
Load (or remove) demo data so the web dashboard and the mobile app can be tried end-to-end.

    python manage.py seed_demo            # create demo company, users, attendance, requests
    python manage.py seed_demo --remove   # delete everything created by this command

All demo logins end with @demo.collex.local and share the password in the DEMO_PASSWORD environment variable.
Reference data (shifts, holidays, leave types, salary components) is safe to keep.
"""

import os
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

DEMO_DOMAIN = "demo.collex.local"
DEMO_PASSWORD = os.environ.get("DEMO_PASSWORD", "")

# Fixed-date Egyptian public holidays (Islamic holidays move every year — add them from the HR screen)
FIXED_HOLIDAYS = [
    (1, 7, "Coptic Christmas"),
    (1, 25, "January 25 Revolution / Police Day"),
    (4, 25, "Sinai Liberation Day"),
    (5, 1, "Labour Day"),
    (6, 30, "June 30 Revolution"),
    (7, 23, "July 23 Revolution"),
    (10, 6, "Armed Forces Day"),
]

LEAVE_TYPES = [
    # name, code, days/year, paid, carry, max carry, attachment, notice
    ("Annual Leave", "ANNUAL", 21, True, True, 7, False, 3),
    ("Casual Leave", "CASUAL", 6, True, False, 0, False, 0),
    ("Sick Leave", "SICK", 30, True, False, 0, True, 0),
    ("Unpaid Leave", "UNPAID", 30, False, False, 0, False, 7),
    ("Maternity Leave", "MATERN", 90, True, False, 0, True, 30),
    ("Bereavement Leave", "BEREAV", 3, True, False, 0, False, 0),
]

PEOPLE = [
    # email prefix, first, last, role, department code, designation, base salary
    ("hr", "Mona", "Adel", "HR_MANAGER", "HR", "HR Manager", 22000),
    ("eng.manager", "Karim", "Fathy", "DEPT_MANAGER", "ENG", "Engineering Manager", 35000),
    ("sales.manager", "Nour", "Samir", "DEPT_MANAGER", "SAL", "Sales Manager", 30000),
    ("ahmed", "Ahmed", "Hassan", "EMPLOYEE", "ENG", "Software Engineer", 18000),
    ("sara", "Sara", "Mahmoud", "EMPLOYEE", "ENG", "Software Engineer", 17000),
    ("omar", "Omar", "Khaled", "EMPLOYEE", "SAL", "Sales Executive", 12000),
    ("yasmin", "Yasmin", "Ali", "EMPLOYEE", "SAL", "Sales Executive", 12500),
]


class Command(BaseCommand):
    help = "Create (or --remove) demo data for trying the system."

    def add_arguments(self, parser):
        parser.add_argument("--remove", action="store_true", help="Delete demo users and their data")

    def handle(self, *args, **opts):
        if opts["remove"]:
            self.remove()
        else:
            if len(DEMO_PASSWORD) < 10:
                raise CommandError("Set the DEMO_PASSWORD environment variable (10+ characters) first.")
            self.create()

    # ─── remove ───────────────────────────────────────────────────────────
    @transaction.atomic
    def remove(self):
        from apps.accounts.models import User
        from apps.employees.models import Department, Employee

        employees = Employee.objects.filter(user__email__endswith=f"@{DEMO_DOMAIN}")
        count = employees.count()
        from apps.attendance.models import AttendanceRecord, MobilePunch
        from apps.hr_requests.models import EmployeeRequest
        from apps.leaves.models import LeaveBalance, LeaveRequest
        from apps.payroll.models import EmployeeSalary, Loan, Payslip

        for model in (MobilePunch, AttendanceRecord, LeaveRequest, LeaveBalance, EmployeeRequest, Payslip,
                      Loan, EmployeeSalary):
            model.objects.filter(employee__in=employees).delete()
        Department.objects.filter(head__email__endswith=f"@{DEMO_DOMAIN}").update(head=None)
        Employee.objects.filter(reports_to__in=employees).update(reports_to=None)
        employees.delete()
        User.objects.filter(email__endswith=f"@{DEMO_DOMAIN}").delete()
        self.stdout.write(self.style.SUCCESS(f"Removed {count} demo employees and their data."))

    # ─── create ───────────────────────────────────────────────────────────
    @transaction.atomic
    def create(self):
        from apps.accounts.models import MobileDevice, User
        from apps.attendance.models import Holiday, Shift, ShiftAssignment, WorkLocation
        from apps.attendance.services import AttendanceService
        from apps.employees.models import Company, Department, Designation, Employee
        from apps.leaves.models import LeaveType
        from apps.leaves.services import allocate_year
        from apps.payroll.models import (
            EmployeeSalary,
            PayrollPolicy,
            SalaryComponent,
            SalaryStructure,
            StructureComponent,
        )

        today = timezone.localdate()

        company, _ = Company.objects.get_or_create(
            registration_number="DEMO-001", defaults={"name": "Collex Demo Co.", "address": "Cairo, Egypt"}
        )
        depts = {}
        for code, name in (("HR", "Human Resources"), ("ENG", "Engineering"), ("SAL", "Sales")):
            depts[code], _ = Department.objects.get_or_create(code=code, defaults={"name": name, "company": company, "is_hr": code == "HR"})

        shift, _ = Shift.objects.get_or_create(
            name="Day shift", defaults={"start_time": time(9), "end_time": time(17), "grace_period_minutes": 15}
        )
        Shift.objects.get_or_create(
            name="Night shift", defaults={"start_time": time(22), "end_time": time(6), "grace_period_minutes": 15}
        )
        evening, _ = Shift.objects.get_or_create(
            name="Evening shift", defaults={"start_time": time(14), "end_time": time(22), "grace_period_minutes": 15}
        )
        hq, _ = WorkLocation.objects.get_or_create(
            name="Head office (demo — set real coordinates)",
            defaults={"latitude": Decimal("30.044420"), "longitude": Decimal("31.235712"), "radius_meters": 200,
                      "address": "Tahrir Square, Cairo"},
        )

        for year in (today.year, today.year + 1):
            for month, day, name in FIXED_HOLIDAYS:
                Holiday.objects.get_or_create(date=date(year, month, day), defaults={"name": name})

        for name, code, days, paid, carry, max_carry, attach, notice in LEAVE_TYPES:
            lt, _ = LeaveType.objects.get_or_create(code=code, defaults={
                "name": name, "max_days_per_year": days, "is_paid": paid, "is_carry_forward": carry,
                "max_carry_forward_days": max_carry, "requires_attachment": attach, "min_notice_days": notice,
            })
            if code == "MATERN" and lt.applicable_gender != "FEMALE":
                lt.applicable_gender = "FEMALE"
                lt.save(update_fields=["applicable_gender"])

        transport, _ = SalaryComponent.objects.get_or_create(code="TRANS", defaults={
            "name": "Transport allowance", "component_type": "EARNING", "calculation_method": "FIXED",
            "default_amount": 600})
        housing, _ = SalaryComponent.objects.get_or_create(code="HOUSE", defaults={
            "name": "Housing allowance", "component_type": "EARNING", "calculation_method": "PERCENTAGE",
            "percentage_of_base": 10})
        structure, created = SalaryStructure.objects.get_or_create(name="Standard", defaults={"base_salary": 10000})
        if created:
            StructureComponent.objects.create(structure=structure, component=transport)
            StructureComponent.objects.create(structure=structure, component=housing)

        made = {}
        for prefix, first, last, role, dept_code, title, salary in PEOPLE:
            email = f"{prefix}@{DEMO_DOMAIN}"
            user = User.objects.filter(email=email).first()
            if user is None:
                user = User.objects.create_user(email, DEMO_PASSWORD, first_name=first, last_name=last, role=role)
            designation, _ = Designation.objects.get_or_create(title=title)
            emp, _ = Employee.objects.get_or_create(user=user, defaults={
                "department": depts[dept_code], "designation": designation, "shift": shift,
                "employee_id": f"DEMO-{len(made) + 1:03d}", "date_of_joining": date(today.year - 2, 3, 1),
                "date_of_birth": date(1994, today.month, min(today.day + len(made), 28)),
                "phone_number": f"0100000000{len(made)}", "base_salary": salary, "is_insured": True,
                "gender": "FEMALE" if first in ("Mona", "Nour", "Sara", "Yasmin") else "MALE",
                "biometric_id": f"{900 + len(made)}",
            })
            emp.work_locations.add(hq)
            EmployeeSalary.objects.get_or_create(employee=emp, is_current=True, defaults={
                "salary_structure": structure, "base_salary": salary, "effective_from": emp.date_of_joining})
            MobileDevice.objects.get_or_create(user=user, device_id=f"demo-phone-{prefix}", defaults={
                "platform": "ANDROID", "device_model": "Demo phone", "status": "APPROVED"})
            made[prefix] = emp

        depts["HR"].head = made["hr"].user
        depts["ENG"].head = made["eng.manager"].user
        depts["SAL"].head = made["sales.manager"].user
        for d in depts.values():
            d.save()
        for p in ("ahmed", "sara"):
            made[p].reports_to = made["eng.manager"]
            made[p].save()
        for p in ("omar", "yasmin"):
            made[p].reports_to = made["sales.manager"]
            made[p].save()

        allocate_year(today.year, employees=list(made.values()))

        # A second payroll policy for the sales team (field work: total-wage day value, lenient lateness)
        sales_policy, _ = PayrollPolicy.objects.get_or_create(name="لائحة المبيعات (تجريبي)", defaults={
            "description": "مندوبين المبيعات: قيمة اليوم من الأجر الشامل، وأول 3 مرات تأخير في الشهر سماح.",
            "rate_base": PayrollPolicy.RateBase.TOTAL, "late_penalty_mode": PayrollPolicy.LatePenaltyMode.TIERED,
            "late_tiers": PayrollPolicy.DEFAULT_LATE_TIERS, "late_forgiven_times": 3,
        })
        for emp in made.values():
            if emp.department_id == depts["SAL"].id and emp.payroll_policy_id is None:
                emp.payroll_policy = sales_policy
                emp.save(update_fields=["payroll_policy", "updated_at"])

        # Shift schedule: Sales moves to the evening shift for two weeks starting in a few days
        for emp in made.values():
            if emp.department_id == depts["SAL"].id:
                ShiftAssignment.objects.get_or_create(
                    employee=emp, shift=evening, start_date=today + timedelta(days=3),
                    defaults={"end_date": today + timedelta(days=16), "note": "Exhibition season (demo)"},
                )

        # Two weeks of realistic attendance
        service = AttendanceService()
        tz = timezone.get_current_timezone()
        from apps.attendance.calendar import WorkCalendar

        start = today - timedelta(days=14)
        cal = WorkCalendar(start, today)
        for i, emp in enumerate(made.values()):
            for n in range(14):
                d = start + timedelta(days=n)
                if not cal.is_working_day(emp, d) or (i + n) % 11 == 0:
                    continue  # occasional absence
                late = 25 if (i + n) % 5 == 0 else 0
                cin = datetime.combine(d, time(8, 50)).replace(tzinfo=tz) + timedelta(minutes=late + i)
                service.check_in(emp, cin)
                if d < today:
                    service.check_out(emp, datetime.combine(d, time(17, 5)).replace(tzinfo=tz) + timedelta(minutes=i * 7))
        for n in range(1, 15):
            service.mark_absent_employees(today - timedelta(days=n))

        # A custom permission role: an external accountant with no employee profile
        from apps.accounts.models import AccessRole

        accountant_role, _ = AccessRole.objects.get_or_create(name="محاسب (تجريبي)", defaults={
            "description": "الرواتب والتقارير بس، من غير بيانات الموظفين الحساسة.",
            "base_role": "HR_MANAGER", "permissions": ["payroll.runs.view", "payroll.runs.prepare", "payroll.payslips.view", "payroll.elements.manage",
                            "payroll.loans.manage", "reports.analytics.view"],
        })
        if not User.objects.filter(email=f"accountant@{DEMO_DOMAIN}").exists():
            User.objects.create_user(f"accountant@{DEMO_DOMAIN}", DEMO_PASSWORD, first_name="Karim", last_name="Fawzy",
                                     access_role=accountant_role)

        self.stdout.write(self.style.SUCCESS(
            f"Demo data ready: {len(made)} employees. Log in with any *@{DEMO_DOMAIN} account "
            "(password from the DEMO_PASSWORD environment variable)."
        ))
