"""URL configuration for the Accounts app."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView, TokenVerifyView

from . import views

app_name = "accounts"

router = DefaultRouter()
router.register(r"users", views.UserViewSet, basename="user")
router.register(r"devices", views.DeviceAdminViewSet, basename="device")
router.register(r"roles", views.AccessRoleViewSet, basename="access-role")
router.register(r"signup-requests", views.SignupRequestViewSet, basename="signup-request")

urlpatterns = [
    # JWT Authentication
    path("login/", views.LoginView.as_view(), name="token_obtain_pair"),
    path("logout/", views.LogoutView.as_view(), name="logout"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("token/verify/", TokenVerifyView.as_view(), name="token_verify"),
    # Password
    path("change-password/", views.ChangePasswordView.as_view(), name="change_password"),
    path("forgot-password/", views.ForgotPasswordView.as_view(), name="forgot_password"),
    path("reset-password/", views.ResetPasswordView.as_view(), name="reset_password"),
    path("signup/", views.SignupView.as_view(), name="signup"),
    # Account
    path("register/", views.RegisterView.as_view(), name="register"),
    path("profile/", views.ProfileView.as_view(), name="profile"),
    path("profile/avatar/", views.AvatarView.as_view(), name="profile_avatar"),
    path("device/register/", views.DeviceRegisterView.as_view(), name="device_register"),
    # User + device management (HR)
    path("", include(router.urls)),
]
