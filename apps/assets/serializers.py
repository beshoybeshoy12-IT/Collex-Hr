"""Serializers for the Assets app."""
from rest_framework import serializers
from .models import AssetCategory, Asset, AssetAssignment


class AssetCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = AssetCategory
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at"]


class AssetSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Asset
        fields = ["id", "name", "asset_tag", "category", "category_name",
                  "serial_number", "purchase_date", "purchase_cost",
                  "condition", "status", "description", "created_at"]
        read_only_fields = ["id", "created_at"]


class AssetAssignmentSerializer(serializers.ModelSerializer):
    asset_name = serializers.CharField(source="asset.name", read_only=True)
    asset_tag = serializers.CharField(source="asset.asset_tag", read_only=True)
    employee_name = serializers.CharField(source="employee.user.get_full_name", read_only=True)

    class Meta:
        model = AssetAssignment
        fields = ["id", "asset", "asset_name", "asset_tag",
                  "employee", "employee_name", "assigned_date",
                  "returned_date", "assigned_by", "notes", "is_current", "created_at"]
        read_only_fields = ["id", "created_at"]
