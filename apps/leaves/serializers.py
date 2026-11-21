"""Serializers for the Leaves app."""
from datetime import timedelta

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.core.permissions import can, get_employee
from apps.core.utils import local_today

from . import services
from .models import LeaveBalance, LeaveRequest, LeaveType


class LeaveTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = LeaveType
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at", "created_by", "updated_by"]


class LeaveBalanceSerializer(serializers.ModelSerializer):
    leave_type_name = serializers.CharField(source="leave_type.name", read_only=True)
    leave_type_code = serializers.CharField(source="leave_type.code", read_only=True)
    is_paid = serializers.BooleanField(source="leave_type.is_paid", read_only=True)
    employee_name = serializers.CharField(source="employee.user.get_full_name", read_only=True)
    pending_days = serializers.SerializerMethodField()

    class Meta:
        model = LeaveBalance
        fields = ["id", "employee", "employee_name", "leave_type", "leave_type_name", "leave_type_code",
                  "is_paid", "year", "total_allocated", "carried_forward", "total_used",
                  "total_remaining", "pending_days"]
        read_only_fields = ["id", "total_used", "total_remaining"]

    @extend_schema_field(serializers.DecimalField(max_digits=5, decimal_places=1))
    def get_pending_days(self, obj):
        return services.pending_days(obj.employee, obj.leave_type, obj.year)

    def validate(self, attrs):
        allocated = attrs.get("total_allocated", getattr(self.instance, "total_allocated", 0))
        carried = attrs.get("carried_forward", getattr(self.instance, "carried_forward", 0))
        used = getattr(self.instance, "total_used", 0)
        attrs["total_remaining"] = allocated + carried - used
        return attrs


class LeaveRequestSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.user.get_full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.code", read_only=True)
    leave_type_name = serializers.CharField(source="leave_type.name", read_only=True)
    reviewed_by_name = serializers.CharField(source="reviewed_by.get_full_name", read_only=True, default=None)
    manager_approved_by_name = serializers.CharField(
        source="manager_approved_by.get_full_name", read_only=True, default=None
    )
    can_cancel = serializers.SerializerMethodField()
    can_edit = serializers.SerializerMethodField()
    created_by_name = serializers.CharField(source="created_by.get_full_name", read_only=True, default=None)
    entered_by_hr = serializers.SerializerMethodField()
    approve_now = serializers.BooleanField(
        write_only=True, required=False, default=False,
        help_text="HR filing for an employee: approve in the same step (needs leaves.approve).",
    )
    # the acting employee (القائم بالعمل)
    substitute_name = serializers.CharField(source="substitute.full_name", read_only=True, default=None)
    substitute_code = serializers.CharField(source="substitute.code", read_only=True, default=None)
    can_respond = serializers.SerializerMethodField()
    can_change_substitute = serializers.SerializerMethodField()
    requires_substitute = serializers.BooleanField(source="leave_type.requires_substitute", read_only=True)

    class Meta:
        model = LeaveRequest
        fields = [
            "id", "employee", "employee_name", "employee_code", "leave_type", "leave_type_name",
            "start_date", "end_date", "is_half_day", "total_days", "reason",
            "status", "manager_approved_by", "manager_approved_by_name", "manager_approved_at",
            "reviewed_by", "reviewed_by_name", "review_date", "review_remarks",
            "attachment", "can_cancel", "can_edit", "cancelled_at", "created_at",
            "created_by_name", "entered_by_hr", "approve_now",
            "substitute", "substitute_name", "substitute_code", "substitute_status", "substitute_responded_at",
            "substitute_note", "can_respond", "can_change_substitute", "requires_substitute",
        ]
        read_only_fields = [
            "id", "total_days", "status", "manager_approved_by", "manager_approved_at",
            "substitute_status", "substitute_responded_at", "substitute_note",
            "reviewed_by", "review_date", "review_remarks", "cancelled_at", "created_at",
        ]
        extra_kwargs = {"employee": {"required": False}}

    def get_can_respond(self, obj) -> bool:
        request = self.context.get("request")
        return bool(request and obj.substitute_id and obj.substitute.user_id == request.user.id
                    and obj.substitute_status == LeaveRequest.SubstituteStatus.PENDING
                    and obj.status in (LeaveRequest.Status.PENDING, LeaveRequest.Status.MANAGER_APPROVED))

    def get_can_change_substitute(self, obj) -> bool:
        request = self.context.get("request")
        if not request:
            return False
        if can(request.user, "leaves.requests.create"):
            return obj.status in services.ACTIVE
        return obj.employee.user_id == request.user.id and obj.status in (
            LeaveRequest.Status.PENDING, LeaveRequest.Status.MANAGER_APPROVED)

    def get_entered_by_hr(self, obj) -> bool:
        return obj.created_by_id is not None and obj.created_by_id != obj.employee.user_id

    def get_can_edit(self, obj) -> bool:
        request = self.context.get("request")
        if not request or not can(request.user, "leaves.requests.create"):
            return False
        if obj.status == LeaveRequest.Status.APPROVED:
            return can(request.user, "leaves.requests.approve")
        return obj.status in (LeaveRequest.Status.PENDING, LeaveRequest.Status.MANAGER_APPROVED)

    def get_can_cancel(self, obj) -> bool:
        request = self.context.get("request")
        if not request or obj.employee.user_id != request.user.id:
            return False
        if obj.status in (LeaveRequest.Status.PENDING, LeaveRequest.Status.MANAGER_APPROVED):
            return True
        return obj.status == LeaveRequest.Status.APPROVED and obj.start_date > local_today()

    def validate(self, attrs):
        request = self.context["request"]
        user = request.user
        inst = self.instance
        if inst is not None:
            # editing: the employee never changes; missing fields keep their value
            attrs.pop("employee", None)
            attrs.pop("approve_now", None)
            employee = inst.employee
            for field in ("leave_type", "start_date", "end_date", "is_half_day", "attachment", "substitute"):
                attrs.setdefault(field, getattr(inst, field))
        else:
            employee = attrs.get("employee")
            if employee is None or not can(user, "leaves.requests.create"):
                # Only leave administrators may file on someone else's behalf
                employee = get_employee(user)
                if employee is None:
                    raise serializers.ValidationError("Your account is not linked to an employee profile.")
            attrs["employee"] = employee
            if attrs.get("approve_now"):
                if not can(user, "leaves.requests.approve"):
                    raise serializers.ValidationError({"approve_now": "You can't approve leave requests."})
                if employee.user_id == user.id and user.role != "SUPER_ADMIN":
                    raise serializers.ValidationError({"approve_now": "You cannot approve your own request."})

        start, end = attrs["start_date"], attrs["end_date"]
        leave_type = attrs["leave_type"]
        if end < start:
            raise serializers.ValidationError({"end_date": "End date must be on or after the start date."})
        if attrs.get("is_half_day") and start != end:
            raise serializers.ValidationError({"is_half_day": "A half-day leave must start and end on the same day."})
        if not leave_type.is_active or not leave_type.applies_to(employee):
            raise serializers.ValidationError({"leave_type": "This leave type is not available."})
        if not can(user, "leaves.requests.create"):
            if start < local_today() - timedelta(days=30):
                raise serializers.ValidationError({"start_date": "Cannot request leave more than 30 days in the past."})
            if leave_type.min_notice_days and start < local_today() + timedelta(days=leave_type.min_notice_days):
                raise serializers.ValidationError(
                    {"start_date": f"{leave_type.name} must be requested {leave_type.min_notice_days} day(s) in advance."}
                )
        if leave_type.requires_attachment and not attrs.get("attachment"):
            raise serializers.ValidationError({"attachment": f"{leave_type.name} requires a supporting document."})

        days = services.requested_days(employee, start, end, attrs.get("is_half_day", False))
        if days <= 0:
            raise serializers.ValidationError("The selected period contains no working days.")
        if services.overlapping(employee, start, end, exclude=inst):
            raise serializers.ValidationError("There is already a leave request overlapping these dates.")
        if start.year != end.year:
            raise serializers.ValidationError("A leave request cannot span two calendar years; split it in two.")
        credit = 0
        if (inst is not None and inst.status == LeaveRequest.Status.APPROVED
                and inst.leave_type_id == leave_type.id and inst.start_date.year == start.year):
            credit = inst.total_days
        services.check_balance(employee, leave_type, start.year, days, exclude=inst, credit=credit)
        attrs["total_days"] = days

        # the acting employee
        admin = can(user, "leaves.requests.create")
        substitute = attrs.get("substitute")
        if leave_type.requires_substitute and substitute is None:
            raise serializers.ValidationError({"substitute": "Choose who acts for you during the leave."})
        if substitute is not None:
            error = services.substitute_error(employee, substitute, start, end, exclude=inst, admin=admin)
            if error:
                raise serializers.ValidationError({"substitute": error})
        covering = services.covering_for(employee, start, end, exclude=inst).first()
        if covering is not None:
            raise serializers.ValidationError(f"You are acting for {covering.employee.full_name} during these dates.")
        if inst is None or substitute != inst.substitute:
            if substitute is None:
                attrs["substitute_status"] = LeaveRequest.SubstituteStatus.NONE
            elif admin and employee.user_id != user.id:
                attrs["substitute_status"] = LeaveRequest.SubstituteStatus.ACCEPTED  # HR records it
            else:
                attrs["substitute_status"] = LeaveRequest.SubstituteStatus.PENDING
        return attrs


class SubstituteSerializer(serializers.Serializer):
    substitute = serializers.UUIDField(allow_null=True)


class SubstituteAnswerSerializer(serializers.Serializer):
    accept = serializers.BooleanField()
    note = serializers.CharField(required=False, allow_blank=True, max_length=500)


class LeaveActionSerializer(serializers.Serializer):
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=1000)
