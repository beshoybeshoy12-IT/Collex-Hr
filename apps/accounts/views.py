"""Views for authentication and user management."""

from django.contrib.auth import get_user_model
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from django.db.models import Count
from django_filters import rest_framework as filters

from apps.core.access import ALLOWED, CATALOG, CONFLICTS, DEFAULTS
from apps.core.permissions import IsSuperAdmin, require

from . import services
from .models import AccessRole, MobileDevice, SignupRequest
from .serializers import (
    DeviceBindSerializer,
    SignupRequestSerializer,
    SignupSerializer,
    AccessRoleSerializer,
    AvatarUploadSerializer,
    ChangePasswordSerializer,
    DeviceRegisterSerializer,
    ForgotPasswordSerializer,
    LoginSerializer,
    LogoutSerializer,
    MobileDeviceSerializer,
    ProfileUpdateSerializer,
    ResetPasswordSerializer,
    UserAdminSerializer,
    UserRegistrationSerializer,
    UserSerializer,
    process_avatar,
)

User = get_user_model()


@extend_schema(tags=["Auth"])
class LoginView(TokenObtainPairView):
    """Obtain JWT access/refresh tokens. Response also includes `user`."""

    serializer_class = LoginSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"


@extend_schema(tags=["Auth"], request=LogoutSerializer, responses=OpenApiTypes.OBJECT)
class LogoutView(APIView):
    """Blacklist the refresh token and (optionally) stop pushes to this device."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            token = RefreshToken(serializer.validated_data["refresh"])
            if str(token.get("user_id")) != str(request.user.id):
                return Response(
                    {"success": False, "detail": "Token does not belong to this user."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            token.blacklist()
        except TokenError:
            pass  # already expired / blacklisted — logout is idempotent
        device_id = serializer.validated_data.get("device_id")
        if device_id:
            services.deactivate_device(request.user, device_id)
        return Response({"success": True, "message": "Logged out."})


@extend_schema(tags=["Auth"])
class RegisterView(generics.CreateAPIView):
    """Register a new user (HR Managers and SuperAdmins only)."""

    serializer_class = UserRegistrationSerializer
    permission_classes = [require("users.accounts.manage")]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            {
                "success": True,
                "message": "User registered successfully.",
                "data": UserSerializer(user, context={"request": request}).data,
            },
            status=status.HTTP_201_CREATED,
        )


@extend_schema(tags=["Auth"])
class ProfileView(generics.RetrieveUpdateAPIView):
    """
    Retrieve or update the authenticated user's account.

    Only first_name, last_name and preferred_language can be changed here —
    role, email and activation are managed by HR.
    """

    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "patch", "put", "head", "options"]

    def get_object(self):
        return self.request.user

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return ProfileUpdateSerializer
        return UserSerializer

    def update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        super().update(request, *args, **kwargs)
        return Response(UserSerializer(self.get_object(), context={"request": request}).data)


@extend_schema(tags=["Auth"])
class AvatarView(APIView):
    """
    Upload (POST multipart `avatar`) or remove (DELETE) your own photo.

    Employees' photos live on their employee profile so HR and the mobile app
    see the same picture; accounts without a profile keep it on the user.
    """

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def _target(self, user):
        employee = getattr(user, "employee_profile", None)
        return (employee, "profile_picture") if employee is not None else (user, "avatar")

    @extend_schema(request=AvatarUploadSerializer, responses=UserSerializer)
    def post(self, request):
        serializer = AvatarUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            content = process_avatar(serializer.validated_data["avatar"])
        except Exception:
            raise ValidationError({"avatar": ["Unsupported or corrupt image."]})
        obj, field = self._target(request.user)
        old = getattr(obj, field)
        old_name = old.name if old else None
        getattr(obj, field).save(content.name, content, save=False)
        obj.save(update_fields=[field])
        if old_name:
            old.storage.delete(old_name)
        return Response(UserSerializer(request.user, context={"request": request}).data)

    @extend_schema(responses=UserSerializer)
    def delete(self, request):
        obj, field = self._target(request.user)
        file = getattr(obj, field)
        if file:
            file.delete(save=False)
            setattr(obj, field, None)
            obj.save(update_fields=[field])
        return Response(UserSerializer(request.user, context={"request": request}).data)


@extend_schema(tags=["Auth"])
class ChangePasswordView(APIView):
    """Change the authenticated user's password (logs out all other sessions)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=ChangePasswordSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        serializer = ChangePasswordSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.must_change_password = False
        request.user.save()
        services.blacklist_all_tokens(request.user)
        refresh = RefreshToken.for_user(request.user)
        return Response(
            {
                "success": True,
                "message": "Password updated successfully.",
                "data": {"access": str(refresh.access_token), "refresh": str(refresh)},
            },
            status=status.HTTP_200_OK,
        )


@extend_schema(tags=["Auth"], request=ForgotPasswordSerializer, responses=OpenApiTypes.OBJECT)
class ForgotPasswordView(APIView):
    """E-mail a 6-digit reset code. Always returns 200 (does not reveal accounts)."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "otp"

    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.request_password_reset(serializer.validated_data["email"])
        return Response(
            {"success": True, "message": "If the e-mail exists, a reset code has been sent."}
        )


@extend_schema(tags=["Auth"], request=SignupSerializer, responses=OpenApiTypes.OBJECT)
class SignupView(APIView):
    """Ask for an account: it waits for HR, who accepts (adds the employee) or rejects it."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "otp"

    def post(self, request):
        from . import signup

        body = SignupSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        signup.submit(body.validated_data, body.validated_data["client"], request.META.get("REMOTE_ADDR"))
        return Response({"success": True, "message": "Your request was sent. HR will review it."},
                        status=status.HTTP_201_CREATED)


@extend_schema(tags=["Auth"])
class SignupRequestViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """HR: account requests. Accept = add the employee from it (employees API, `signup_request`); or reject."""

    serializer_class = SignupRequestSerializer
    permission_classes = [require("employees.files.create")]
    queryset = SignupRequest.objects.select_related("reviewed_by", "employee__department")
    filterset_fields = ["status", "channel"]
    search_fields = ["first_name", "last_name", "phone_number", "email", "national_id", "job_note"]

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        from . import signup

        req = signup.reject(self.get_object(), request.user, request.data.get("note", ""))
        return Response({"success": True, "data": SignupRequestSerializer(req).data})


@extend_schema(tags=["Auth"], request=DeviceBindSerializer, responses=MobileDeviceSerializer)
class DeviceBindView(APIView):
    """Bind this phone with the code from HR: it is approved for attendance at once."""

    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "otp"

    def post(self, request):
        body = DeviceBindSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        d = dict(body.validated_data)
        code = d.pop("code")
        device = services.bind_device(request.user, code, **d)
        return Response({"success": True, "message": "Phone activated.", "data": MobileDeviceSerializer(device).data})


@extend_schema(tags=["Auth"], request=ResetPasswordSerializer, responses=OpenApiTypes.OBJECT)
class ResetPasswordView(APIView):
    """Set a new password using the e-mailed code."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "otp"

    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ok = services.reset_password_with_otp(**serializer.validated_data)
        if not ok:
            return Response(
                {
                    "success": False,
                    "detail": "Invalid or expired code.",
                    "error": {"code": "INVALID_OTP", "message": "Invalid or expired code.", "details": {}},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response({"success": True, "message": "Password has been reset. Please log in."})


@extend_schema_view(
    list=extend_schema(tags=["Auth"]),
    retrieve=extend_schema(tags=["Auth"]),
    partial_update=extend_schema(tags=["Auth"]),
    update=extend_schema(tags=["Auth"]),
)
class UserViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """
    User accounts (users.manage): set the access level and permission role,
    where the account signs in, activate / deactivate.

    Nobody is created here: a person joins once, as an employee (the employee
    file creates their account). Back-office levels and roles can only be
    granted by a Super Admin.
    """

    serializer_class = UserAdminSerializer
    permission_classes = [require("users.accounts.manage", read=("users.accounts.view",))]
    filterset_fields = ["role", "is_active", "access_role"]

    def get_queryset(self):
        """`?audience=web` the HR back office, `?audience=app` mobile-app staff."""
        from django.db.models import Count, Q

        from apps.core.access import web_users_q

        qs = User.objects.select_related("access_role", "employee_profile__department").annotate(
            devices_approved=Count("devices", filter=Q(devices__status="APPROVED"), distinct=True),
            devices_pending=Count("devices", filter=Q(devices__status="PENDING"), distinct=True),
        )
        audience = self.request.query_params.get("audience")
        if audience in ("web", "app"):
            web_ids = User.objects.filter(web_users_q()).values("pk")
            qs = qs.filter(pk__in=web_ids) if audience == "web" else qs.exclude(pk__in=web_ids)
        return qs
    search_fields = ["email", "first_name", "last_name", "employee_profile__employee_id"]
    ordering_fields = ["date_joined", "email", "last_login", "first_name"]

    @action(detail=True, methods=["post"], url_path="device-code")
    def device_code(self, request, pk=None):
        """The code that binds the employee's phone (`renew`: a new one; the open one stops working)."""
        user = self.get_object()
        if user.role in ("SUPER_ADMIN", "HR_MANAGER") and request.user.role != User.Role.SUPER_ADMIN and user != request.user:
            return Response({"success": False, "detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        approved = MobileDevice.objects.filter(user=user, status=MobileDevice.Status.APPROVED)
        if request.data.get("change_phone"):
            # changing the phone: the current one stops at once, and a new code binds the next
            services.block_devices(approved)
            row = services.device_code(user, request.user, renew=True)
        elif request.data.get("renew"):
            row = services.device_code(user, request.user, renew=True)
        else:
            # a bound phone and no open code: nothing to hand out until HR changes the phone
            row = services.open_device_code(user) or (None if approved.exists() else services.device_code(user, request.user))
        bound = approved.order_by("-approved_at").first()
        return Response({"success": True, "data": {
            "code": row.code if row else None, "created_at": row.created_at if row else None,
            "bound_device": {"model": bound.device_model, "approved_at": bound.approved_at} if bound else None,
        }})

    @action(detail=True, methods=["post"], url_path="reset-password")
    def reset_password(self, request, pk=None):
        """Set the password; `must_change` (default true): changed at the next sign-in."""
        user = self.get_object()
        if user.role in ("SUPER_ADMIN", "HR_MANAGER") and request.user.role != User.Role.SUPER_ADMIN and user != request.user:
            return Response({"success": False, "detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        password = request.data.get("password", "")
        from django.contrib.auth.password_validation import validate_password

        validate_password(password, user=user)
        user.set_password(password)
        # like Active Directory: "must change password at next sign-in" (default) or a permanent password
        user.must_change_password = str(request.data.get("must_change", True)).lower() not in ("false", "0")
        user.save()
        services.blacklist_all_tokens(user)
        return Response({"success": True, "message": "Password set."})


class DeviceFilter(filters.FilterSet):
    """Phones by status, unit, and registration / last-seen dates."""

    department = filters.UUIDFilter(field_name="user__employee_profile__department")
    registered_from = filters.DateFilter(field_name="created_at", lookup_expr="date__gte")
    registered_to = filters.DateFilter(field_name="created_at", lookup_expr="date__lte")
    seen_from = filters.DateFilter(field_name="last_seen_at", lookup_expr="date__gte")
    seen_to = filters.DateFilter(field_name="last_seen_at", lookup_expr="date__lte")

    class Meta:
        model = MobileDevice
        fields = ["status", "platform", "user", "is_active"]


@extend_schema(tags=["Auth"])
class DeviceAdminViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """HR view of employee phones: approve / block device bindings."""

    serializer_class = MobileDeviceSerializer
    permission_classes = [require("users.devices.manage", read=("users.devices.view",))]
    queryset = MobileDevice.objects.select_related(
        "user__employee_profile__department", "approved_by").order_by("-last_seen_at", "-created_at")
    filterset_class = DeviceFilter
    # employee name / code / e-mail, the phone's model or id
    search_fields = ["user__email", "user__first_name", "user__last_name", "user__employee_profile__employee_id",
                     "user__employee_profile__phone_number", "device_model", "device_id", "os_version"]
    ordering_fields = ["created_at", "last_seen_at", "approved_at", "status"]

    @action(detail=True, methods=["post"])
    def replace(self, request, pk=None):
        """Approve this phone in place of the employee's current one (which is blocked)."""
        device = self.get_object()
        old = MobileDevice.objects.filter(user_id=device.user_id, status=MobileDevice.Status.APPROVED).exclude(pk=device.pk)
        services.block_devices(old)
        device = services.set_device_status(device, MobileDevice.Status.APPROVED, request.user)
        return Response({"success": True, "data": MobileDeviceSerializer(device).data})

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        device = services.set_device_status(self.get_object(), MobileDevice.Status.APPROVED, request.user)
        return Response({"success": True, "data": MobileDeviceSerializer(device).data})

    @action(detail=True, methods=["post"])
    def block(self, request, pk=None):
        device = services.set_device_status(self.get_object(), MobileDevice.Status.BLOCKED, request.user)
        return Response({"success": True, "data": MobileDeviceSerializer(device).data})


# a role is due for review this many days after its last review (or creation)
ROLE_REVIEW_DAYS = 90


@extend_schema(tags=["Auth"])
class AccessRoleViewSet(viewsets.ModelViewSet):
    """
    Permission roles. Read: users.manage. Create / edit / delete: Super Admin.
    System roles (one per level) hold the defaults and cannot be deleted.
    """

    serializer_class = AccessRoleSerializer
    search_fields = ["name"]

    def get_permissions(self):
        if self.action in ("list", "retrieve", "catalog"):
            return [require("users.roles.view")()]
        return [IsSuperAdmin()]

    def get_queryset(self):
        return AccessRole.objects.select_related("reviewed_by").annotate(user_count=Count("users")).order_by("-is_system", "base_role", "name")

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        # Users without a custom role follow their level's system role
        fallback = dict(
            User.objects.filter(access_role__isnull=True).values_list("role").annotate(n=Count("id"))
        )
        for row in response.data.get("results", response.data):
            if row["is_system"]:
                row["user_count"] += fallback.get(row["base_role"], 0)
        return response

    def perform_destroy(self, instance):
        from apps.core.exceptions import WorkflowError

        if instance.is_system:
            raise WorkflowError("System roles cannot be deleted.")
        instance.delete()

    @action(detail=False, methods=["get"])
    def catalog(self, request):
        """
        Every permission as the dashboard is laid out: module → feature (page / tab) → action,
        with its risk class; the duties that conflict; which levels may hold each code.
        """
        return Response({
            "success": True,
            "data": {
                "permissions": [
                    {"code": p.code, "module": p.module, "feature": p.feature, "action": p.action, "risk": p.risk}
                    for p in CATALOG
                ],
                "conflicts": [{"a": a, "b": b, "key": key} for a, b, key in CONFLICTS],
                "allowed": {level: sorted(codes) for level, codes in ALLOWED.items()},
                "defaults": {level: sorted(codes) for level, codes in DEFAULTS.items()},
                "review_days": ROLE_REVIEW_DAYS,
            },
        })

    @action(detail=True, methods=["post"])
    def review(self, request, pk=None):
        """Confirm the role's permissions are still right (periodic access review)."""
        from django.utils import timezone

        role = self.get_object()
        AccessRole.objects.filter(pk=role.pk).update(reviewed_at=timezone.now(), reviewed_by=request.user)
        role.refresh_from_db()
        return Response(AccessRoleSerializer(self.get_queryset().get(pk=role.pk)).data)


# Kept for backwards compatibility with /auth/users/ (list only)
UserListView = UserViewSet.as_view({"get": "list"})


@extend_schema(tags=["Auth"], request=DeviceRegisterSerializer, responses=MobileDeviceSerializer)
class DeviceRegisterView(APIView):
    """
    Register / refresh the calling phone (call after every login and whenever
    the FCM token changes). Returns the device including its approval status.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = DeviceRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        device = services.register_device(request.user, **serializer.validated_data)
        return Response({"success": True, "data": MobileDeviceSerializer(device).data})
