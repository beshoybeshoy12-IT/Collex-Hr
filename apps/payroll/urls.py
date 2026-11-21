"""URL configuration for the Payroll app."""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

app_name = "payroll"
router = DefaultRouter()
router.register(r"components", views.SalaryComponentViewSet, basename="component")
router.register(r"structures", views.SalaryStructureViewSet, basename="structure")
router.register(r"employee-salary", views.EmployeeSalaryViewSet, basename="employee-salary")
router.register(r"runs", views.PayrollRunViewSet, basename="payroll-run")
router.register(r"payslips", views.PayslipViewSet, basename="payslip")
router.register(r"loans", views.LoanViewSet, basename="loan")
router.register(r"policies", views.PayrollPolicyViewSet, basename="policy")

urlpatterns = [
    path("settings/", views.PayrollSettingsView.as_view(), name="payroll-settings"),
    path("", include(router.urls)),
]
