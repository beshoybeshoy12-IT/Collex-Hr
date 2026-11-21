"""
Custom User Model — Email as primary identifier.

Uses AbstractBaseUser + PermissionsMixin for maximum flexibility.
Role field drives the RBAC system across the entire platform.
"""

import uuid

from django.contrib.auth.models import (
    AbstractBaseUser,
    BaseUserManager,
    PermissionsMixin,
)
from django.db import models


class UserManager(BaseUserManager):
    """Custom manager for email-based User model."""

    def create_user(self, email, password=None, **extra_fields):
        """
        Create and return a regular user. Employees may have no e-mail: they sign
        in with their employee code or mobile number (apps.accounts.identity).
        """
        email = self.normalize_email(email) if email else None
        # back-office levels reach the web unless told otherwise
        extra_fields.setdefault("web_enabled", extra_fields.get("role") in ("SUPER_ADMIN", "HR_MANAGER"))
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        """Create and return a superuser."""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", "SUPER_ADMIN")

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")
        if not email:
            raise ValueError("A Super Admin needs an e-mail address.")

        return self.create_user(email, password, **extra_fields)


class AccessRole(models.Model):
    """
    A named set of permissions (e.g. "Accountant", "Recruiter") on top of an
    access level. System roles (one per level) hold the defaults for users
    without a custom role. Codes are listed in apps.core.access.PERMISSIONS.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, unique=True)
    description = models.CharField(max_length=255, blank=True)
    base_role = models.CharField(max_length=20, help_text="Access level: HR_MANAGER, DEPT_MANAGER or EMPLOYEE")
    permissions = models.JSONField(default=list, blank=True)
    is_system = models.BooleanField(default=False, help_text="Default role of its level (cannot be deleted)")
    # periodic access review (ISO/IEC 27001 A.5.18): who last confirmed the role is still right, and when
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "accounts_access_role"
        ordering = ["-is_system", "name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        from apps.core.access import ALLOWED, bump_version, normalize

        allowed = ALLOWED.get(self.base_role, frozenset())
        self.permissions = sorted(set(normalize(self.permissions)) & allowed)
        super().save(*args, **kwargs)
        bump_version()

    def delete(self, *args, **kwargs):
        from apps.core.access import bump_version

        result = super().delete(*args, **kwargs)
        bump_version()
        return result


class User(AbstractBaseUser, PermissionsMixin):
    """
    Custom User model using email as the unique identifier.

    Role choices drive the entire RBAC permission system.
    """

    class Role(models.TextChoices):
        SUPER_ADMIN = "SUPER_ADMIN", "Super Admin"
        HR_MANAGER = "HR_MANAGER", "HR Manager"
        DEPT_MANAGER = "DEPT_MANAGER", "Department Manager"
        EMPLOYEE = "EMPLOYEE", "Employee"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    email = models.EmailField(
        verbose_name="email address",
        max_length=255,
        unique=True,
        db_index=True,
        null=True,
        blank=True,
        help_text="Optional for employees, who can sign in with their employee code or mobile number.",
    )
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.EMPLOYEE,
        db_index=True,
    )
    access_role = models.ForeignKey(
        AccessRole,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users",
        help_text="Custom permission role. Empty = the default role of the user's level.",
    )
    is_active = models.BooleanField(default=True)
    # Where the account may sign in, set per account by HR (independent of the
    # access level). Super Admins always reach the web.
    web_enabled = models.BooleanField(default=False, help_text="May sign in to the web dashboard.")
    app_enabled = models.BooleanField(default=True, help_text="May sign in to the mobile app.")
    multi_device = models.BooleanField(
        default=False, help_text="May have more than one approved phone (a new phone does not stop the old one).")
    is_staff = models.BooleanField(default=False)
    # Account photo for users without an employee profile; employees keep
    # theirs on Employee.profile_picture (shared with the mobile app).
    avatar = models.ImageField(upload_to="users/avatars/", null=True, blank=True)
    must_change_password = models.BooleanField(
        default=False,
        help_text="Force the user to set a new password at next login (e.g. HR-issued temp password).",
    )
    preferred_language = models.CharField(
        max_length=5,
        choices=[("ar", "العربية"), ("en", "English")],
        default="ar",
    )
    # the dashboard's last appearance, restored on every sign-in ("" = the web has not saved one yet)
    preferred_theme = models.CharField(max_length=5, choices=[("light", "Light"), ("dark", "Dark")], blank=True, default="")
    date_joined = models.DateTimeField(auto_now_add=True)
    last_login = models.DateTimeField(null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    class Meta:
        db_table = "accounts_user"
        verbose_name = "User"
        verbose_name_plural = "Users"
        ordering = ["-date_joined"]

    def __str__(self):
        return f"{self.get_full_name()} ({self.email or 'no e-mail'})"

    def get_full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def save(self, *args, **kwargs):
        # A custom role carries its level with it
        if self.access_role_id and self.access_role and self.role != self.access_role.base_role:
            self.role = self.access_role.base_role
        super().save(*args, **kwargs)

    @property
    def photo(self):
        """The image shown for this person: employee photo first, else the account avatar."""
        employee = getattr(self, "employee_profile", None)
        if employee is not None and employee.profile_picture:
            return employee.profile_picture
        return self.avatar or None

    @property
    def permission_codes(self):
        from apps.core.access import permissions_of

        return sorted(permissions_of(self))

    def get_short_name(self):
        return self.first_name

    @property
    def is_hr_or_above(self):
        return self.role in (self.Role.SUPER_ADMIN, self.Role.HR_MANAGER)

    @property
    def is_manager_or_above(self):
        return self.role in (
            self.Role.SUPER_ADMIN,
            self.Role.HR_MANAGER,
            self.Role.DEPT_MANAGER,
        )


class MobileDevice(models.Model):
    """
    A phone running the employee mobile app.

    Used for two things:
      * device binding — attendance punches are accepted only from APPROVED devices
      * push notifications — fcm_token receives Firebase pushes
    """

    class Platform(models.TextChoices):
        ANDROID = "ANDROID", "Android"
        IOS = "IOS", "iOS"
        WEB = "WEB", "Web"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending approval"
        APPROVED = "APPROVED", "Approved"
        BLOCKED = "BLOCKED", "Blocked"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="devices")
    device_id = models.CharField(
        max_length=128,
        db_index=True,
        help_text="Stable per-install identifier generated by the app (e.g. Android ID / identifierForVendor).",
    )
    platform = models.CharField(max_length=10, choices=Platform.choices)
    device_model = models.CharField(max_length=100, blank=True)
    os_version = models.CharField(max_length=50, blank=True)
    app_version = models.CharField(max_length=30, blank=True)
    fcm_token = models.TextField(blank=True, help_text="Firebase Cloud Messaging registration token")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    approved_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="approved_devices"
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True, help_text="False after logout from this device")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "accounts_mobile_device"
        ordering = ["-last_seen_at"]
        unique_together = ["user", "device_id"]

    def __str__(self):
        return f"{self.user.email} | {self.platform} {self.device_model} ({self.status})"


class SignupRequest(models.Model):
    """
    Someone asks for an account (from the app or the sign-in page). HR accepts it by
    adding the employee from it (the add-employee form opens filled in; the account
    keeps the password the person chose) or rejects it.
    """

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    class Channel(models.TextChoices):
        APP = "app", "Mobile app"
        WEB = "web", "Web"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)
    phone_number = models.CharField(max_length=20)
    email = models.EmailField(blank=True)
    national_id = models.CharField(max_length=14, blank=True)
    # what they do / where they work, in their own words (HR picks the real unit and job)
    job_note = models.CharField(max_length=200, blank=True)
    password_hash = models.CharField(max_length=128)
    channel = models.CharField(max_length=5, choices=Channel.choices, default=Channel.APP)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField(max_length=500, blank=True)
    employee = models.ForeignKey("employees.Employee", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_signup_request"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.phone_number}) — {self.status}"

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()


class DeviceCode(models.Model):
    """
    The code that binds an employee's phone (digits, made by the system). The
    employee signs in with their password, then enters it once on the phone: that
    phone is approved for attendance. It stays valid until a phone is bound with it;
    a new code replaces the open one.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="device_codes")
    code = models.CharField(max_length=12)
    attempts = models.PositiveSmallIntegerField(default=0)
    used_at = models.DateTimeField(null=True, blank=True)
    used_device = models.ForeignKey("MobileDevice", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_device_code"
        ordering = ["-created_at"]


class PasswordResetOTP(models.Model):
    """One-time code e-mailed for the forgot-password flow. Only the hash is stored."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reset_otps")
    code_hash = models.CharField(max_length=128)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_password_reset_otp"
        ordering = ["-created_at"]
