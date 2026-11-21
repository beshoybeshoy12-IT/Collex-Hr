"""
Work calendar: which days an employee is expected to work.

Combines shift / company weekends, public holidays, approved leaves and
approved missions. Used by attendance (auto-absence), leave day counting and payroll.

The shift of a day is the employee's ShiftAssignment covering it (latest start
wins), falling back to `Employee.shift`, then to the company default hours.
"""

from datetime import date

from django.conf import settings
from django.db.models import Q

from apps.core.utils import daterange

from .models import Holiday, ShiftAssignment


def _pick(assignments, employee, d):
    for a in assignments:  # ordered by -start_date
        if a.covers(d):
            return a.shift
    return getattr(employee, "shift", None)


def shift_for(employee, d):
    """The Shift the employee works on day `d` (None = company default hours)."""
    if employee is None:
        return None
    if getattr(employee, "pk", None) is None:
        return getattr(employee, "shift", None)
    assignments = (
        ShiftAssignment.objects.filter(employee=employee, start_date__lte=d)
        .filter(Q(end_date__isnull=True) | Q(end_date__gte=d))
        .select_related("shift")
        .order_by("-start_date", "-created_at")[:1]
    )
    return _pick(assignments, employee, d)


def _weekend_of(shift):
    if shift is not None and shift.weekend_days:
        return {int(x) for x in shift.weekend_days}
    return set(settings.DEFAULT_WEEKEND_DAYS)


def weekend_days_for(employee, d=None):
    if employee is None:
        return set(settings.DEFAULT_WEEKEND_DAYS)
    return _weekend_of(shift_for(employee, d) if d is not None else getattr(employee, "shift", None))


class WorkCalendar:
    """
    Pre-loads holidays for a date range so day-by-day checks don't hit the DB.

        cal = WorkCalendar(start, end)
        cal.is_working_day(employee, some_date)
    """

    def __init__(self, start: date, end: date):
        self.start = start
        self.end = end
        self._holidays = {}
        for h in Holiday.objects.filter(date__lte=end).filter(
            Q(end_date__gte=start) | Q(end_date__isnull=True, date__gte=start)
        ):
            for d in daterange(max(h.date, start), min(h.last_day, end)):
                self._holidays[d] = h
        self._assignments = {}  # employee_id → [ShiftAssignment], loaded on first use

    def _assignments_for(self, employee):
        key = employee.pk
        if key not in self._assignments:
            self._assignments[key] = list(
                ShiftAssignment.objects.filter(employee_id=key, start_date__lte=self.end)
                .filter(Q(end_date__isnull=True) | Q(end_date__gte=self.start))
                .select_related("shift")
                .order_by("-start_date", "-created_at")
            )
        return self._assignments[key]

    def preload_assignments(self, employees):
        """Fetch assignments for many employees in one query (payroll, daily close)."""
        ids = [e.pk for e in employees if e.pk not in self._assignments]
        for i in ids:
            self._assignments[i] = []
        for a in (
            ShiftAssignment.objects.filter(employee_id__in=ids, start_date__lte=self.end)
            .filter(Q(end_date__isnull=True) | Q(end_date__gte=self.start))
            .select_related("shift")
            .order_by("-start_date", "-created_at")
        ):
            self._assignments[a.employee_id].append(a)

    def shift_for(self, employee, d):
        if employee is None:
            return None
        if getattr(employee, "pk", None) is None or not self.start <= d <= self.end:
            return shift_for(employee, d)
        return _pick(self._assignments_for(employee), employee, d)

    def holiday_on(self, d):
        return self._holidays.get(d)

    def is_weekend(self, employee, d):
        if employee is None:
            return d.weekday() in set(settings.DEFAULT_WEEKEND_DAYS)
        return d.weekday() in _weekend_of(self.shift_for(employee, d))

    def is_working_day(self, employee, d):
        if self.holiday_on(d) is not None or self.is_weekend(employee, d):
            return False
        if employee is not None:
            if employee.date_of_joining and d < employee.date_of_joining:
                return False
            if employee.date_of_leaving and d > employee.date_of_leaving:
                return False
        return True

    def working_days(self, employee, start=None, end=None):
        start = max(start or self.start, self.start)
        end = min(end or self.end, self.end)
        return [d for d in daterange(start, end) if self.is_working_day(employee, d)]


def count_working_days(employee, start, end):
    """Number of working days in [start, end] for the employee (used for leave requests)."""
    if end < start:
        return 0
    return len(WorkCalendar(start, end).working_days(employee))


def approved_leave_on(employee, d):
    from apps.leaves.models import LeaveRequest

    return (
        LeaveRequest.objects.filter(
            employee=employee,
            status=LeaveRequest.Status.APPROVED,
            start_date__lte=d,
            end_date__gte=d,
        )
        .select_related("leave_type")
        .first()
    )


def approved_mission_on(employee, d):
    from apps.hr_requests.models import EmployeeRequest

    return EmployeeRequest.objects.filter(
        employee=employee,
        request_type=EmployeeRequest.RequestType.MISSION,
        status=EmployeeRequest.Status.APPROVED,
        start_date__lte=d,
        end_date__gte=d,
    ).first()
