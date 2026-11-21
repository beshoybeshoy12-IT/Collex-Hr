from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.core.exceptions import WorkflowError
from apps.core.permissions import can, can_manage_employee
from apps.employees.models import Employee
from apps.notifications.services import Category, approvers_for, notify

from .models import PerformanceReview, ReviewCycle


def _reviewer_for(employee):
    approvers = approvers_for(employee)
    return approvers[0] if approvers else None


@transaction.atomic
def open_cycle(cycle: ReviewCycle, employees=None):
    """Open a cycle and create a review for every active employee."""
    if cycle.status == ReviewCycle.Status.CLOSED:
        raise WorkflowError("This cycle is closed.")
    employees = employees if employees is not None else Employee.objects.filter(
        is_active=True, employment_status__in=["ACTIVE", "PROBATION"]
    ).select_related("user", "department__head", "reports_to__user")
    created = 0
    for emp in employees:
        review, was_created = PerformanceReview.objects.get_or_create(
            cycle=cycle, employee=emp, defaults={"reviewer": _reviewer_for(emp)}
        )
        if was_created:
            created += 1
            notify(
                emp.user, "Performance review started",
                f"The '{cycle.name}' review is open. Please complete your self-review.",
                category=Category.PERFORMANCE,
                data={"type": "performance_review", "id": review.id},
            )
    cycle.status = ReviewCycle.Status.OPEN
    cycle.save(update_fields=["status", "updated_at"])
    return created


@transaction.atomic
def submit_self_review(review: PerformanceReview, user, *, rating, comments="", goals=None):
    if review.employee.user_id != user.id:
        raise WorkflowError("Only the employee can submit the self-review.")
    if review.status != PerformanceReview.Status.SELF_REVIEW:
        raise WorkflowError("Self-review has already been submitted.")
    for item in goals or []:
        goal = review.employee.goals.filter(cycle=review.cycle, pk=item.get("id")).first()
        if goal is not None:
            goal.progress = max(0, min(int(item.get("progress", goal.progress)), 100))
            goal.self_comment = item.get("self_comment", goal.self_comment)
            goal.save()
    review.self_rating = rating
    review.self_comments = comments
    review.self_submitted_at = timezone.now()
    review.status = PerformanceReview.Status.MANAGER_REVIEW
    review.save()
    if review.reviewer:
        notify(
            review.reviewer, "Self-review submitted",
            f"{review.employee.full_name} submitted their self-review. Please complete your review.",
            category=Category.PERFORMANCE,
            data={"type": "performance_review", "id": review.id, "action": "review"},
        )
    return review


def compute_final_score(review):
    goals = list(review.employee.goals.filter(cycle=review.cycle, manager_rating__isnull=False))
    overall = Decimal(review.manager_rating or 0)
    if not goals:
        return overall
    total_weight = sum(g.weight for g in goals) or 1
    goal_score = sum(Decimal(g.manager_rating) * g.weight for g in goals) / total_weight
    # 70% goals, 30% overall manager judgement
    return (goal_score * Decimal("0.7") + overall * Decimal("0.3")).quantize(Decimal("0.01"))


@transaction.atomic
def submit_manager_review(review: PerformanceReview, user, *, rating, strengths="", improvements="",
                          comments="", goals=None):
    if review.employee.user_id == user.id:
        raise WorkflowError("You cannot review yourself.")
    if not (can(user, "performance.reviews.manage") or review.reviewer_id == user.id
            or can_manage_employee(user, review.employee, "performance.reviews.manage")):
        raise WorkflowError("You are not the reviewer of this employee.")
    if review.status == PerformanceReview.Status.COMPLETED:
        raise WorkflowError("Review already completed.")
    for item in goals or []:
        goal = review.employee.goals.filter(cycle=review.cycle, pk=item.get("id")).first()
        if goal is not None and item.get("manager_rating"):
            goal.manager_rating = max(1, min(int(item["manager_rating"]), 5))
            goal.manager_comment = item.get("manager_comment", goal.manager_comment)
            goal.save()
    review.manager_rating = rating
    review.strengths = strengths
    review.improvements = improvements
    review.manager_comments = comments
    review.manager_submitted_at = timezone.now()
    review.reviewer = review.reviewer or user
    review.status = PerformanceReview.Status.COMPLETED
    review.final_score = compute_final_score(review)
    review.save()
    notify(
        review.employee.user, "Your performance review is ready",
        f"Your manager completed your '{review.cycle.name}' review.",
        category=Category.PERFORMANCE,
        data={"type": "performance_review", "id": review.id},
    )
    return review


def acknowledge(review, user):
    if review.employee.user_id != user.id:
        raise WorkflowError("Only the employee can acknowledge the review.")
    if review.status != PerformanceReview.Status.COMPLETED:
        raise WorkflowError("The review is not completed yet.")
    review.acknowledged_at = timezone.now()
    review.save(update_fields=["acknowledged_at", "updated_at"])
    return review
