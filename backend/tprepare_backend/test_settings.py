"""Isolated settings for automated tests; never used to run the app."""
import os

os.environ.update(
    DJANGO_DEBUG="true",
    DJANGO_SECRET_KEY="tprepare-test-key-not-for-production",
    MONGO_URI="mongodb://127.0.0.1:27017/?connect=false",
    MONGO_DB_NAME="tprepare_test_unused",
    OPENAI_API_KEY="",
    GOOGLE_OAUTH_CLIENT_ID="test-only",
    GOOGLE_OAUTH_CLIENT_SECRET="test-only",
    MAX_UPLOAD_SIZE="10485760",
    FRONTEND_URL="http://localhost:5173",
    FRONTEND_ORIGINS="http://localhost:5173",
    SECURE_SSL_REDIRECT="false",
)

from .settings import *  # noqa: E402,F403

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
ALLOWED_HOSTS = ["testserver"]
