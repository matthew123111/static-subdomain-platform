import os
from datetime import timedelta


def env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def parse_extensions(raw: str) -> set[str]:
    return {
        item.strip().lower()
        for item in raw.split(",")
        if item.strip()
    }


DEFAULT_ALLOWED_EXTENSIONS = (
    ".html,.htm,.css,.js,.mjs,.json,.txt,.xml,.svg,.png,.jpg,.jpeg,.gif,"
    ".webp,.avif,.ico,.bmp,.woff,.woff2,.ttf,.otf,.eot,.webmanifest,.pdf,"
    ".mp4,.webm,.ogg,.mp3,.wav,.m4a,.aac,.zip"
)


class Config:
    APP_NAME = os.getenv("APP_NAME", "Static Subdomain Platform")
    BASE_DOMAIN = os.getenv("BASE_DOMAIN", "example.com").strip().lower()
    SITES_DOMAIN = os.getenv("SITES_DOMAIN", f"pages.{BASE_DOMAIN}").strip().lower()
    PANEL_DOMAIN = os.getenv("PANEL_DOMAIN", f"manage.{BASE_DOMAIN}").strip().lower()

    REQUIRE_APPROVAL = env_bool("REQUIRE_APPROVAL", True)
    MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "25"))
    MAX_TOTAL_MB_PER_USER = int(os.getenv("MAX_TOTAL_MB_PER_USER", "100"))
    MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
    MAX_TOTAL_BYTES_PER_USER = MAX_TOTAL_MB_PER_USER * 1024 * 1024

    SECRET_KEY = os.getenv("SECRET_KEY", "change-me")
    ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@example.com")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "change-me")

    SQLITE_PATH = os.getenv("SQLITE_PATH", "/data/platform.sqlite")
    STORAGE_ROOT = os.getenv("STORAGE_ROOT", "/storage")
    DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{SQLITE_PATH}"

    ALLOWED_EXTENSIONS = parse_extensions(os.getenv("ALLOWED_EXTENSIONS", DEFAULT_ALLOWED_EXTENSIONS))

    TRUST_PROXY = env_bool("TRUST_PROXY", True)
    ENABLE_CLOUDFLARE_MODE = env_bool("ENABLE_CLOUDFLARE_MODE", False)
    ENABLE_GENERIC_DNS_MODE = env_bool("ENABLE_GENERIC_DNS_MODE", True)
    TLS_MODE = os.getenv("TLS_MODE", "internal").strip().lower()

    FLASK_ENV = os.getenv("FLASK_ENV", "production")
    SESSION_COOKIE_NAME = "ssp_session"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = env_bool(
        "SESSION_COOKIE_SECURE",
        FLASK_ENV != "development" and TLS_MODE != "http",
    )
    PERMANENT_SESSION_LIFETIME = timedelta(hours=12)
    MAX_CONTENT_LENGTH = MAX_UPLOAD_BYTES

    MIN_SLUG_LENGTH = 3
    MAX_SLUG_LENGTH = 30
    RESERVED_SLUGS = {
        "www",
        "admin",
        "api",
        "mail",
        "ftp",
        "ssh",
        "ns1",
        "ns2",
        "dashboard",
        "panel",
        "manage",
    }

    LOGIN_RATE_LIMIT = 10
    SIGNUP_RATE_LIMIT = 5
    RATE_LIMIT_WINDOW_SECONDS = 15 * 60

    PANEL_CSP = (
        "default-src 'self'; "
        "style-src 'self'; "
        "script-src 'self'; "
        "img-src 'self' data:; "
        "font-src 'self'; "
        "object-src 'none'; "
        "base-uri 'self'; "
        "frame-ancestors 'none'; "
        "form-action 'self'"
    )
