import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BASE_DIR.parent
FRONTEND_DIST = REPO_ROOT / "frontend" / "dist"

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY") or secrets.token_hex(48)
DEBUG = os.environ.get(
    "DJANGO_DEBUG",
    "0" if os.environ.get("PORT") or os.environ.get("VERCEL") else "1",
) == "1"


def _host_values(*raw_values: str) -> list[str]:
    hosts: list[str] = []
    for raw in raw_values:
        for part in (raw or "").split(","):
            host = part.strip().replace("https://", "").replace("http://", "").split("/")[0]
            if host and host not in hosts:
                hosts.append(host)
    return hosts


ALLOWED_HOSTS = _host_values(
    "localhost,127.0.0.1,[::1],testserver,.apps.grok.bot,truck-routing.apps.grok.bot,.vercel.app,.grok.bot",
    os.environ.get("DJANGO_ALLOWED_HOSTS", ""),
    os.environ.get("VERCEL_URL", ""),
    os.environ.get("VERCEL_BRANCH_URL", ""),
    os.environ.get("VERCEL_PROJECT_PRODUCTION_URL", ""),
)
# Published requests arrive through Grok Build's reverse proxy, whose Host header
# is the provider address rather than truck-routing.apps.grok.bot.
if not DEBUG or os.environ.get("VERCEL") or os.environ.get("VERCEL_URL"):
    ALLOWED_HOSTS = ["*"]

CSRF_TRUSTED_ORIGINS = [
    "https://*.apps.grok.bot",
    "https://truck-routing.apps.grok.bot",
    "https://*.vercel.app",
    "https://*.grok.bot",
]
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "planner",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [FRONTEND_DIST],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
            ],
        },
    }
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": "/tmp/spotter-routing.sqlite3" if os.environ.get("VERCEL") else BASE_DIR / "db.sqlite3",
    }
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = []
if FRONTEND_DIST.exists():
    STATICFILES_DIRS.append(FRONTEND_DIST)

STORAGES = {
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}

WHITENOISE_INDEX_FILE = True
if FRONTEND_DIST.exists():
    WHITENOISE_ROOT = FRONTEND_DIST

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

CORS_ALLOW_ALL_ORIGINS = DEBUG
CORS_ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("CORS_ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
    ],
    "UNAUTHENTICATED_USER": None,
}

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "spotter-routing",
        "TIMEOUT": 60 * 20,
    }
}

HTTP_USER_AGENT = os.environ.get(
    "HTTP_USER_AGENT",
    "SpotterWeatherAwareTruckRouting/1.0 (assessment; contact: local)",
)
HTTP_TIMEOUT_SECONDS = float(os.environ.get("HTTP_TIMEOUT_SECONDS", "20"))
