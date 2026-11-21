from datetime import time, timedelta
from decimal import Decimal

from django.conf import settings
from rest_framework import serializers

from apps.core.permissions import can, get_employee
from apps.core.utils import aware, local_today

from . import services
from .models import EmployeeRequest

RT = EmployeeRequest.RequestType


class EmployeeRequestSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.user.get_full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.code", read_only=True)
    request_type_display = serializers.CharField(source="get_request_type_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    reviewed_by_name = serializers.CharField(source="reviewed_by.get_full_name", read_only=True, default=None)
    manager_approved_by_name = serializers.CharField(
        source="manager_approved_by.get_full_name", read_only=True, default=None
    )
    can_cancel = serializers.SerializerMethodField()
    can_edit = serializers.SerializerMethodField()
    created_by_name = serializers.CharField(source="created_by.get_full_name", read_only=True, default=None)
    entered_by_hr = serializers.SerializerMethodField()
    current_salary = serializers.SerializerMethodField()
    approve_now = serializers.BooleanField(
        write_only=True, required=False, default=False,
        help_text="HR filing for an employee: approve in the same step (needs requests.approve).",
    )

    class Meta:
        model = EmployeeRequest
        fields = [
            "id", "employee", "employee_name", "employee_code",
            "request_type", "request_type_display", "status", "status_display",
            "start_date", "end_date", "from_time", "to_time", "permission_kind", "duration_minutes",
            "corrected_check_in", "corrected_check_out", "destination",
            "amount", "installments", "addressed_to", "reason", "attachment", "result_file",
            "manager_approved_by", "manager_approved_by_name", "manager_approved_at",
            "reviewed_by", "reviewed_by_name", "review_date", "review_remarks",
            "can_cancel", "can_edit", "cancelled_at", "created_at",
            "created_by_name", "entered_by_hr", "current_salary", "approve_now",
        ]
        read_only_fields = [
            "id", "status", "duration_minutes", "result_file",
            "manager_approved_by", "manager_approved_at", "reviewed_by", "review_date",
            "review_remarks", "cancelled_at", "created_at",
        ]
        extra_kwargs = {"employee": {"required": False}}

    def _sees_salary(self, obj) -> bool:
        request = self.context.get("request")
        return bool(request) and services.sees_salary(request.user, obj)

    def get_current_salary(self, obj) -> str | None:
        # only while undecided; once approved the remarks record old → new
        if obj.request_type != RT.SALARY_INCREASE or obj.status not in services.EDITABLE or not self._sees_salary(obj):
            return None
        return f"{services.current_base_salary(obj.employee):.2f}"

    def to_representation(self, obj):
        data = super().to_representation(obj)
        if obj.request_type == RT.SALARY_INCREASE and not self._sees_salary(obj):
            data["amount"] = None
        return data

    def get_entered_by_hr(self, obj) -> bool:
        return obj.created_by_id is not None and obj.created_by_id != obj.employee.user_id

    def get_can_edit(self, obj) -> bool:
        request = self.context.get("request")
        return bool(request and can(request.user, "requests.all.approve") and obj.status in services.EDITABLE)

    def get_can_cancel(self, obj) -> bool:
        request = self.context.get("request")
        return bool(
            request
            and obj.employee.user_id == request.user.id
            and obj.status in (EmployeeRequest.Status.PENDING, EmployeeRequest.Status.MANAGER_APPROVED)
        )

    # ─── Validation ───────────────────────────────────────────────────────

    EDIT_FIELDS = (
        "start_date", "end_date", "from_time", "to_time", "permission_kind", "corrected_check_in",
        "corrected_check_out", "destination", "amount", "installments", "addressed_to", "reason", "attachment",
    )

    def validate(self, attrs):
        user = self.context["request"].user
        inst = self.instance
        if inst is not None:
            # editing: employee and type stay; missing fields keep their value
            attrs.pop("employee", None)
            attrs.pop("approve_now", None)
            attrs["request_type"] = inst.request_type
            employee = inst.employee
            for field in self.EDIT_FIELDS:
                attrs.setdefault(field, getattr(inst, field))
        else:
            employee = attrs.get("employee")
            if employee is None or not can(user, "requests.all.approve"):
                employee = get_employee(user)
                if employee is None:
                    raise serializers.ValidationError("Your account is not linked to an employee profile.")
            attrs["employee"] = employee
            if attrs.get("approve_now"):
                if not can(user, "requests.all.approve"):
                    raise serializers.ValidationError({"approve_now": "You can't approve requests."})
                if employee.user_id == user.id and user.role != "SUPER_ADMIN":
                    raise serializers.ValidationError({"approve_now": "You cannot approve your own request."})

        rtype = attrs["request_type"]
        validator = getattr(self, f"_validate_{rtype.lower()}", None)
        if validator is not None:
            validator(attrs, employee, user)
        if rtype == RT.OTHER and not attrs.get("reason"):
            raise serializers.ValidationError({"reason": "Describe your request."})
        return attrs

    def _require(self, attrs, *fields):
        missing = {f: "This field is required for this request type." for f in fields if attrs.get(f) in (None, "")}
        if missing:
            raise serializers.ValidationError(missing)

    def _validate_permission(self, attrs, employee, user):
        policy = settings.REQUEST_POLICIES
        self._require(attrs, "start_date", "from_time", "to_time", "permission_kind")
        if attrs["to_time"] <= attrs["from_time"]:
            raise serializers.ValidationError({"to_time": "Must be after from_time."})
        minutes = services.minutes_between(attrs["from_time"], attrs["to_time"])
        if minutes > policy["PERMISSION_MAX_MINUTES_EACH"]:
            raise serializers.ValidationError(
                {"to_time": f"A permission cannot exceed {policy['PERMISSION_MAX_MINUTES_EACH']} minutes."}
            )
        day = attrs["start_date"]
        clash = EmployeeRequest.objects.filter(
            employee=employee,
            request_type=RT.PERMISSION,
            start_date=day,
            status__in=[EmployeeRequest.Status.PENDING, EmployeeRequest.Status.MANAGER_APPROVED, EmployeeRequest.Status.APPROVED],
            from_time__lt=attrs["to_time"],
            to_time__gt=attrs["from_time"],
        )
        if self.instance is not None:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise serializers.ValidationError("You already have a permission overlapping this time.")
        used_minutes, used_count = services.permission_minutes_used(employee, day.year, day.month, exclude=self.instance)
        if not can(user, "requests.all.approve"):
            if used_count + 1 > policy["PERMISSION_MAX_PER_MONTH"]:
                raise serializers.ValidationError(
                    f"Monthly limit reached: {policy['PERMISSION_MAX_PER_MONTH']} permissions per month."
                )
            if used_minutes + minutes > policy["PERMISSION_MAX_MINUTES_PER_MONTH"]:
                left = max(policy["PERMISSION_MAX_MINUTES_PER_MONTH"] - used_minutes, 0)
                raise serializers.ValidationError(f"Only {left} permission minute(s) left this month.")
            if day < local_today() - timedelta(days=settings.REQUEST_POLICIES["CORRECTION_MAX_DAYS_BACK"]):
                raise serializers.ValidationError({"start_date": "Too far in the past."})
        attrs["end_date"] = day
        attrs["duration_minutes"] = minutes

    def _validate_mission(self, attrs, employee, user):
        self._require(attrs, "start_date", "destination")
        attrs["end_date"] = attrs.get("end_date") or attrs["start_date"]
        if attrs["end_date"] < attrs["start_date"]:
            raise serializers.ValidationError({"end_date": "Must be on/after start_date."})
        if services.overlapping_dates(employee, attrs["start_date"], attrs["end_date"], [RT.MISSION, RT.WORK_FROM_HOME],
                                      exclude=self.instance):
            raise serializers.ValidationError("There is already a mission / WFH request for these dates.")

    def _validate_work_from_home(self, attrs, employee, user):
        self._require(attrs, "start_date")
        attrs["end_date"] = attrs.get("end_date") or attrs["start_date"]
        if attrs["end_date"] < attrs["start_date"]:
            raise serializers.ValidationError({"end_date": "Must be on/after start_date."})
        if services.overlapping_dates(employee, attrs["start_date"], attrs["end_date"], [RT.MISSION, RT.WORK_FROM_HOME],
                                      exclude=self.instance):
            raise serializers.ValidationError("There is already a mission / WFH request for these dates.")

    def _validate_attendance_correction(self, attrs, employee, user):
        self._require(attrs, "start_date", "reason")
        day = attrs["start_date"]
        attrs["end_date"] = day
        if day > local_today():
            raise serializers.ValidationError({"start_date": "Cannot correct a future day."})
        if not can(user, "requests.all.approve") and day < local_today() - timedelta(days=settings.REQUEST_POLICIES["CORRECTION_MAX_DAYS_BACK"]):
            raise serializers.ValidationError(
                {"start_date": f"Corrections are allowed up to {settings.REQUEST_POLICIES['CORRECTION_MAX_DAYS_BACK']} days back."}
            )
        ci, co = attrs.get("corrected_check_in"), attrs.get("corrected_check_out")
        if not ci and not co:
            raise serializers.ValidationError("Provide the corrected check-in and/or check-out time.")
        if ci and co and co <= ci:
            raise serializers.ValidationError({"corrected_check_out": "Must be after the check-in."})
        window_start = aware(day, time(0, 0))
        window_end = window_start + timedelta(hours=36)  # allow night-shift check-outs next morning
        for field, value in (("corrected_check_in", ci), ("corrected_check_out", co)):
            if value and not window_start <= value <= window_end:
                raise serializers.ValidationError({field: "Time must be on the corrected day."})

    def _validate_salary_advance(self, attrs, employee, user):
        policy = settings.REQUEST_POLICIES
        self._require(attrs, "amount", "reason")
        amount = attrs["amount"]
        if amount <= 0:
            raise serializers.ValidationError({"amount": "Must be positive."})
        installments = attrs.get("installments") or 1
        if not 1 <= installments <= policy["ADVANCE_MAX_INSTALLMENTS"]:
            raise serializers.ValidationError(
                {"installments": f"Between 1 and {policy['ADVANCE_MAX_INSTALLMENTS']} installments."}
            )
        from apps.payroll.models import EmployeeSalary, Loan

        current = EmployeeSalary.objects.filter(employee=employee, is_current=True).first()
        base = Decimal(current.base_salary if current else employee.base_salary or 0)
        limit = base * Decimal(str(policy["ADVANCE_MAX_SALARY_MULTIPLE"]))
        if base > 0 and amount > limit:
            raise serializers.ValidationError({"amount": f"Maximum advance is {limit:.2f}."})
        if Loan.objects.filter(employee=employee, status=Loan.Status.ACTIVE).exists() and not can(user, "requests.all.approve"):
            raise serializers.ValidationError("You already have an active advance being repaid.")
        if self._pending_of(employee, RT.SALARY_ADVANCE).exists():
            raise serializers.ValidationError("There is already a pending advance request.")
        attrs["installments"] = installments

    def _pending_of(self, employee, rtype):
        qs = EmployeeRequest.objects.filter(
            employee=employee, request_type=rtype,
            status__in=[EmployeeRequest.Status.PENDING, EmployeeRequest.Status.MANAGER_APPROVED],
        )
        return qs.exclude(pk=self.instance.pk) if self.instance is not None else qs

    def _validate_salary_increase(self, attrs, employee, user):
        self._require(attrs, "amount", "start_date", "reason")
        if attrs["amount"] <= 0:
            raise serializers.ValidationError({"amount": "Must be positive."})
        if attrs["start_date"] < local_today() - timedelta(days=90):
            raise serializers.ValidationError({"start_date": "The effective date can be at most 90 days back."})
        if self._pending_of(employee, RT.SALARY_INCREASE).exists():
            raise serializers.ValidationError("There is already a pending salary increase request.")
        attrs["end_date"] = None
        attrs["installments"] = 1


class RequestActionSerializer(serializers.Serializer):
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=1000)
