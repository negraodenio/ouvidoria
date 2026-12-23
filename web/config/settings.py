"""Configuração do VOX.ia. Valores sensíveis vêm de variáveis de ambiente (ver .env.example)."""

import os
import sys
from pathlib import Path

import dj_database_url
import environ
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, ["localhost", "127.0.0.1"]),
    CSRF_TRUSTED_ORIGINS=(list, []),
    APP_VERSION=(str, "dev"),
)
environ.Env.read_env(BASE_DIR / ".env")

DEBUG = env("DEBUG")
SECRET_KEY = env("SECRET_KEY", default=None)
if not SECRET_KEY:
    if DEBUG or "pytest" in sys.modules:
        SECRET_KEY = "inseguro-apenas-para-desenvolvimento-e-testes"
    else:
        raise ImproperlyConfigured("Defina SECRET_KEY no ambiente (produção nunca usa chave padrão).")
ALLOWED_HOSTS = list(env("ALLOWED_HOSTS"))
CSRF_TRUSTED_ORIGINS = list(env("CSRF_TRUSTED_ORIGINS"))
if os.environ.get("VERCEL"):
    if ".vercel.app" not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(".vercel.app")
    if "https://*.vercel.app" not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append("https://*.vercel.app")
APP_VERSION = env("APP_VERSION")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django_htmx",
    "nucleo",
    "manifestacoes",
    "notificacoes",
    "relatorios",
    "migracao",
    "whatsapp",
    "ia",
    "denuncias",
    "automacao",
    "geointeligencia",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "nucleo.middleware.SegurancaHeadersEAdminMiddleware",
    "nucleo.middleware.OrgaoMiddleware",
    "nucleo.middleware.InatividadeMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django_htmx.middleware.HtmxMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Banco: Postgres local (docker compose) ou Supabase (região São Paulo) via DATABASE_URL.
DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=0 if os.environ.get("VERCEL") else 60,
        conn_health_checks=True,
    )
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
_MANIFEST_ESTATICO = STATIC_ROOT / "staticfiles.json"


def _configurar_storage_padrao() -> dict:
    """Retorna o backend S3/Supabase Storage quando STORAGE_BUCKET_NAME está definido."""
    bucket = env("STORAGE_BUCKET_NAME", default="").strip()
    if bucket:
        return {
            "BACKEND": "storages.backends.s3.S3Storage",
            "OPTIONS": {
                "bucket_name": bucket,
                "endpoint_url": env("STORAGE_ENDPOINT_URL", default=None) or None,
                "region_name": env("STORAGE_REGION_NAME", default="sa-east-1"),
                "access_key": env("STORAGE_ACCESS_KEY_ID", default=None) or None,
                "secret_key": env("STORAGE_SECRET_ACCESS_KEY", default=None) or None,
                "default_acl": None,
                "querystring_auth": True,
                "querystring_expire": 900,
            },
        }
    return {"BACKEND": "django.core.files.storage.FileSystemStorage"}


STORAGES = {
    "default": _configurar_storage_padrao(),
    "staticfiles": {
        "BACKEND": (
            "whitenoise.storage.CompressedManifestStaticFilesStorage"
            if _MANIFEST_ESTATICO.exists() or not os.environ.get("VERCEL")
            else "django.contrib.staticfiles.storage.StaticFilesStorage"
        )
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
ANALITICO_STATEMENT_TIMEOUT_MS = env.int("ANALITICO_STATEMENT_TIMEOUT_MS", default=5000)

# Segurança em produção
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 365
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "same-origin"

# HSTS preload compromete o domínio inteiro; decidir quando houver domínio próprio de produção.
SILENCED_SYSTEM_CHECKS = ["security.W021"]

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
