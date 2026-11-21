"""Shared fixtures: a small company with one of each role."""

from datetime import date, time

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import MobileDevice, User
from apps.attendance.models import Shift, WorkLocation
from apps.employees.models import Department, Designation, Employee
from apps.leaves.models import LeaveType

PASSWORD = "Str0ng-Test-Pass!"

# Company HQ (Cairo) — geofence centre for mobile punch tests
HQ = (30.044420, 31.235712)


@pytest.fixture(autouse=True)
def _media(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.CELERY_BROKER_URL = "memory://"


@pytest.fixture
def shift(db):
    return Shift.objects.create(name="Day", start_time=time(9), end_time=time(17), grace_period_minutes=15)


@pytest.fixture
def hq(db):
    return WorkLocation.objects.create(name="HQ", latitude=HQ[0], longitude=HQ[1], radius_meters=150)


@pytest.fixture
def dept(db):
    return Department.objects.create(name="Engineering", code="ENG")


@pytest.fixture
def other_dept(db):
    return Department.objects.create(name="Sales", code="SAL")


@pytest.fixture
def designation(db):
    return Designation.objects.create(title="Engineer")


def make_employee(email, role, department, designation, shift=None, code=None, reports_to=None, **extra):
    user = User.objects.create_user(email, PASSWORD, first_name=email.split("@")[0].title(), last_name="Test", role=role)
    return Employee.objects.create(
        user=user,
        department=department,
        designation=designation,
        shift=shift,
        employee_id=code or email.split("@")[0].upper(),
        date_of_joining=date(2025, 1, 1),
        reports_to=reports_to,
        base_salary=extra.pop("base_salary", 9000),
        **extra,
    )


@pytest.fixture
def admin(db, dept, designation, shift):
    return make_employee("admin@x.com", "SUPER_ADMIN", dept, designation, shift, code="ADM")


@pytest.fixture
def hr(db, dept, designation, shift):
    return make_employee("hr@x.com", "HR_MANAGER", dept, designation, shift, code="HR1")


@pytest.fixture
def manager(db, dept, designation, shift):
    emp = make_employee("mgr@x.com", "DEPT_MANAGER", dept, designation, shift, code="MGR")
    dept.head = emp.user
    dept.save()
    return emp


@pytest.fixture
def employee(db, dept, designation, shift, manager, hq):
    return make_employee("emp@x.com", "EMPLOYEE", dept, designation, shift, code="EMP", reports_to=manager,
                         biometric_id="B100")


@pytest.fixture
def outsider(db, other_dept, designation, shift):
    """Employee in another department (not managed by `manager`)."""
    return make_employee("out@x.com", "EMPLOYEE", other_dept, designation, shift, code="OUT")


@pytest.fixture
def annual(db):
    return LeaveType.objects.create(name="Annual", code="AN", max_days_per_year=21, is_paid=True)


def client_for(employee_or_user):
    user = getattr(employee_or_user, "user", employee_or_user)
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def approved_device(employee):
    return MobileDevice.objects.create(
        user=employee.user, device_id="phone-1", platform="ANDROID", status=MobileDevice.Status.APPROVED
    )
