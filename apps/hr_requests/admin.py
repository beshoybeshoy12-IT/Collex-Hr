from django.contrib import admin

from .models import EmployeeRequest


@admin.register(EmployeeRequest)
class EmployeeRequestAdmin(admin.ModelAdmin):
    list_display = ("employee", "request_type", "status", "start_date", "end_date", "created_at")
    list_filter = ("request_type", "status")
    search_fields = ("employee__employee_id", "employee__user__email", "reason")
    raw_id_fields = ("employee", "reviewed_by", "manager_approved_by")
