from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

app_name = "performance"
router = DefaultRouter()
router.register(r"cycles", views.ReviewCycleViewSet, basename="cycle")
router.register(r"goals", views.GoalViewSet, basename="goal")
router.register(r"reviews", views.PerformanceReviewViewSet, basename="review")

urlpatterns = [path("", include(router.urls))]
