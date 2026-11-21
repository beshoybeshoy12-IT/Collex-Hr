from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.permissions import (
    can,
    managed_employees_q,
    require,
    no_user,
    scope_to_user,
)

from . import services
from .models import Goal, PerformanceReview, ReviewCycle
from .serializers import (
    GoalSerializer,
    ManagerReviewSerializer,
    PerformanceReviewSerializer,
    ReviewCycleSerializer,
    SelfReviewSerializer,
)


@extend_schema(tags=["Performance"])
class ReviewCycleViewSet(viewsets.ModelViewSet):
    serializer_class = ReviewCycleSerializer
    permission_classes = [require("performance.reviews.manage", read="any")]
    queryset = ReviewCycle.objects.all()
    filterset_fields = ["status"]

    @action(detail=True, methods=["post"], permission_classes=[require("performance.reviews.manage")])
    def open(self, request, pk=None):
        """Open the cycle and create reviews for all active employees."""
        created = services.open_cycle(self.get_object())
        return Response({"success": True, "data": {"reviews_created": created}})

    @action(detail=True, methods=["post"], permission_classes=[require("performance.reviews.manage")])
    def close(self, request, pk=None):
        cycle = self.get_object()
        cycle.status = ReviewCycle.Status.CLOSED
        cycle.save(update_fields=["status", "updated_at"])
        return Response({"success": True, "data": ReviewCycleSerializer(cycle).data})


@extend_schema(tags=["Performance"])
class GoalViewSet(viewsets.ModelViewSet):
    """Goals / KPIs: managers set them for their team; employees read their own."""

    serializer_class = GoalSerializer
    filterset_fields = ["cycle", "employee"]

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated()]
        return [require("performance.reviews.manage", "team.members.approve")()]

    def get_queryset(self):
        if no_user(self):
            return Goal.objects.none()
        return scope_to_user(Goal.objects.select_related("employee__user", "cycle"), self.request.user, "performance.reviews.manage")


@extend_schema(tags=["Performance"])
class PerformanceReviewViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = PerformanceReviewSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["cycle", "employee", "status"]

    def get_queryset(self):
        if no_user(self):
            return PerformanceReview.objects.none()
        qs = PerformanceReview.objects.select_related("employee__user", "reviewer", "cycle")
        user = self.request.user
        if can(user, "performance.reviews.manage"):
            return qs
        visible = Q(employee__user=user) | Q(reviewer=user)
        if can(user, "team.members.view"):
            visible |= managed_employees_q(user, "employee__")
        return qs.filter(visible).distinct()

    def _ok(self, review):
        return Response({"success": True, "data": PerformanceReviewSerializer(review, context=self.get_serializer_context()).data})

    @extend_schema(request=SelfReviewSerializer)
    @action(detail=True, methods=["post"], url_path="self-review")
    def self_review(self, request, pk=None):
        s = SelfReviewSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        review = services.submit_self_review(
            self.get_object(), request.user, rating=d["rating"], comments=d.get("comments", ""),
            goals=[{**g, "id": str(g["id"])} for g in d.get("goals", [])],
        )
        return self._ok(review)

    @extend_schema(request=ManagerReviewSerializer)
    @action(detail=True, methods=["post"], url_path="manager-review")
    def manager_review(self, request, pk=None):
        s = ManagerReviewSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        review = services.submit_manager_review(
            self.get_object(), request.user, rating=d["rating"], strengths=d.get("strengths", ""),
            improvements=d.get("improvements", ""), comments=d.get("comments", ""),
            goals=[{**g, "id": str(g["id"])} for g in d.get("goals", [])],
        )
        return self._ok(review)

    @action(detail=True, methods=["post"])
    def acknowledge(self, request, pk=None):
        return self._ok(services.acknowledge(self.get_object(), request.user))

    @action(detail=False, methods=["get"], url_path="to-review")
    def to_review(self, request):
        """Reviews waiting for the caller's manager review."""
        qs = self.get_queryset().filter(status=PerformanceReview.Status.MANAGER_REVIEW).filter(
            Q(reviewer=request.user)
        )
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)
