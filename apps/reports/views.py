"""Dashboards and reports (HR sees the company, managers see their team)."""

import csv
import io
from apps.core.language import localized
from datetime import timedelta

from django.db.models import Count, Q
from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.attendance.models import AttendanceRecord
from apps.attendance.services import AttendanceService
from apps.core.permissions import can, can_any, managed_employees_q, require
from django.utils.dateparse import parse_date

from apps.attendance.documents import attendance_stem
from apps.core.utils import local_today, month_bounds
from apps.employees.models import Employee, EmployeeDocument
from apps.employees.views import upcoming_celebrations
from apps.hr_requests.models import EmployeeRequest
from apps.leaves.models import LeaveRequest
from apps.payroll.models import PayrollRun


def scoped_employees(user, *perms):
    """Every active employee with any of `perms` (default reports.view), else the caller's team."""
    qs = Employee.objects.filter(is_active=True)
    if not can_any(user, *(perms or ("reports.analytics.view",))):
        qs = qs.filter(managed_employees_q(user)).distinct()
    return qs


@extend_schema(tags=["Reports"], responses=OpenApiTypes.OBJECT)
class DashboardView(APIView):
    """All numbers for the web dashboard in one call (company-wide with reports.view, else the team)."""

    permission_classes = [require("reports.analytics.view", "team.members.view")]

    def get(self, request):
        user = request.user
        today = local_today()
        employees = scoped_employees(user)
        emp_ids = list(employees.values_list("id", flat=True))
        first, _ = month_bounds(today.year, today.month)

        # Headcount
        by_department = list(
            employees.values("department__name", "department__name_en").annotate(count=Count("id")).order_by("-count")
        )
        by_status = list(employees.values("employment_status").annotate(count=Count("id")))
        by_type = list(employees.values("employment_type").annotate(count=Count("id")))

        # Today
        today_records = AttendanceRecord.objects.filter(date=today, employee_id__in=emp_ids)
        checked_in = today_records.filter(first_check_in__isnull=False)
        on_leave_today = LeaveRequest.objects.filter(
            employee_id__in=emp_ids, status=LeaveRequest.Status.APPROVED,
            start_date__lte=today, end_date__gte=today,
        ).values("employee").distinct().count()
        on_mission_today = EmployeeRequest.objects.filter(
            employee_id__in=emp_ids, request_type=EmployeeRequest.RequestType.MISSION,
            status=EmployeeRequest.Status.APPROVED, start_date__lte=today, end_date__gte=today,
        ).values("employee").distinct().count()
        from apps.attendance.calendar import WorkCalendar

        cal = WorkCalendar(today, today)
        expected = sum(
            1 for e in employees.filter(attendance_exempt=False).select_related("shift")
            if cal.is_working_day(e, today)
        )
        today_block = {
            "date": today,
            "expected": expected,
            "checked_in": checked_in.count(),
            "late": checked_in.filter(is_late_entry=True).count(),
            "checked_out": checked_in.filter(last_check_out__isnull=False).count(),
            "on_leave": on_leave_today,
            "on_mission": on_mission_today,
            "is_working_day": expected > 0,
            "not_checked_in": max(expected - checked_in.count() - on_leave_today - on_mission_today, 0),
        }

        # Trend (last 14 days)
        start = today - timedelta(days=13)
        trend_rows = (
            AttendanceRecord.objects.filter(employee_id__in=emp_ids, date__range=(start, today))
            .values("date")
            .annotate(
                present=Count("id", filter=Q(status__in=["PRESENT", "LATE", "HALF_DAY"])),
                late=Count("id", filter=Q(is_late_entry=True)),
                absent=Count("id", filter=Q(status="ABSENT")),
                on_leave=Count("id", filter=Q(status="ON_LEAVE")),
            )
            .order_by("date")
        )
        trend = {r["date"]: r for r in trend_rows}
        trend_list = [
            trend.get(start + timedelta(days=i), {"date": start + timedelta(days=i), "present": 0, "late": 0,
                                                   "absent": 0, "on_leave": 0})
            for i in range(14)
        ]

        # Month-to-date status distribution
        month_dist = list(
            AttendanceRecord.objects.filter(employee_id__in=emp_ids, date__range=(first, today))
            .values("status").annotate(count=Count("id"))
        )

        # Pending approvals for the caller
        leave_q = LeaveRequest.objects.filter(employee_id__in=emp_ids).exclude(employee__user=user)
        req_q = EmployeeRequest.objects.filter(employee_id__in=emp_ids).exclude(employee__user=user)
        if can(user, "leaves.requests.approve"):
            pending_leaves = leave_q.filter(status__in=["PENDING", "MANAGER_APPROVED"]).count()
        else:
            pending_leaves = leave_q.filter(status="PENDING").count() if can(user, "team.members.approve") else 0
        if can(user, "requests.all.approve"):
            pending_requests = req_q.filter(status__in=["PENDING", "MANAGER_APPROVED"]).count()
        elif can(user, "team.members.approve"):
            pending_requests = req_q.filter(status="PENDING").exclude(request_type__in=EmployeeRequest.HR_ONLY).count()
        else:
            pending_requests = 0

        data = {
            "headcount": {
                "total": len(emp_ids),
                "new_this_month": employees.filter(date_of_joining__gte=first).count(),
                "by_department": [{"department": localized(r["department__name"], r["department__name_en"]), "count": r["count"]} for r in by_department],
                "by_status": by_status,
                "by_type": by_type,
            },
            "today": today_block,
            "attendance_trend": trend_list,
            "month_status_distribution": month_dist,
            "pending_approvals": {"leaves": pending_leaves, "requests": pending_requests},
            "celebrations": upcoming_celebrations(employees, days=14)[:10],
        }

        if can_any(user, "payroll.runs.view", "payroll.payslips.view"):
            last_run = PayrollRun.objects.exclude(status="CANCELLED").order_by("-year", "-month").first()
            data["payroll"] = (
                {
                    "id": last_run.id, "year": last_run.year, "month": last_run.month, "status": last_run.status,
                    "total_gross": last_run.total_gross, "total_net": last_run.total_net,
                    "employee_count": last_run.employee_count,
                }
                if last_run else None
            )
        if can(user, "employees.files.edit"):
            data["expiring_documents"] = EmployeeDocument.objects.filter(
                employee__is_active=True, expiry_date__isnull=False,
                expiry_date__lte=today + timedelta(days=30),
            ).count()
        if can(user, "users.devices.manage"):
            from apps.accounts.models import MobileDevice

            data["devices_pending_approval"] = MobileDevice.objects.filter(status="PENDING").count()

        return Response({"success": True, "data": data})


@extend_schema(
    tags=["Reports"],
    parameters=[
        OpenApiParameter("year", int, description="with month: one calendar month"),
        OpenApiParameter("month", int),
        OpenApiParameter("from_date", OpenApiTypes.DATE, description="or any period: from_date + to_date"),
        OpenApiParameter("to_date", OpenApiTypes.DATE),
        OpenApiParameter("export", str, description="csv | xlsx | pdf to download a file"),
        OpenApiParameter("lang", str, description="ar | en (Excel / PDF)"),
        OpenApiParameter("department", str),
    ],
    responses=OpenApiTypes.OBJECT,
)
class MonthlyAttendanceReportView(APIView):
    """
    Per-employee attendance summary for the caller's scope (JSON, CSV, Excel or
    PDF): one month (year + month) or any period (from_date + to_date, max 1 year).
    """

    permission_classes = [require("reports.analytics.view", "attendance.records.view", "team.members.view")]

    def _period(self, params):
        if params.get("from_date") or params.get("to_date"):
            first, last = parse_date(params.get("from_date") or ""), parse_date(params.get("to_date") or "")
            if not first or not last or last < first:
                raise ValueError("from_date and to_date (YYYY-MM-DD, to ≥ from) are required.")
            if (last - first).days > 366:
                raise ValueError("The period can be at most one year.")
            return first, last
        year, month = int(params["year"]), int(params["month"])
        if not 1 <= month <= 12:
            raise ValueError("month must be 1-12.")
        return month_bounds(year, month)

    def get(self, request):
        try:
            first, last = self._period(request.query_params)
        except KeyError:
            return Response({"success": False, "detail": "year + month, or from_date + to_date, are required."}, status=400)
        except ValueError as e:
            return Response({"success": False, "detail": str(e)}, status=400)

        employees = scoped_employees(request.user, "reports.analytics.view", "attendance.records.view").select_related(
            "user", "department", "shift"
        )
        if request.query_params.get("department"):
            employees = employees.filter(department_id=request.query_params["department"])
        service = AttendanceService()
        rows = []
        for emp in employees.order_by("employee_id"):
            s = service.get_employee_period_summary(emp, first, last)
            s["employee_name"] = emp.full_name
            s["department_name"] = emp.department_name
            rows.append(s)

        export = request.query_params.get("export")
        if export in ("xlsx", "pdf"):
            from apps.attendance.documents import attendance_report
            from apps.core.documents import file_response, lang_of

            content, stem = attendance_report(rows, first, last, lang_of(request), export)
            return file_response(content, stem, export)
        if export == "csv":
            columns = [
                "employee_code", "employee_name", "department_name", "working_days", "present_days",
                "late_days", "half_days", "absent_days", "paid_leave_days", "unpaid_leave_days",
                "mission_days", "total_late_minutes", "total_early_exit_minutes",
                "total_work_hours", "total_overtime_hours",
            ]
            out = io.StringIO()
            out.write("﻿")
            writer = csv.DictWriter(out, fieldnames=columns, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
            response = HttpResponse(out.getvalue(), content_type="text/csv; charset=utf-8")
            response["Content-Disposition"] = f'attachment; filename="{attendance_stem(first, last)}.csv"'
            return response
        return Response({"success": True, "data": rows})


@extend_schema(
    tags=["Reports"],
    parameters=[
        OpenApiParameter("from_month", str, required=True, description="YYYY-MM"),
        OpenApiParameter("to_month", str, required=True, description="YYYY-MM"),
        OpenApiParameter("output", str, description="xlsx | pdf"),
        OpenApiParameter("lang", str),
        OpenApiParameter("department", str),
    ],
    responses={(200, "application/octet-stream"): bytes},
)
class PayrollPeriodReportView(APIView):
    """Payroll totals over a range of months (cancelled and draft runs excluded)."""

    permission_classes = [require("payroll.runs.view", "payroll.payslips.view")]

    @staticmethod
    def _month(value):
        year, month = (int(x) for x in value.split("-"))
        if not 1 <= month <= 12:
            raise ValueError
        return year, month

    def get(self, request):
        from apps.core.documents import export_kind, file_response, lang_of
        from apps.payroll.documents import payroll_period_report
        from apps.payroll.models import Payslip

        try:
            start = self._month(request.query_params["from_month"])
            end = self._month(request.query_params["to_month"])
            assert start <= end
        except (KeyError, ValueError, AssertionError):
            return Response({"success": False, "detail": "from_month and to_month (YYYY-MM, to ≥ from) are required."},
                            status=400)
        kind = export_kind(request)
        months = Q()
        y, m = start
        while (y, m) <= end:
            months |= Q(payroll_run__year=y, payroll_run__month=m)
            y, m = (y + 1, 1) if m == 12 else (y, m + 1)
        slips = (
            Payslip.objects.filter(months)
            .filter(payroll_run__status__in=[PayrollRun.Status.COMPLETED, PayrollRun.Status.APPROVED, PayrollRun.Status.PAID])
            .select_related("employee__user", "employee__department", "payroll_run")
        )
        if request.query_params.get("department"):
            slips = slips.filter(employee__department_id=request.query_params["department"])
        content, stem = payroll_period_report(slips, start, end, lang_of(request), kind)
        return file_response(content, stem, kind)
