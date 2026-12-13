from .base import *  # noqa: F403

if DEBUG:  # noqa: F405
    raise RuntimeError("Production cannot run with DEBUG enabled")
if not ALLOWED_HOSTS:  # noqa: F405
    raise RuntimeError("DJANGO_ALLOWED_HOSTS must be set in production")
if not COOKIE_SECURE:  # noqa: F405
    raise RuntimeError("Production requires secure cookies")

SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
