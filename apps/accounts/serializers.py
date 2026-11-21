"""Serializers for authentication and user management."""

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from apps.core.access import ALLOWED, PERMISSIONS, conflicts_in, implied

from .models import AccessRole, MobileDevice, SignupRequest

User = get_user_model()
STAFF_LEVELS = ("SUPER_ADMIN", "HR_MANAGER")


def _assert_can_grant_role(request, role):
    """Only a Super Admin may create or promote Super Admins / back-office users."""
    if role in STAFF_LEVELS and request.user.role != User.Role.SUPER_ADMIN:
        raise serializers.ValidationError({"role": "Only a Super Admin can assign this level."})


def _assert_can_grant_access_role(request, access_role):
    if access_role is not None and access_role.base_role in STAFF_LEVELS and request.user.role != User.Role.SUPER_ADMIN:
        raise serializers.ValidationError({"access_role": "Only a Super Admin can assign back-office roles."})


class UserRegistrationSerializer(serializers.ModelSerializer):
    """Serializer for creating new users (HR only)."""

    password = serializers.CharField(
        write_only=True,
        min_length=10,
        style={"input_type": "password"},
    )
    password_confirm = serializers.CharField(
        write_only=True,
        style={"input_type": "password"},
    )

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "role",
            "preferred_language",
            "must_change_password",
            "password",
            "password_confirm",
        ]
        read_only_fields = ["id"]

    def validate(self, attrs):
        if attrs["password"] != attrs.pop("password_confirm"):
            raise serializers.ValidationError(
                {"password_confirm": "Passwords do not match."}
            )
        _assert_can_grant_role(self.context["request"], attrs.get("role", User.Role.EMPLOYEE))
        validate_password(attrs["password"])
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class AvatarMixin(serializers.Serializer):
    avatar = serializers.SerializerMethodField()

    def get_avatar(self, obj) -> str | None:
        photo = obj.photo
        if not photo:
            return None
        request = self.context.get("request")
        return request.build_absolute_uri(photo.url) if request else photo.url


class UserSerializer(AvatarMixin, serializers.ModelSerializer):
    """Read-only serializer for user details."""

    full_name = serializers.CharField(source="get_full_name", read_only=True)
    employee_id = serializers.SerializerMethodField()
    employee_code = serializers.SerializerMethodField()
    permissions = serializers.ListField(source="permission_codes", child=serializers.CharField(), read_only=True)
    access_role_name = serializers.CharField(source="access_role.name", read_only=True, default=None)
    web_access = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "avatar",
            "role",
            "access_role",
            "access_role_name",
            "permissions",
            "web_access",
            "is_active",
            "must_change_password",
            "preferred_language",
            "preferred_theme",
            "employee_id",
            "employee_code",
            "date_joined",
            "last_login",
        ]
        read_only_fields = fields

    def get_web_access(self, obj) -> bool:
        """False = mobile app only (employee level)."""
        from apps.core.access import has_web_access

        return has_web_access(obj)

    def get_employee_id(self, obj) -> str | None:
        profile = getattr(obj, "employee_profile", None)
        return str(profile.id) if profile else None

    def get_employee_code(self, obj) -> str | None:
        profile = getattr(obj, "employee_profile", None)
        return profile.code if profile else None


AVATAR_MAX_BYTES = 3 * 1024 * 1024
AVATAR_SIZE = 512


class AvatarUploadSerializer(serializers.Serializer):
    avatar = serializers.ImageField()

    def validate_avatar(self, image):
        if image.size > AVATAR_MAX_BYTES:
            raise serializers.ValidationError("Image must be 3 MB or smaller.")
        return image


def process_avatar(image):
    """Square-crop and shrink an uploaded photo to a small JPEG."""
    from io import BytesIO
    from uuid import uuid4

    from django.core.files.base import ContentFile
    from PIL import Image, ImageOps

    img = ImageOps.exif_transpose(Image.open(image))
    img = ImageOps.fit(img.convert("RGB"), (AVATAR_SIZE, AVATAR_SIZE), Image.LANCZOS)
    out = BytesIO()
    img.save(out, "JPEG", quality=85, optimize=True)
    return ContentFile(out.getvalue(), name=f"{uuid4().hex}.jpg")


class ProfileUpdateSerializer(serializers.ModelSerializer):
    """What a user may change about their own account. Role/active/email are NOT editable."""

    class Meta:
        model = User
        fields = ["first_name", "last_name", "preferred_language", "preferred_theme"]


class UserAdminSerializer(AvatarMixin, serializers.ModelSerializer):
    """User account management: level, permission role, activation (users.manage)."""

    full_name = serializers.CharField(source="get_full_name", read_only=True)
    access_role_name = serializers.CharField(source="access_role.name", read_only=True, default=None)
    permissions = serializers.ListField(source="permission_codes", child=serializers.CharField(), read_only=True)
    employee_id = serializers.SerializerMethodField()
    employee_code = serializers.SerializerMethodField()
    password = serializers.CharField(write_only=True, required=False, min_length=10, style={"input_type": "password"})
    web_access = serializers.SerializerMethodField()
    department_name = serializers.SerializerMethodField()
    biometric_id = serializers.SerializerMethodField()
    devices_approved = serializers.IntegerField(read_only=True, default=0)
    devices_pending = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = User
        fields = [
            "id", "email", "first_name", "last_name", "full_name", "avatar", "role",
            "access_role", "access_role_name", "permissions", "employee_id", "employee_code",
            "is_active", "must_change_password", "preferred_language",
            "date_joined", "last_login", "password",
            "web_access", "web_enabled", "app_enabled", "multi_device",
            "department_name", "biometric_id", "devices_approved", "devices_pending",
        ]
        read_only_fields = ["id", "date_joined", "last_login"]

    def get_employee_id(self, obj) -> str | None:
        profile = getattr(obj, "employee_profile", None)
        return str(profile.id) if profile else None

    def get_employee_code(self, obj) -> str | None:
        profile = getattr(obj, "employee_profile", None)
        return profile.code if profile else None

    def get_web_access(self, obj) -> bool:
        from apps.core.access import has_web_access

        return has_web_access(obj)

    def get_department_name(self, obj) -> str | None:
        profile = getattr(obj, "employee_profile", None)
        return profile.department.display_name if profile and profile.department_id else None

    def get_biometric_id(self, obj) -> str | None:
        profile = getattr(obj, "employee_profile", None)
        return profile.biometric_id if profile else None

    def validate_role(self, value):
        _assert_can_grant_role(self.context["request"], value)
        return value

    def validate_access_role(self, value):
        _assert_can_grant_access_role(self.context["request"], value)
        return value

    def validate(self, attrs):
        request = self.context["request"]
        instance = self.instance
        if instance is not None:
            if instance.role in STAFF_LEVELS and request.user.role != User.Role.SUPER_ADMIN and instance.pk != request.user.pk:
                raise serializers.ValidationError("Only a Super Admin can change back-office accounts.")
            if instance.pk == request.user.pk:
                if ("role" in attrs and attrs["role"] != instance.role) or (
                    "access_role" in attrs and attrs["access_role"] != instance.access_role
                ):
                    raise serializers.ValidationError({"role": "You cannot change your own access."})
                if attrs.get("is_active") is False:
                    raise serializers.ValidationError({"is_active": "You cannot deactivate yourself."})
                if attrs.get("web_enabled") is False and instance.role != User.Role.SUPER_ADMIN:
                    raise serializers.ValidationError({"web_enabled": "You cannot close the web to yourself."})
        else:
            if not attrs.get("password"):
                raise serializers.ValidationError({"password": "A temporary password is required."})
            validate_password(attrs["password"])
        access_role = attrs.get("access_role", getattr(instance, "access_role", None))
        role = attrs.get("role", getattr(instance, "role", User.Role.EMPLOYEE))
        if access_role is not None:
            if "role" in attrs and attrs["role"] != access_role.base_role and "access_role" not in attrs:
                attrs["access_role"] = None  # level changed away from the custom role's level
            else:
                attrs["role"] = access_role.base_role
                _assert_can_grant_role(request, access_role.base_role)
        elif role == User.Role.SUPER_ADMIN and "access_role" in attrs and attrs["access_role"] is not None:
            raise serializers.ValidationError({"access_role": "Super Admins have every permission."})
        return attrs

    def update(self, instance, validated_data):
        validated_data.pop("password", None)  # use the reset-password action
        return super().update(instance, validated_data)


class AccessRoleSerializer(serializers.ModelSerializer):
    user_count = serializers.IntegerField(read_only=True, default=0)
    reviewed_by_name = serializers.SerializerMethodField()
    conflicts = serializers.SerializerMethodField()

    class Meta:
        model = AccessRole
        fields = ["id", "name", "description", "base_role", "permissions", "is_system", "user_count",
                  "reviewed_at", "reviewed_by_name", "conflicts", "created_at", "updated_at"]
        read_only_fields = ["id", "is_system", "reviewed_at", "created_at", "updated_at"]

    def get_reviewed_by_name(self, obj) -> str | None:
        u = obj.reviewed_by
        return (u.get_full_name() or u.email) if u else None

    def get_conflicts(self, obj) -> list:
        """Duties this role combines that should be split between people (segregation of duties)."""
        return conflicts_in(obj.permissions)

    def validate_base_role(self, value):
        if value not in ("HR_MANAGER", "DEPT_MANAGER", "EMPLOYEE"):
            raise serializers.ValidationError("Choose HR_MANAGER, DEPT_MANAGER or EMPLOYEE.")
        if self.instance is not None and self.instance.is_system and value != self.instance.base_role:
            raise serializers.ValidationError("A system role keeps its level.")
        return value

    def validate(self, attrs):
        base = attrs.get("base_role", getattr(self.instance, "base_role", None))
        perms = attrs.get("permissions", getattr(self.instance, "permissions", []))
        unknown = [p for p in perms if p not in PERMISSIONS]
        if unknown:
            raise serializers.ValidationError({"permissions": f"Unknown permissions: {', '.join(unknown)}"})
        not_allowed = [p for p in perms if p not in ALLOWED.get(base, ())]
        if not_allowed:
            raise serializers.ValidationError({"permissions": f"Not available at this level: {', '.join(not_allowed)}"})
        if "permissions" in attrs:  # any action on a screen includes viewing it
            attrs["permissions"] = sorted(implied(perms))
        return attrs


class ChangePasswordSerializer(serializers.Serializer):
    """Serializer for password change endpoint."""

    old_password = serializers.CharField(required=True)
    new_password = serializers.CharField(required=True, min_length=10)

    def validate_old_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Old password is incorrect.")
        return value

    def validate_new_password(self, value):
        validate_password(value, user=self.context["request"].user)
        return value


class LoginSerializer(TokenObtainPairSerializer):
    """
    JWT login that also returns the user profile (saves the mobile app a round trip).

    The web dashboard sends `client: "web"`: employee-level accounts get exactly
    the "wrong credentials" answer there, so the web reveals nothing to them
    (they only know the mobile app, which is unaffected).
    """

    def validate(self, attrs):
        from rest_framework.exceptions import AuthenticationFailed

        from apps.core.access import has_web_access

        from apps.core.access import has_app_access

        client = "web" if self.initial_data.get("client") == "web" else "app"
        try:
            data = super().validate(attrs)
        except AuthenticationFailed:
            from .signup import state_for_login

            state = state_for_login(attrs.get(self.username_field), attrs.get("password"), client)
            if state == "PENDING":
                raise AuthenticationFailed("Your account request is waiting for HR approval.", "SIGNUP_PENDING")
            if state == "REJECTED":
                raise AuthenticationFailed("Your account request was not approved. Contact HR.", "SIGNUP_REJECTED")
            raise
        # the web sends client "web"; everything else is the mobile app. An account
        # closed to that side gets exactly the wrong-credentials answer.
        allowed = has_web_access(self.user) if client == "web" else has_app_access(self.user)
        if not allowed:
            raise AuthenticationFailed(self.error_messages["no_active_account"], "no_active_account")
        # stamp the side on the tokens, so switching it off later ends those sessions too
        refresh = self.get_token(self.user)
        refresh["client"] = client
        data["refresh"] = str(refresh)
        data["access"] = str(refresh.access_token)
        data["user"] = UserSerializer(self.user, context=self.context).data
        return data


class SignupSerializer(serializers.Serializer):
    """Someone asks for an account."""

    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    phone_number = serializers.CharField(max_length=20)
    email = serializers.EmailField(required=False, allow_blank=True)
    national_id = serializers.CharField(max_length=14, required=False, allow_blank=True)
    job_note = serializers.CharField(max_length=200, required=False, allow_blank=True)
    password = serializers.CharField(min_length=10, max_length=128)
    confirm_password = serializers.CharField(max_length=128)
    client = serializers.ChoiceField(choices=["app", "web"], required=False, default="app")

    def validate_phone_number(self, value):
        from apps.employees.serializers import clean_phone

        value = clean_phone(value)
        if len(value) < 8:
            raise serializers.ValidationError("Enter a valid mobile number.")
        return value

    def validate_national_id(self, value):
        value = (value or "").strip()
        if value and not (value.isascii() and value.isdigit() and len(value) == 14):
            raise serializers.ValidationError("The national ID is 14 digits.")
        return value

    def validate(self, attrs):
        from . import signup

        if attrs["password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({"confirm_password": "The passwords do not match."})
        validate_password(attrs["password"])
        errors = {f: signup.taken(f, attrs.get(f)) for f in ("phone_number", "email", "national_id")}
        errors = {f: m for f, m in errors.items() if m}
        if errors:
            raise serializers.ValidationError(errors)
        return attrs


class SignupRequestSerializer(serializers.ModelSerializer):
    reviewed_by_name = serializers.CharField(source="reviewed_by.get_full_name", read_only=True, default=None)
    employee_code = serializers.CharField(source="employee.code", read_only=True, default=None)

    class Meta:
        model = SignupRequest
        fields = ["id", "first_name", "last_name", "full_name", "phone_number", "email", "national_id", "job_note",
                  "channel", "status", "reviewed_by_name", "reviewed_at", "review_note", "employee", "employee_code",
                  "created_at"]
        read_only_fields = fields


class DeviceBindSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=20)
    device_id = serializers.CharField(max_length=128)
    platform = serializers.ChoiceField(choices=MobileDevice.Platform.choices)
    device_model = serializers.CharField(max_length=100, required=False, allow_blank=True)
    os_version = serializers.CharField(max_length=50, required=False, allow_blank=True)
    app_version = serializers.CharField(max_length=30, required=False, allow_blank=True)


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()
    device_id = serializers.CharField(required=False, allow_blank=True)


class ForgotPasswordSerializer(serializers.Serializer):
    # the e-mail, the employee code or the mobile number
    email = serializers.CharField(max_length=255)


class ResetPasswordSerializer(serializers.Serializer):
    email = serializers.CharField(max_length=255)
    code = serializers.CharField(min_length=4, max_length=10)
    new_password = serializers.CharField(min_length=10)

    def validate_new_password(self, value):
        validate_password(value)
        return value


class MobileDeviceSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source="user.email", read_only=True)
    user_name = serializers.CharField(source="user.get_full_name", read_only=True)
    employee_code = serializers.SerializerMethodField()
    department_name = serializers.SerializerMethodField()
    approved_by_name = serializers.CharField(source="approved_by.get_full_name", read_only=True, default=None)
    # the employee's other approved phone(s): approving this one with "replace" blocks them
    replaces = serializers.SerializerMethodField()
    # the employee may keep several approved phones
    multi_device = serializers.BooleanField(source="user.multi_device", read_only=True)

    class Meta:
        model = MobileDevice
        fields = [
            "id", "user", "user_email", "user_name", "employee_code", "department_name", "device_id", "platform",
            "device_model", "os_version", "app_version", "status",
            "approved_by", "approved_by_name", "approved_at", "last_seen_at", "is_active", "created_at", "replaces",
            "multi_device",
        ]
        read_only_fields = fields

    def _profile(self, obj):
        return getattr(obj.user, "employee_profile", None)

    def get_employee_code(self, obj):
        p = self._profile(obj)
        return p.code if p else None

    def get_department_name(self, obj):
        p = self._profile(obj)
        return p.department_name if p else None

    def get_replaces(self, obj) -> list[str]:
        others = MobileDevice.objects.filter(user_id=obj.user_id, status=MobileDevice.Status.APPROVED).exclude(pk=obj.pk)
        return [d.device_model or d.platform for d in others]


class DeviceRegisterSerializer(serializers.Serializer):
    device_id = serializers.CharField(max_length=128)
    platform = serializers.ChoiceField(choices=MobileDevice.Platform.choices)
    device_model = serializers.CharField(max_length=100, required=False, allow_blank=True)
    os_version = serializers.CharField(max_length=50, required=False, allow_blank=True)
    app_version = serializers.CharField(max_length=30, required=False, allow_blank=True)
    fcm_token = serializers.CharField(required=False, allow_blank=True)
