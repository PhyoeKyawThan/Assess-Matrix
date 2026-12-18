import os

from celery import Celery  # type: ignore[import-untyped]

from config.environment import load_environment

environment = load_environment()
os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "config.settings.development" if environment == "development" else "config.settings.production",
)
app = Celery("assess_matrix")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
