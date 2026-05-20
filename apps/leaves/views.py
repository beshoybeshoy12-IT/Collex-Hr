"""Views for Leave Management."""
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.exceptions import InsufficientLeaveBalance
from apps.core.permissions import IsDepartmentManager, IsHRManager, IsOwnerOrHR

from .models import LeaveBalance, LeaveRequest, LeaveType
from .serializers import LeaveBalanceSerializer, LeaveRequestSerializer, LeaveTypeSerializer


@extend_schema(tags=["Leaves"])
class LeaveTypeViewSet(viewsets.ModelViewSet):
    serializer_class = LeaveTypeSerializer
    permission_classes = [IsHRManager]
    queryset = LeaveType.objects.all()


@extend_schema(tags=["Leaves"])
class LeaveBalanceViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = LeaveBalanceSerializer
    permission_classes = [IsOwnerOrHR]
    filterset_fields = ["employee", "leave_type", "year"]

    def get_queryset(self):
        qs = LeaveBalance.objects.select_related("employee__user", "leave_type")
        if self.request.user.role == "EMPLOYEE":
            qs = qs.filter(employee__user=self.request.user)
        return qs


@extend_schema(tags=["Leaves"])
class LeaveRequestViewSet(viewsets.ModelViewSet):
    serializer_class = LeaveRequestSerializer
    filterset_fields = ["employee", "status", "leave_type"]
    ordering_fields = ["start_date", "created_at"]

    def get_queryset(self):
        qs = LeaveRequest.objects.select_related("employee__user", "leave_type", "reviewed_by")
        user = self.request.user
        if user.role == "EMPLOYEE":
            qs = qs.filter(employee__user=user)
        elif user.role == "DEPT_MANAGER":
            profile = getattr(user, "employee_profile", None)
            if profile:
                qs = qs.filter(employee__department=profile.department)
        return qs

    def get_permissions(self):
        if self.action in ("approve", "reject"):
            return [IsDepartmentManager()]
        return [IsOwnerOrHR()]

    def perform_create(self, serializer):
        """Validate leave balance before creating request."""
        employee = serializer.validated_data["employee"]
        leave_type = serializer.validated_data["leave_type"]
        total_days = serializer.validated_data["total_days"]
        year = serializer.validated_data["start_date"].year

        balance = LeaveBalance.objects.filter(
            employee=employee, leave_type=leave_type, year=year
        ).first()

        if balance and balance.total_remaining < total_days:
            raise InsufficientLeaveBalance(
                f"Only {balance.total_remaining} days remaining for {leave_type.name}."
            )

        serializer.save()

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        """Handle multi-level approval: Pending -> Manager Approved -> Approved."""
        leave_request = self.get_object()
        user = request.user

        if leave_request.status == LeaveRequest.Status.PENDING:
            # Manager Approval
            if user.role not in ("DEPT_MANAGER", "HR_MANAGER", "SUPER_ADMIN"):
                return Response({"error": "Only Managers can approve pending requests."}, status=403)
            
            leave_request.status = LeaveRequest.Status.MANAGER_APPROVED
            leave_request.reviewed_by = user
            leave_request.review_date = timezone.now()
            leave_request.review_remarks = request.data.get("remarks", "Manager Approved")
            leave_request.save()
            return Response({"success": True, "message": "Request approved by manager.", "data": LeaveRequestSerializer(leave_request).data})

        elif leave_request.status == LeaveRequest.Status.MANAGER_APPROVED:
            # HR Final Confirmation
            if user.role not in ("HR_MANAGER", "SUPER_ADMIN"):
                return Response({"error": "Only HR can confirm manager-approved requests."}, status=403)
            
            leave_request.status = LeaveRequest.Status.APPROVED
            leave_request.reviewed_by = user
            leave_request.review_date = timezone.now()
            leave_request.review_remarks = request.data.get("remarks", "HR Confirmed")
            leave_request.save()

            # Update balance only on final HR approval
            balance, _ = LeaveBalance.objects.get_or_create(
                employee=leave_request.employee,
                leave_type=leave_request.leave_type,
                year=leave_request.start_date.year,
            )
            balance.total_used += leave_request.total_days
            balance.total_remaining = balance.total_allocated - balance.total_used
            balance.save()

            return Response({"success": True, "message": "Request confirmed by HR.", "data": LeaveRequestSerializer(leave_request).data})

        return Response({"error": "Request is not in a state that can be approved."}, status=400)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        """Allow Manager or HR to reject at any stage."""
        leave_request = self.get_object()
        user = request.user

        if leave_request.status not in (LeaveRequest.Status.PENDING, LeaveRequest.Status.MANAGER_APPROVED):
            return Response({"error": "Only pending or manager-approved requests can be rejected."}, status=400)

        if user.role not in ("DEPT_MANAGER", "HR_MANAGER", "SUPER_ADMIN"):
            return Response({"error": "You do not have permission to reject requests."}, status=403)

        leave_request.status = LeaveRequest.Status.REJECTED
        leave_request.reviewed_by = user
        leave_request.review_date = timezone.now()
        leave_request.review_remarks = request.data.get("remarks", "Rejected")
        leave_request.save()

        return Response({"success": True, "message": "Request rejected.", "data": LeaveRequestSerializer(leave_request).data})
