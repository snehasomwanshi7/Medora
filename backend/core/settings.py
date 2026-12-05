"""
Django settings for Medora — Doctor Appointment & Discovery Platform.

Maintains strict API, authentication, PostgreSQL schema, security headers, CORS,
and OpenAPI parity across the platform.
"""

import logging
import os
from pathlib import Path
import environ

from core.logging_config import setup_logging

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DEBUG=(bool, False),
    ENVIRONMENT=(str, "dev"),
    ALLOWED_HOSTS=(list, ["*"]),
    CORS_ORIGINS=(str, "http://localhost:3000"),
    JWT_SECRET=(str, "docfinder_jwt_secret_key_change_in_production_2026"),
    JWT_ALGORITHM=(str, "HS256"),
    JWT_EXPIRY_MINUTES=(int, 480),
    FRONTEND_URL=(str, ""),
    FRONTEND_BASE_URL=(str, "http://localhost:3000"),
    LOG_LEVEL=(str, "info"),
    SMTP_HOST=(str, ""),
    SMTP_PORT=(int, 465),
    SMTP_USERNAME=(str, ""),
    SMTP_PASSWORD=(str, ""),
    SMTP_FROM_EMAIL=(str, "noreply@medora.app"),
    SMTP_FROM_NAME=(str, "Medora"),
    TWILIO_ACCOUNT_SID=(str, ""),
    TWILIO_AUTH_TOKEN=(str, ""),
    TWILIO_PHONE_NUMBER=(str, ""),
    TWILIO_WHATSAPP_FROM=(str, ""),
    WHATSAPP_API_URL=(str, "https://graph.facebook.com/v19.0"),
    WHATSAPP_API_TOKEN=(str, ""),
    WHATSAPP_PHONE_NUMBER_ID=(str, ""),
    WHATSAPP_TEMPLATE_BOOKING=(str, "medora_appointment_confirmed"),
    WHATSAPP_TEMPLATE_RESCHEDULE=(str, "medora_appointment_rescheduled"),
    AI_NOTIFICATIONS_ENABLED=(bool, False),
    AI_PROVIDER=(str, "gemini"),
    AI_MODEL=(str, "gemini-2.0-flash"),
    AI_API_KEY=(str, ""),
    AI_PROVIDER_API_KEY=(str, ""),
    REDIS_URL=(str, ""),
    OTP_EXPIRY_SECONDS=(int, 300),
    DB_POOL_MIN=(int, 5),
    DB_POOL_MAX=(int, 20),
)

# Load .env file if present in backend directory or repo root
for candidate in (BASE_DIR / ".env", BASE_DIR.parent / ".env"):
    if candidate.exists():
        environ.Env.read_env(str(candidate))
        break

ENVIRONMENT = env("ENVIRONMENT")
IS_DEV = ENVIRONMENT.lower() in ("dev", "development", "local", "test")

JWT_SECRET = env("JWT_SECRET")
JWT_ALGORITHM = env("JWT_ALGORITHM")
JWT_EXPIRY_MINUTES = env.int("JWT_EXPIRY_MINUTES")
FRONTEND_URL = (env("FRONTEND_URL") or env("FRONTEND_BASE_URL")).rstrip("/")
FRONTEND_BASE_URL = FRONTEND_URL

SMTP_HOST = env("SMTP_HOST")
SMTP_PORT = env.int("SMTP_PORT")
SMTP_USERNAME = env("SMTP_USERNAME")
SMTP_PASSWORD = env("SMTP_PASSWORD")
SMTP_FROM_EMAIL = env("SMTP_FROM_EMAIL")
SMTP_FROM_NAME = env("SMTP_FROM_NAME")

TWILIO_ACCOUNT_SID = env("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = env("TWILIO_AUTH_TOKEN")
TWILIO_PHONE_NUMBER = env("TWILIO_PHONE_NUMBER")
TWILIO_WHATSAPP_FROM = env("TWILIO_WHATSAPP_FROM")

WHATSAPP_API_URL = env("WHATSAPP_API_URL").rstrip("/")
WHATSAPP_API_TOKEN = env("WHATSAPP_API_TOKEN")
WHATSAPP_PHONE_NUMBER_ID = env("WHATSAPP_PHONE_NUMBER_ID")
WHATSAPP_TEMPLATE_BOOKING = env("WHATSAPP_TEMPLATE_BOOKING")
WHATSAPP_TEMPLATE_RESCHEDULE = env("WHATSAPP_TEMPLATE_RESCHEDULE")

AI_NOTIFICATIONS_ENABLED = env.bool("AI_NOTIFICATIONS_ENABLED")
AI_PROVIDER = env("AI_PROVIDER")
AI_MODEL = env("AI_MODEL")
AI_API_KEY = env("AI_API_KEY") or env("AI_PROVIDER_API_KEY")
AI_PROVIDER_API_KEY = AI_API_KEY

REDIS_URL = env("REDIS_URL")
OTP_EXPIRY_SECONDS = env.int("OTP_EXPIRY_SECONDS")

SECRET_KEY = env("DJANGO_SECRET_KEY", default=JWT_SECRET)
DEBUG = env.bool("DEBUG", default=False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["*"])

# Critical for FastAPI route parity: disable Django's automatic trailing-slash redirects
APPEND_SLASH = False

# Application definition
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "corsheaders",
    "rest_framework",
    "drf_spectacular",
    "accounts",
    "doctors",
    "appointments",
    "compliance",
    "notifications",
]

MIDDLEWARE = [
    "core.middleware.RequestResponseLoggingMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "core.middleware.SecurityHeadersMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "core.middleware.MaxBodySizeMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "core.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
            ],
        },
    },
]

WSGI_APPLICATION = "core.wsgi.application"
ASGI_APPLICATION = "core.asgi.application"

# Database (PostgreSQL via psycopg3)
DATABASE_URL = env(
    "DATABASE_URL",
    default="postgresql://medoraplatform:dev_secret_123@localhost:5432/medora_platform",
)
DATABASES = {
    "default": env.db("DATABASE_URL", default=DATABASE_URL),
}
DATABASES["default"]["ENGINE"] = "django.db.backends.postgresql"
DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True

# Password hashers — RawBCryptPasswordHasher preserves direct $2b$ hashes from FastAPI/PostgreSQL
PASSWORD_HASHERS = [
    "accounts.hashers.RawBCryptPasswordHasher",
    "django.contrib.auth.hashers.BCryptPasswordHasher",
    "django.contrib.auth.hashers.BCryptSHA256PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]

AUTHENTICATION_BACKENDS = [
    "accounts.authentication.EmailBcryptBackend",
]

# Cache (Redis if configured, thread-safe in-memory fallback otherwise)
if REDIS_URL:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "docfinder-cache",
        }
    }

# Internationalization & Timezone
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
# Existing PostgreSQL columns use TIMESTAMP WITHOUT TIME ZONE (naive timestamps)
USE_TZ = False

# Static & Media (Uploaded approval docs)
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}

MEDIA_URL = "/uploads/"
MEDIA_ROOT = BASE_DIR / "uploads"
os.makedirs(MEDIA_ROOT / "approval_docs", exist_ok=True)

DEFAULT_AUTO_FIELD = "django.db.models.AutoField"

# CORS Configuration
_raw_cors = env("CORS_ORIGINS")
if _raw_cors.strip() == "*":
    CORS_ALLOW_ALL_ORIGINS = True
else:
    CORS_ALLOW_ALL_ORIGINS = False
    _origins = [o.strip() for o in _raw_cors.split(",") if o.strip()]
    for _default_origin in ("http://localhost:3000", "http://127.0.0.1:3000"):
        if IS_DEV and _default_origin not in _origins:
            _origins.append(_default_origin)
    CORS_ALLOWED_ORIGINS = _origins
    if IS_DEV:
        # Allow local LAN IP access (e.g., http://192.168.x.x:3000) during local testing
        CORS_ALLOWED_ORIGIN_REGEXES = [
            r"^http://(localhost|127\.0\.0\.1|192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})(:\d+)?$",
        ]

CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
CORS_ALLOW_HEADERS = [
    "Authorization",
    "Content-Type",
    "Accept",
    "Origin",
    "X-Requested-With",
]

# Django REST Framework
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "accounts.authentication.PyJWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.AllowAny",
    ),
    "DEFAULT_THROTTLE_CLASSES": (
        "accounts.throttles.GeneralRateThrottle",
    ),
    "DEFAULT_THROTTLE_RATES": {
        "login": "5/min",
        "register": "5/min",
        "otp": "5/min",
        "doctor_search": "60/min",
        "general": "200/min",
    },
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "core.exceptions.custom_exception_handler",
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_RENDERER_CLASSES": (
        "rest_framework.renderers.JSONRenderer",
    ),
}

# drf-spectacular (OpenAPI 3.0 + Swagger UI / ReDoc)
SPECTACULAR_SETTINGS = {
    "TITLE": "Medora — Doctor Appointment & Discovery Platform API",
    "DESCRIPTION": (
        "Production-grade REST API powering the Medora platform.\n\n"
        "### Features\n"
        "- **Doctor Discovery** — Full-text search with fee, rating, experience filters & medical synonym expansion\n"
        "- **Auto-Confirmed Instant & Standard Booking** — Real-time availability with atomic conflict detection & travel-time validation\n"
        "- **Multi-Channel Notifications** — AI-enhanced Email (with RFC 5545 .ics calendar invites) & opt-in WhatsApp notifications\n"
        "- **RBAC & GDPR Art. 9** — Role-based access control, IDOR prevention, audit logging & anonymization\n"
        "- **JWT Authentication** — Stateless, scalable auth via Bearer tokens\n\n"
        "### Authentication\n"
        "Click the **Authorize** button above and paste a JWT token obtained from "
        "`POST /api/auth/login` to test protected endpoints."
    ),
    "VERSION": "3.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "PERSIST_AUTH": True,
    "COMPONENT_SPLIT_REQUEST": True,
    "SWAGGER_UI_DIST": "https://unpkg.com/swagger-ui-dist@5.17.14",
    "REDOC_DIST": "https://cdn.jsdelivr.net/npm/redoc@next",
    "SWAGGER_UI_SETTINGS": {
        "deepLinking": True,
        "persistAuthorization": True,
        "displayRequestDuration": True,
    },
    "POSTPROCESSING_HOOKS": [
        "drf_spectacular.hooks.postprocess_schema_enums",
        "core.schema.strip_trailing_slashes_hook",
    ],
    "ENUM_ADD_EXPLICIT_BLANK_NULL_CHOICE": False,
    "TAGS": [
        {
            "name": "Authentication",
            "description": "User registration, login, OTP verification, password reset, social auth, and profile management.",
        },
        {
            "name": "Patients",
            "description": "Patient appointments, instant booking, cancellation, rescheduling, and GDPR data rights.",
        },
        {
            "name": "Doctors",
            "description": "Doctor discovery search, autocomplete suggestions, dynamic schedules, holidays, reviews, and doctor management.",
        },
        {
            "name": "Admin",
            "description": "Admin-only operations: doctor approvals, user CRUD, analytics reports, and advertisement management.",
        },
        {
            "name": "AI Assistant",
            "description": "AI-powered symptom description expansion and clinical formatting.",
        },
        {
            "name": "Platform Statistics",
            "description": "Lightweight public statistics endpoints for frontend trust signals.",
        },
        {
            "name": "Health",
            "description": "Liveness and readiness probe endpoints for Kubernetes.",
        },
    ],
}

# Initialize structured JSON logging
_log_level_name = env("LOG_LEVEL").upper()
_log_level = getattr(logging, _log_level_name, logging.INFO)
setup_logging(_log_level)
