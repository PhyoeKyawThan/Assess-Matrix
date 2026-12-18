import os

from django.core.asgi import get_asgi_application

from config.environment import load_environment

environment = load_environment()
os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "config.settings.development" if environment == "development" else "config.settings.production",
)
application = get_asgi_application()
