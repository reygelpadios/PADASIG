from pathlib import Path
from decouple import Csv, config
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = config("SECRET_KEY")
DEBUG = config("DEBUG", default=False, cast=bool)
RAILWAY_PUBLIC_DOMAIN = config("RAILWAY_PUBLIC_DOMAIN", default="").strip()
RAILWAY_ENVIRONMENT_NAME = config("RAILWAY_ENVIRONMENT_NAME", default="").strip()
# Railway terminates public HTTP traffic at its edge and supplies X-Real-IP.
# Trust that header only when the app is explicitly running behind Railway;
# local or differently hosted deployments continue to use REMOTE_ADDR.
TRUST_RAILWAY_PROXY_HEADERS = config(
    "TRUST_RAILWAY_PROXY_HEADERS",
    default=bool(RAILWAY_ENVIRONMENT_NAME and RAILWAY_PUBLIC_DOMAIN),
    cast=bool,
)
ALLOWED_HOSTS = list(config("ALLOWED_HOSTS", default="127.0.0.1,localhost", cast=Csv()))
if RAILWAY_PUBLIC_DOMAIN and RAILWAY_PUBLIC_DOMAIN not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(RAILWAY_PUBLIC_DOMAIN)
INSTALLED_APPS = [
    "config.apps.PadasigAdminConfig", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "accounts", "benefits", "announcements", "osca",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "accounts.middleware.SeniorSessionMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [], "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
        "accounts.context_processors.senior_auth_context",
    ]},
}]
WSGI_APPLICATION = "config.wsgi.application"
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql",
    # Explicit DB_* values retain local compatibility. Railway's managed
    # PostgreSQL PG* variables are accepted as safe fallbacks.
    "NAME": config("DB_NAME", default=config("PGDATABASE", default="padasig_dev")),
    "USER": config("DB_USER", default=config("PGUSER", default="macbookpro")),
    "PASSWORD": config("DB_PASSWORD", default=config("PGPASSWORD", default="")),
    "HOST": config("DB_HOST", default=config("PGHOST", default="127.0.0.1")),
    "PORT": config("DB_PORT", default=config("PGPORT", default="5432")),
    "CONN_MAX_AGE": config("DB_CONN_MAX_AGE", default=0 if DEBUG else 60, cast=int),
    "CONN_HEALTH_CHECKS": True,
}}
AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = [
    "accounts.backends.SeniorIDBackend",
    "accounts.backends.StaffUsernameBackend",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
SENIOR_ID_PATTERN = r"^\d{5}$"
OSCA_HELP_DESK_PHONE = "8-6431-1111"
OSCA_HELP_DESK_EXT = "1152"
OSCA_HELP_DESK_TEL = "+6386431111"
HELP_DESK_NUMBER = f"{OSCA_HELP_DESK_PHONE} loc. {OSCA_HELP_DESK_EXT}"
INITIAL_SENIOR_PASSWORD = config("INITIAL_SENIOR_PASSWORD", default="")
DEMO_PASSWORD = config("DEMO_PASSWORD", default="ChangeMe123!")
# SMS delivery is opt-in. Credentials are read only by the backend and are
# deliberately unused while SMS_ENABLED is false.
SMS_PROVIDER = config("SMS_PROVIDER", default="textbee")
SMS_ENABLED = config("SMS_ENABLED", default=False, cast=bool)
TEXTBEE_API_KEY = config("TEXTBEE_API_KEY", default="")
TEXTBEE_DEVICE_ID = config("TEXTBEE_DEVICE_ID", default="")
TEXTBEE_BASE_URL = config(
    "TEXTBEE_BASE_URL", default="https://api.textbee.dev/api/v1"
).rstrip("/")
SMS_REQUEST_TIMEOUT_SECONDS = config(
    "SMS_REQUEST_TIMEOUT_SECONDS", default=10, cast=int
)
# Gemini classifies sanitized questions only. All factual responses remain local.
GEMINI_ENABLED = config("GEMINI_ENABLED", default=False, cast=bool)
GEMINI_API_KEY = config("GEMINI_API_KEY", default="")
GEMINI_MODEL = config("GEMINI_MODEL", default="") or "gemini-3.1-flash-lite"
GEMINI_TIMEOUT_SECONDS = config("GEMINI_TIMEOUT_SECONDS", default=10, cast=int)
GEMINI_ACCOUNT_REQUESTS_PER_HOUR = config(
    "GEMINI_ACCOUNT_REQUESTS_PER_HOUR", default=20, cast=int
)
GEMINI_APPLICATION_REQUESTS_PER_HOUR = config(
    "GEMINI_APPLICATION_REQUESTS_PER_HOUR", default=200, cast=int
)
CHATBOT_ACCOUNT_REQUESTS_PER_HOUR = config(
    "CHATBOT_ACCOUNT_REQUESTS_PER_HOUR", default=120, cast=int
)
LANGUAGE_CODE = "en"
LANGUAGES = [("en", "English"), ("fil", "Filipino")]
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = "Asia/Manila"
USE_I18N = True
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": (
            "django.contrib.staticfiles.storage.StaticFilesStorage"
            if DEBUG
            else "whitenoise.storage.CompressedManifestStaticFilesStorage"
        ),
    },
}
# Beneficiary PDFs must not be served as public media, even in development.
_configured_media_root = config("MEDIA_ROOT", default="").strip()
MEDIA_ROOT = Path(_configured_media_root) if _configured_media_root else BASE_DIR / "private_media"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
LOGIN_URL = "/login/"
SENIOR_IDLE_SECONDS = 600
LOGIN_FAILURE_LIMIT = 5
LOGIN_LOCK_SECONDS = 900
DASHBOARD_LATEST_COUNT = 1
PADASIG_PUBLIC_BASE_URL = config(
    "PADASIG_PUBLIC_BASE_URL",
    default=(
        f"https://{RAILWAY_PUBLIC_DOMAIN}"
        if RAILWAY_PUBLIC_DOMAIN
        else "http://127.0.0.1:8002"
    ),
).rstrip("/")
EMAIL_PROVIDER = config("EMAIL_PROVIDER", default="disabled").strip().lower()
if EMAIL_PROVIDER not in {"disabled", "smtp", "brevo"}:
    raise ImproperlyConfigured(
        "EMAIL_PROVIDER must be one of: disabled, smtp, brevo."
    )

# EMAIL_PROVIDER is the only runtime provider switch. Non-SMTP providers use
# Django's dummy backend so an unrelated send_mail() call cannot bypass the
# explicitly selected delivery path.
EMAIL_BACKEND = (
    "django.core.mail.backends.smtp.EmailBackend"
    if EMAIL_PROVIDER == "smtp"
    else "django.core.mail.backends.dummy.EmailBackend"
)
EMAIL_HOST = config("EMAIL_HOST", default="")
EMAIL_PORT = config("EMAIL_PORT", default=587, cast=int)
EMAIL_HOST_USER = config("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = config("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = config("EMAIL_USE_TLS", default=True, cast=bool)
DEFAULT_FROM_EMAIL = config("DEFAULT_FROM_EMAIL", default="PADASIG <no-reply@localhost>")
BREVO_API_KEY = config("BREVO_API_KEY", default="")
BREVO_API_URL = config(
    "BREVO_API_URL", default="https://api.brevo.com/v3/smtp/email"
).strip()
BREVO_SENDER_EMAIL = config("BREVO_SENDER_EMAIL", default="").strip()
BREVO_SENDER_NAME = config("BREVO_SENDER_NAME", default="PADASIG").strip()
BREVO_TIMEOUT_SECONDS = config("BREVO_TIMEOUT_SECONDS", default=10, cast=int)
BREVO_DAILY_SEND_LIMIT = config("BREVO_DAILY_SEND_LIMIT", default=300, cast=int)
if EMAIL_PROVIDER == "brevo":
    if not BREVO_API_KEY or not BREVO_SENDER_EMAIL:
        raise ImproperlyConfigured(
            "BREVO_API_KEY and BREVO_SENDER_EMAIL are required when EMAIL_PROVIDER=brevo."
        )
    if not BREVO_API_URL.startswith("https://"):
        raise ImproperlyConfigured("BREVO_API_URL must use HTTPS.")
    if BREVO_TIMEOUT_SECONDS <= 0 or BREVO_DAILY_SEND_LIMIT <= 0:
        raise ImproperlyConfigured(
            "BREVO_TIMEOUT_SECONDS and BREVO_DAILY_SEND_LIMIT must be positive."
        )
PASSWORD_RESET_TIMEOUT = config("ACCOUNT_ACTIVATION_TIMEOUT_SECONDS", default=172800, cast=int)
INVITATION_MAX_ATTEMPTS = config("INVITATION_MAX_ATTEMPTS", default=5, cast=int)
INVITATION_RETRY_BASE_SECONDS = config("INVITATION_RETRY_BASE_SECONDS", default=60, cast=int)
INVITATION_RETRY_MAX_SECONDS = config("INVITATION_RETRY_MAX_SECONDS", default=3600, cast=int)
INVITATION_LOCK_TIMEOUT_SECONDS = config("INVITATION_LOCK_TIMEOUT_SECONDS", default=900, cast=int)
BULK_REGISTRATION_MAX_BYTES = config("BULK_REGISTRATION_MAX_BYTES", default=2097152, cast=int)
BULK_REGISTRATION_MAX_ROWS = config("BULK_REGISTRATION_MAX_ROWS", default=1000, cast=int)
BULK_REGISTRATION_DRAFT_TTL_SECONDS = config("BULK_REGISTRATION_DRAFT_TTL_SECONDS", default=7200, cast=int)
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_PROXY_SSL_HEADER = (
        ("HTTP_X_FORWARDED_PROTO", "https")
        if config("TRUST_PROXY_SSL_HEADER", default=True, cast=bool)
        else None
    )
    SECURE_SSL_REDIRECT = config("SECURE_SSL_REDIRECT", default=True, cast=bool)
    # Railway's internal startup probe is plain HTTP. Exempt only this
    # non-sensitive endpoint while keeping HTTPS redirects on every portal
    # and administrator route.
    SECURE_REDIRECT_EXEMPT = [r"^health/$"]
    SECURE_HSTS_SECONDS = config("SECURE_HSTS_SECONDS", default=0, cast=int)
    SECURE_HSTS_INCLUDE_SUBDOMAINS = config(
        "SECURE_HSTS_INCLUDE_SUBDOMAINS", default=False, cast=bool
    )
    SECURE_HSTS_PRELOAD = config("SECURE_HSTS_PRELOAD", default=False, cast=bool)

CSRF_TRUSTED_ORIGINS = tuple(
    origin
    for origin in config("CSRF_TRUSTED_ORIGINS", default="", cast=Csv())
    if origin
)
if RAILWAY_PUBLIC_DOMAIN:
    _railway_origin = f"https://{RAILWAY_PUBLIC_DOMAIN}"
    if _railway_origin not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS += (_railway_origin,)
