"""Application configuration classes for NEXORA."""

from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def _normalize_database_url(raw_url: str | None, fallback_sqlite: Path) -> str:
    """Normalize PostgreSQL URLs for SQLAlchemy + psycopg and provide a safe SQLite fallback."""
    if not raw_url:
        return f"sqlite:///{fallback_sqlite.as_posix()}"
    url = raw_url.strip()
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://") and "+psycopg" not in url:
        url = "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


class BaseConfig:
    """Shared configuration defaults across environments."""

    APP_NAME = "NEXORA"
    APP_TAGLINE = "Your Career. Your Next Chapter."

    SECRET_KEY = os.environ.get("SECRET_KEY", "")
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 43200  # 12 hours, matching PERMANENT_SESSION_LIFETIME

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # Session & cookie security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "false").lower() == "true"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_DURATION = timedelta(days=7)
    PERMANENT_SESSION_LIFETIME = timedelta(hours=12)

    # File upload & generated artifact directories (never inside static/)
    UPLOAD_FOLDER = str(BASE_DIR / "uploads")
    GENERATED_FOLDER = str(BASE_DIR / "generated_documents")
    INSTANCE_FOLDER = str(BASE_DIR / "instance")
    MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", "5"))
    MAX_CONTENT_LENGTH = MAX_UPLOAD_MB * 1024 * 1024
    ALLOWED_RESUME_EXTENSIONS = {"pdf", "docx"}
    ALLOWED_JD_EXTENSIONS = {"pdf", "docx", "txt"}

    # OpenAI AI service settings
    OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "").strip()
    OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"
    OPENAI_TIMEOUT_SECONDS = int(os.environ.get("OPENAI_TIMEOUT_SECONDS", "45"))

    # Rate limiting
    RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_HEADERS_ENABLED = True

    # Password reset token lifetime (seconds)
    PASSWORD_RESET_EXPIRY_SECONDS = 3600


class DevelopmentConfig(BaseConfig):
    """Local development configuration."""

    DEBUG = True
    TESTING = False
    SECRET_KEY = os.environ.get("SECRET_KEY") or "local-dev-ephemeral-key"
    SQLALCHEMY_DATABASE_URI = _normalize_database_url(
        os.environ.get("DATABASE_URL"),
        BASE_DIR / "instance" / "nexora_dev.db",
    )


class TestingConfig(BaseConfig):
    """Automated pytest configuration (in-memory/isolated SQLite, CSRF disabled only where explicitly tested)."""

    DEBUG = False
    TESTING = True
    SECRET_KEY = "pytest-isolated-session-key"
    WTF_CSRF_ENABLED = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    RATELIMIT_ENABLED = False
    OPENAI_API_KEY = ""
    SERVER_NAME = "localhost"


class ProductionConfig(BaseConfig):
    """Hardened production configuration."""

    DEBUG = False
    TESTING = False
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "true").lower() == "true"
    REMEMBER_COOKIE_SECURE = SESSION_COOKIE_SECURE
    SQLALCHEMY_DATABASE_URI = _normalize_database_url(
        os.environ.get("DATABASE_URL"),
        BASE_DIR / "instance" / "nexora_prod.db",
    )

    @classmethod
    def validate(cls) -> None:
        secret = os.environ.get("SECRET_KEY", "")
        if not secret or len(secret) < 16 or secret.startswith("local-dev"):
            raise RuntimeError("SECRET_KEY environment variable must be set to a strong value in production.")


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
