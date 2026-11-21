"""
Development-specific settings.

Extends base settings with debug tools and relaxed security.
"""

from .base import *  # noqa: F401, F403

DEBUG = True

# Add debug toolbar in development
INSTALLED_APPS += [  # noqa: F405
    # "debug_toolbar",  # Uncomment when django-debug-toolbar is installed
]

# MIDDLEWARE.insert(0, "debug_toolbar.middleware.DebugToolbarMiddleware")  # Uncomment

INTERNAL_IPS = ["127.0.0.1"]

# Host used by the Django/DRF test client
ALLOWED_HOSTS += ["testserver"]  # noqa: F405

# The mobile app on phones in the same Wi-Fi reaches this machine by its LAN
# address (e.g. http://192.168.1.10:8055): allow this machine's own IPv4s.
def _lan_ips():
    import socket

    try:
        return {ip for *_, (ip, *_) in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)}
    except OSError:
        return set()


ALLOWED_HOSTS += sorted(_lan_ips() - set(ALLOWED_HOSTS))  # noqa: F405

# Allow browsable API in development
REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"] = [  # noqa: F405
    "rest_framework.renderers.JSONRenderer",
    "rest_framework.renderers.BrowsableAPIRenderer",
]

# Use console email backend in development
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# Relaxed throttle rates for development
REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {  # noqa: F405
    "anon": "1000/minute",
    "user": "5000/minute",
    "login": "1000/minute",
    "otp": "1000/minute",
    "punch": "1000/minute",
}

# Logging
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "[{asctime}] {levelname} {name} {module} {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "INFO",
    },
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "apps": {
            "handlers": ["console"],
            "level": "DEBUG",
            "propagate": False,
        },
        "celery": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
    },
}
