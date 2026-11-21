from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.core.permissions import can_manage_employee

from .models import Goal, PerformanceReview, ReviewCycle


class ReviewCycleSerializer(serializers.ModelSerializer):
    review_count = serializers.IntegerField(source="reviews.count", read_only=True)

    class Meta:
        model = ReviewCycle
        fields = ["id", "name", "start_date", "end_date", "self_review_due", "manager_review_due",
                  "status", "review_count", "created_at"]
        read_only_fields = ["id", "status", "created_at"]

    def validate(self, attrs):
        start = attrs.get("start_date", getattr(self.instance, "start_date", None))
        end = attrs.get("end_date", getattr(self.instance, "end_date", None))
        if start and end and end < start:
            raise serializers.ValidationError({"end_date": "Must be after start_date."})
        return attrs


class GoalSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.user.get_full_name", read_only=True)

    class Meta:
        model = Goal
        fields = ["id", "cycle", "employee", "employee_name", "title", "description", "weight", "target",
                  "progress", "self_comment", "manager_rating", "manager_comment", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate(self, attrs):
        request = self.context["request"]
        employee = attrs.get("employee", getattr(self.instance, "employee", None))
        if employee is not None and not can_manage_employee(request.user, employee, "performance.reviews.manage"):
            raise serializers.ValidationError("You can only set goals for employees you manage.")
        return attrs


class PerformanceReviewSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.user.get_full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.code", read_only=True)
    reviewer_name = serializers.CharField(source="reviewer.get_full_name", read_only=True, default=None)
    cycle_name = serializers.CharField(source="cycle.name", read_only=True)
    goals = serializers.SerializerMethodField()

    class Meta:
        model = PerformanceReview
        fields = [
            "id", "cycle", "cycle_name", "employee", "employee_name", "employee_code",
            "reviewer", "reviewer_name", "status",
            "self_rating", "self_comments", "self_submitted_at",
            "manager_rating", "strengths", "improvements", "manager_comments", "manager_submitted_at",
            "final_score", "acknowledged_at", "goals", "created_at",
        ]
        read_only_fields = fields

    @extend_schema_field(GoalSerializer(many=True))
    def get_goals(self, obj):
        return GoalSerializer(obj.employee.goals.filter(cycle=obj.cycle), many=True, context=self.context).data


class GoalProgressSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    progress = serializers.IntegerField(min_value=0, max_value=100, required=False)
    self_comment = serializers.CharField(required=False, allow_blank=True)
    manager_rating = serializers.IntegerField(min_value=1, max_value=5, required=False)
    manager_comment = serializers.CharField(required=False, allow_blank=True)


class SelfReviewSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    comments = serializers.CharField(required=False, allow_blank=True)
    goals = GoalProgressSerializer(many=True, required=False)


class ManagerReviewSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    strengths = serializers.CharField(required=False, allow_blank=True)
    improvements = serializers.CharField(required=False, allow_blank=True)
    comments = serializers.CharField(required=False, allow_blank=True)
    goals = GoalProgressSerializer(many=True, required=False)
