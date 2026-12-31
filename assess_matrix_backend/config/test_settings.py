"""Fast synthetic tests only. Production entry points use config.settings."""
import os

os.environ["PYTHON_DOTENV_DISABLED"] = "1"
os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-secret-" + "synthetic" * 6)
os.environ.setdefault("DATABASE_ENGINE", "django.db.backends.sqlite3")
os.environ.setdefault("DATABASE_NAME", ":memory:")

from .settings import *  # noqa: E402,F403

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
