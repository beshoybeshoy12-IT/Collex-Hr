"""
Performance management: review cycles, goals / KPIs and reviews.

Flow per employee in a cycle:
    SELF_REVIEW  (employee rates themself + goal progress)
 →  MANAGER_REVIEW (manager rates)
 →  COMPLETED  (employee acknowledges)
"""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.core.models import TimeStampedModel
from apps.employees.models import Employee

RATING = [MinValueValidator(1), MaxValueValidator(5)]


class ReviewCycle(TimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        OPEN = "OPEN", "Open"
        CLOSED = "CLOSED", "Closed"

    name = models.CharField(max_length=150, help_text="e.g. 2026 H2 review")
    start_date = models.DateField()
    end_date = models.DateField()
    self_review_due = models.DateField(null=True, blank=True)
    manager_review_due = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT, db_index=True)

    class Meta:
        db_table = "performance_cycle"
        ordering = ["-start_date"]

    def __str__(self):
        return self.name


class Goal(TimeStampedModel):
    """A KPI / objective for an employee within a cycle."""

    cycle = models.ForeignKey(ReviewCycle, on_delete=models.CASCADE, related_name="goals")
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="goals")
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    weight = models.PositiveSmallIntegerField(default=1, help_text="Relative importance")
    target = models.CharField(max_length=255, blank=True, help_text="e.g. 'Close 20 deals'")
    progress = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(100)])
    self_comment = models.TextField(blank=True)
    manager_rating = models.PositiveSmallIntegerField(null=True, blank=True, validators=RATING)
    manager_comment = models.TextField(blank=True)

    class Meta:
        db_table = "performance_goal"
        ordering = ["-weight", "title"]

    def __str__(self):
        return f"{self.employee.employee_id} | {self.title}"


class PerformanceReview(TimeStampedModel):
    class Status(models.TextChoices):
        SELF_REVIEW = "SELF_REVIEW", "Waiting for self review"
        MANAGER_REVIEW = "MANAGER_REVIEW", "Waiting for manager review"
        COMPLETED = "COMPLETED", "Completed"

    cycle = models.ForeignKey(ReviewCycle, on_delete=models.CASCADE, related_name="reviews")
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="performance_reviews")
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="performance_reviews_to_do",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SELF_REVIEW, db_index=True)

    self_rating = models.PositiveSmallIntegerField(null=True, blank=True, validators=RATING)
    self_comments = models.TextField(blank=True)
    self_submitted_at = models.DateTimeField(null=True, blank=True)

    manager_rating = models.PositiveSmallIntegerField(null=True, blank=True, validators=RATING)
    strengths = models.TextField(blank=True)
    improvements = models.TextField(blank=True)
    manager_comments = models.TextField(blank=True)
    manager_submitted_at = models.DateTimeField(null=True, blank=True)

    final_score = models.DecimalField(
        max_digits=4, decimal_places=2, null=True, blank=True,
        help_text="Weighted goal ratings blended with the overall manager rating (1–5)",
    )
    acknowledged_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "performance_review"
        ordering = ["-created_at"]
        unique_together = ["cycle", "employee"]

    def __str__(self):
        return f"{self.employee.employee_id} | {self.cycle.name} | {self.status}"
