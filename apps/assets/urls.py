"""URL configuration for the Assets app."""
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from . import views

app_name = "assets"
router = DefaultRouter()
router.register(r"categories", views.AssetCategoryViewSet, basename="asset-category")
router.register(r"stores", views.AssetStoreViewSet, basename="asset-store")
router.register(r"assignments", views.AssetAssignmentViewSet, basename="asset-assignment")
router.register(r"", views.AssetViewSet, basename="asset")

urlpatterns = [
    path("", include(router.urls)),
]
