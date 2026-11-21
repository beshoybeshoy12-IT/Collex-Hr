"""Admin for Asset models."""
from django.contrib import admin
from .models import AssetCategory, Asset, AssetAssignment


@admin.register(AssetCategory)
class AssetCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "code_prefix", "requires_serial")


@admin.register(Asset)
class AssetAdmin(admin.ModelAdmin):
    list_display = ("asset_tag", "name", "category", "status", "condition", "purchase_date")
    list_filter = ("status", "condition", "category")
    search_fields = ("asset_tag", "name", "serial_number")


@admin.register(AssetAssignment)
class AssetAssignmentAdmin(admin.ModelAdmin):
    list_display = ("asset", "employee", "assigned_date", "state", "returned_date")
    list_filter = ("state",)
