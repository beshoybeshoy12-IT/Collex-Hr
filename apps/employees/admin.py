"""Admin configuration for Employees app."""

from django.contrib import admin

from .models import Department, Designation, Employee, EmployeeDocument


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "head", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "code")


@admin.register(Designation)
class DesignationAdmin(admin.ModelAdmin):
    list_display = ("title", "grade")
    ordering = ("grade__rank", "title")


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = (
        "employee_id", "full_name", "department",
        "designation", "employment_status", "date_of_joining",
    )
    list_filter = ("employment_status", "employment_type", "department")
    search_fields = ("employee_id", "user__first_name", "user__last_name", "user__email")
    raw_id_fields = ("user", "reports_to")


@admin.register(EmployeeDocument)
class EmployeeDocumentAdmin(admin.ModelAdmin):
    list_display = ("employee", "doc_type", "title", "expiry_date", "visible_to_employee")
    list_filter = ("doc_type",)
    search_fields = ("employee__employee_id", "title", "document_number")
