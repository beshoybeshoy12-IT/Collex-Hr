from django.contrib import admin

from .models import Goal, PerformanceReview, ReviewCycle


@admin.register(ReviewCycle)
class ReviewCycleAdmin(admin.ModelAdmin):
    list_display = ("name", "start_date", "end_date", "status")


@admin.register(Goal)
class GoalAdmin(admin.ModelAdmin):
    list_display = ("employee", "cycle", "title", "weight", "progress", "manager_rating")
    list_filter = ("cycle",)


@admin.register(PerformanceReview)
class PerformanceReviewAdmin(admin.ModelAdmin):
    list_display = ("employee", "cycle", "status", "self_rating", "manager_rating", "final_score")
    list_filter = ("cycle", "status")
