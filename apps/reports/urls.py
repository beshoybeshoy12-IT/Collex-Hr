from django.urls import path

from . import views

app_name = "reports"

urlpatterns = [
    path("dashboard/", views.DashboardView.as_view(), name="dashboard"),
    path("attendance/monthly/", views.MonthlyAttendanceReportView.as_view(), name="attendance-monthly"),
    path("payroll/", views.PayrollPeriodReportView.as_view(), name="payroll-period"),
]
