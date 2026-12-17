import os
import tempfile
from datetime import timedelta
from dotenv import load_dotenv

basedir = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(basedir, ".env"))

IS_VERCEL = os.environ.get("VERCEL") == "1" or bool(os.environ.get("VERCEL_ENV"))


def normalize_database_url(url: str | None) -> str | None:
    """Normalize PostgreSQL URLs to use the psycopg (v3) SQLAlchemy dialect."""
    if not url:
        return None
    url = url.strip()
    if not url:
        return None
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")

    SQLALCHEMY_DATABASE_URI = normalize_database_url(
        os.environ.get("DATABASE_URL")
    ) or ("sqlite:///" + os.path.join(basedir, "instance", "campussync.db"))

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = (
        {"pool_pre_ping": True, "pool_recycle": 300}
        if SQLALCHEMY_DATABASE_URI.startswith("postgresql")
        else {}
    )

    # Session & Cookie Security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = (
        os.environ.get("SESSION_COOKIE_SECURE", "false").lower() == "true"
    )
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)

    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600

    # Uploads
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB max upload

    UPLOAD_FOLDER = (
        os.path.join(tempfile.gettempdir(), "campussync_uploads")
        if IS_VERCEL
        else os.path.join(basedir, "app", "static", "uploads")
    )

    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

    # Admin Seed Credentials (used only in development seeding)
    ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@campussync.edu")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")


class DevelopmentConfig(Config):
    DEBUG = True
    SECRET_KEY = os.environ.get("SECRET_KEY") or "dev-only-campussync-secret-key"
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD") or "Admin@CampusSync2026"


class ProductionConfig(Config):
    DEBUG = False
    TESTING = False

    SQLALCHEMY_DATABASE_URI = normalize_database_url(os.environ.get("DATABASE_URL"))
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True, "pool_recycle": 300}

    SESSION_COOKIE_SECURE = (
        os.environ.get("SESSION_COOKIE_SECURE", "true").lower() == "true"
    )

    @classmethod
    def validate(cls):
        secret = os.environ.get("SECRET_KEY", "").strip()
        if (
            not secret
            or secret == "change-this-to-a-secure-random-key"
            or secret == "replace-with-a-64-char-random-hex-string"
            or len(secret) < 16
        ):
            raise RuntimeError(
                "Production configuration error: SECRET_KEY "
                "environment variable must be set to a strong "
                "random value (at least 16 characters)."
            )

        db_url = normalize_database_url(os.environ.get("DATABASE_URL"))
        if not db_url or db_url.startswith("sqlite:"):
            raise RuntimeError(
                "Production configuration error: DATABASE_URL "
                "environment variable must be set to a Neon PostgreSQL connection string."
            )
        cls.SQLALCHEMY_DATABASE_URI = db_url
        cls.SECRET_KEY = secret


class TestingConfig(Config):
    TESTING = True
    DEBUG = False
    SECRET_KEY = "test-secret-key-for-pytest"
    ADMIN_PASSWORD = "TestAdmin@Password123"

    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {}
    WTF_CSRF_ENABLED = False
    SERVER_NAME = "localhost"

    UPLOAD_FOLDER = os.path.join(tempfile.gettempdir(), "campussync_pytest_uploads")


config_by_name = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
    "default": DevelopmentConfig,
}
