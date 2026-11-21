"""
HRMS Base Settings.

Common configuration shared across all environments.
Uses django-environ for 12-factor app configuration.
"""

import os
from datetime import timedelta
from pathlib import Path

import environ

# ─── Path Configuration ────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# ─── Environment Variables ─────────────────────────────────────────────────────
env = environ.Env(
    DJANGO_DEBUG=(bool, False),
    DJANGO_ALLOWED_HOSTS=(list, ["localhost", "127.0.0.1"]),
)
environ.Env.read_env(os.path.join(BASE_DIR, ".env"))

# ─── Core Settings ─────────────────────────────────────────────────────────────
SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env("DJANGO_DEBUG")
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS")

# ─── Custom User Model ─────────────────────────────────────────────────────────
AUTH_USER_MODEL = "accounts.User"

# ─── Application Definition ───────────────────────────────────────────────────

DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "django_filters",
    "corsheaders",
    "drf_spectacular",
    "django_celery_beat",
    "django_celery_results",
]

LOCAL_APPS = [
    "apps.core",
    "apps.accounts",
    "apps.employees",
    "apps.attendance",
    "apps.payroll",
    "apps.leaves",
    "apps.assets",
    "apps.notifications",
    "apps.audit",
    "apps.hr_requests",
    "apps.selfservice",
    "apps.performance",
    "apps.reports",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

# ─── Middleware ────────────────────────────────────────────────────────────────
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.audit.middleware.AuditContextMiddleware",
    "apps.core.language.RequestLanguageMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# ─── Database (PostgreSQL) ─────────────────────────────────────────────────────
# SQLite by default; set DATABASE_URL=postgres://user:pass@host:5432/db in production
# (and `pip install psycopg2-binary`).
DATABASES = {
    "default": env.db("DATABASE_URL", default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}"),
}

# ─── Password Validation ──────────────────────────────────────────────────────
# Sign in with the e-mail, the employee code or the mobile number (apps/accounts/identity.py)
AUTHENTICATION_BACKENDS = ["apps.accounts.identity.IdentifierBackend"]

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
    {
        "NAME": "apps.accounts.validators.NoArabicPasswordValidator",
    },
]

# ─── Internationalization ─────────────────────────────────────────────────────
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Africa/Cairo"
USE_I18N = True
USE_TZ = True

# ─── Static & Media Files ─────────────────────────────────────────────────────
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

# ─── Default Primary Key ──────────────────────────────────────────────────────
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ─── Django REST Framework ─────────────────────────────────────────────────────
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "apps.audit.authentication.AuditedJWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "apps.core.filters.CodeSearchFilter",
        "rest_framework.filters.OrderingFilter",
    ),
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.StandardResultsPagination",
    "PAGE_SIZE": 25,
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "30/minute",
        "user": "120/minute",
        "login": "10/minute",
        "otp": "5/minute",
        "punch": "20/minute",
    },
    "EXCEPTION_HANDLER": "apps.core.exceptions.custom_exception_handler",
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "DATETIME_FORMAT": "%Y-%m-%dT%H:%M:%S%z",
    "DATE_FORMAT": "%Y-%m-%d",
    "TIME_FORMAT": "%H:%M:%S",
}

# ─── SimpleJWT Configuration ──────────────────────────────────────────────────
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "ALGORITHM": "HS256",
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

# ─── drf-spectacular (Swagger) ─────────────────────────────────────────────────
SPECTACULAR_SETTINGS = {
    "TITLE": "HRMS API",
    "DESCRIPTION": "Human Resource Management System - RESTful API",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "SCHEMA_PATH_PREFIX": r"/api/v1/",
    "ENUM_NAME_OVERRIDES": {
        "UserRoleEnum": "apps.accounts.models.User.Role",
        "AttendanceSourceEnum": "apps.attendance.models.AttendanceRecord.Source",
    },
    "TAGS": [
        {"name": "Auth", "description": "Authentication & Authorization"},
        {"name": "Employees", "description": "Employee Management"},
        {"name": "Attendance", "description": "Attendance & Biometric Logs"},
        {"name": "Payroll", "description": "Payroll & Salary Engine"},
        {"name": "Leaves", "description": "Leave Management"},
        {"name": "Assets", "description": "Asset Tracking"},
        {"name": "Self Service", "description": "Employee self-service (mobile app) — /api/v1/me/"},
        {"name": "Requests", "description": "Permissions, missions, advances, corrections"},
        {"name": "Notifications", "description": "In-app + push notifications, announcements"},
        {"name": "Performance", "description": "Performance reviews & KPIs"},
        {"name": "Reports", "description": "Dashboards & reports"},
        {"name": "Audit", "description": "Audit trail"},
    ],
}

# ─── CORS Configuration ───────────────────────────────────────────────────────
# Native mobile apps are not subject to CORS; this only concerns the web dashboard.
CORS_ALLOW_ALL_ORIGINS = env.bool("CORS_ALLOW_ALL_ORIGINS", default=DEBUG)
CORS_ALLOWED_ORIGINS = env.list(
    "CORS_ALLOWED_ORIGINS",
    default=["http://localhost:3000", "http://localhost:3055"],
)

CORS_ALLOW_CREDENTIALS = True
# lets the dashboard read the file name of downloads (forms, reports)
CORS_EXPOSE_HEADERS = ["Content-Disposition"]

# ─── Celery Configuration ─────────────────────────────────────────────────────
# memory:// only works inside a single process (no beat/worker split).
# Set CELERY_BROKER_URL=redis://... in .env for real scheduled jobs.
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="memory://")
CELERY_RESULT_BACKEND = "django-db"

CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 30 * 60  # 30 minutes
CELERY_TASK_SOFT_TIME_LIMIT = 25 * 60  # 25 minutes (graceful shutdown)
CELERY_WORKER_MAX_TASKS_PER_CHILD = 1000
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_RESULT_EXTENDED = True

# ─── Redis Cache ───────────────────────────────────────────────────────────────
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "unique-snowflake",
    }
}

# ─── Email Configuration ──────────────────────────────────────────────────────
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = env("EMAIL_HOST", default="smtp.gmail.com")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="noreply@hrms.com")

# ─── Biometric Device Settings ─────────────────────────────────────────────────
BIOMETRIC_SETTINGS = {
    "DEVICE_IP": env("BIOMETRIC_DEVICE_IP", default="192.168.1.100"),
    "DEVICE_PORT": env.int("BIOMETRIC_DEVICE_PORT", default=4370),
    "SYNC_INTERVAL_MINUTES": env.int("BIOMETRIC_SYNC_INTERVAL_MINUTES", default=5),
}

# ─── Push Notifications (Firebase Cloud Messaging HTTP v1) ────────────────────
# Leave FCM_CREDENTIALS_FILE empty to disable push (in-app notifications still work).
FCM_SETTINGS = {
    "CREDENTIALS_FILE": env("FCM_CREDENTIALS_FILE", default=""),
    "PROJECT_ID": env("FCM_PROJECT_ID", default=""),
}

# ─── Business Rules ───────────────────────────────────────────────────────────
CURRENCY = env("HR_CURRENCY", default="EGP")
COMPANY_DISPLAY_NAME = env("HR_COMPANY_NAME", default="Collex HR")
# Arabic-capable TTF fonts for PDFs (see apps/core/documents.py); empty = auto-detect
PDF_FONT_REGULAR = env("PDF_FONT_REGULAR", default="")
PDF_FONT_BOLD = env("PDF_FONT_BOLD", default="")

# Python weekday numbers (Mon=0 … Sun=6). Default Egyptian weekend: Friday + Saturday.
# A Shift can override this with its own weekend_days.
DEFAULT_WEEKEND_DAYS = [4, 5]

MOBILE_ATTENDANCE = {
    # Reject GPS fixes less accurate than this (metres).
    "MAX_ACCURACY_METERS": env.int("MOBILE_MAX_ACCURACY_METERS", default=100),
    # Each employee may punch only from approved devices.
    "REQUIRE_DEVICE_BINDING": env.bool("MOBILE_REQUIRE_DEVICE_BINDING", default=True),
    # A phone is bound with the code HR gives (apps.accounts.services.device_code) or approved by HR;
    # True approves an employee's first phone without a code (the old behaviour).
    "AUTO_APPROVE_FIRST_DEVICE": env.bool("MOBILE_AUTO_APPROVE_FIRST_DEVICE", default=False),
    # Require a selfie photo with every punch.
    "REQUIRE_SELFIE": env.bool("MOBILE_REQUIRE_SELFIE", default=False),
    # Ignore a repeated punch of the same type within this many seconds (double tap).
    "DUPLICATE_PUNCH_SECONDS": 60,
}

# phone binding codes (HR → employee); see apps.accounts.services.device_code
DEVICE_CODE = {
    "LENGTH": 6,
    "MAX_ATTEMPTS": 5,
}

PASSWORD_RESET_OTP = {
    "LENGTH": 6,
    "TTL_MINUTES": 10,
    "MAX_ATTEMPTS": 5,
}

# Mobile clients older than this are asked to update (returned by /api/v1/health/).
MIN_MOBILE_APP_VERSION = env("MIN_MOBILE_APP_VERSION", default="1.0.0")

# Set True only for demos without a physical device: generates fake punches.
BIOMETRIC_SIMULATE = env.bool("BIOMETRIC_SIMULATE", default=False)

REQUEST_POLICIES = {
    # Permissions (أذونات)
    "PERMISSION_MAX_PER_MONTH": env.int("PERMISSION_MAX_PER_MONTH", default=3),
    "PERMISSION_MAX_MINUTES_PER_MONTH": env.int("PERMISSION_MAX_MINUTES_PER_MONTH", default=240),
    "PERMISSION_MAX_MINUTES_EACH": env.int("PERMISSION_MAX_MINUTES_EACH", default=180),
    # Salary advances (سلف)
    "ADVANCE_MAX_SALARY_MULTIPLE": env.float("ADVANCE_MAX_SALARY_MULTIPLE", default=1.0),
    "ADVANCE_MAX_INSTALLMENTS": env.int("ADVANCE_MAX_INSTALLMENTS", default=12),
    # Attendance corrections can be requested up to N days back
    "CORRECTION_MAX_DAYS_BACK": env.int("CORRECTION_MAX_DAYS_BACK", default=7),
}

# How many days before expiry HR is warned about employee documents.
DOCUMENT_EXPIRY_WARNING_DAYS = 30
ATTENDANCE_RULES = {
    "WORK_START_TIME": "09:00",
    "WORK_END_TIME": "17:00",
    "LATE_THRESHOLD_MINUTES": 15,  # Grace period before marking late
    "EARLY_EXIT_THRESHOLD_MINUTES": 15,
    "BREAK_DURATION_MINUTES": 60,
    "MIN_WORK_HOURS": 8,
    "OVERTIME_MULTIPLIER": 1.5,
}
