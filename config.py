import os
import tempfile
from datetime import timedelta
from dotenv import load_dotenv

basedir = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(basedir, ".env"))


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")

    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL") or (
        "sqlite:///" + os.path.join(basedir, "instance", "campussync.db")
    )

    SQLALCHEMY_TRACK_MODIFICATIONS = False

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
        if os.environ.get("VERCEL") == "1"
        else os.path.join(basedir, "app", "static", "uploads")
    )

    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

    # Admin Seed Credentials
    ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@campussync.edu")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")


class DevelopmentConfig(Config):
    DEBUG = True
    SECRET_KEY = os.environ.get("SECRET_KEY") or "dev-only-campussync-secret-key"
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD") or "Admin@CampusSync2026"


class ProductionConfig(Config):
    DEBUG = False
    TESTING = False

    SESSION_COOKIE_SECURE = (
        os.environ.get("SESSION_COOKIE_SECURE", "true").lower() == "true"
    )

    @staticmethod
    def validate():
        secret = os.environ.get("SECRET_KEY", "").strip()

        if (
            not secret
            or secret == "change-this-to-a-secure-random-key"
            or len(secret) < 16
        ):
            raise RuntimeError(
                "Production configuration error: SECRET_KEY "
                "environment variable must be set to a strong "
                "random value (at least 16 characters)."
            )

        admin_pw = os.environ.get("ADMIN_PASSWORD", "").strip()

        if not admin_pw or len(admin_pw) < 8:
            raise RuntimeError(
                "Production configuration error: ADMIN_PASSWORD "
                "environment variable must be set (at least 8 characters)."
            )


class TestingConfig(Config):
    TESTING = True
    DEBUG = False
    SECRET_KEY = "test-secret-key-for-pytest"
    ADMIN_PASSWORD = "TestAdmin@Password123"

    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
    SERVER_NAME = "localhost"

    UPLOAD_FOLDER = os.path.join(tempfile.gettempdir(), "campussync_pytest_uploads")


config_by_name = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
    "default": DevelopmentConfig,
}
