"""/api/v1/me/ — employee self-service (mobile app)."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.accounts.views import DeviceBindView, DeviceRegisterView

from . import views

app_name = "selfservice"

router = DefaultRouter()
router.register(r"attendance", views.MyAttendanceViewSet, basename="my-attendance")
router.register(r"leaves", views.MyLeaveRequestViewSet, basename="my-leave")
router.register(r"requests", views.MyRequestViewSet, basename="my-request")
router.register(r"payslips", views.MyPayslipViewSet, basename="my-payslip")

urlpatterns = [
    path("", views.MeView.as_view(), name="me"),
    path("home/", views.HomeView.as_view(), name="home"),
    path("work-locations/", views.MyWorkLocationsView.as_view(), name="work-locations"),
    path("leave-balances/", views.MyLeaveBalancesView.as_view(), name="leave-balances"),
    path("loans/", views.MyLoansView.as_view(), name="loans"),
    path("documents/", views.MyDocumentsView.as_view(), name="documents"),
    path("actions/", views.MyActionsView.as_view(), name="actions"),
    path("actions/<uuid:pk>/pdf/", views.MyActionPdfView.as_view(), name="action-pdf"),
    path("assets/", views.MyAssetsView.as_view(), name="assets"),
    path("holidays/", views.MyHolidaysView.as_view(), name="holidays"),
    path("schedule/", views.MyScheduleView.as_view(), name="schedule"),
    path("reviews/", views.MyReviewsView.as_view(), name="reviews"),
    path("devices/", views.MyDevicesView.as_view(), name="devices"),
    path("devices/register/", DeviceRegisterView.as_view(), name="device-register"),
    path("devices/activate/", DeviceBindView.as_view(), name="device-activate"),
    path("approvals/", views.MyApprovalsView.as_view(), name="approvals"),
    path("team/", views.MyTeamView.as_view(), name="team"),
    path("", include(router.urls)),
]
