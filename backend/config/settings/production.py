from .base import *  # noqa: F403

if DEBUG:  # noqa: F405
    raise RuntimeError("Production cannot run with DEBUG enabled")
if not ALLOWED_HOSTS or any(host == "*" for host in ALLOWED_HOSTS):  # noqa: F405
    raise RuntimeError("DJANGO_ALLOWED_HOSTS must list explicit production hosts")
if not COOKIE_SECURE:  # noqa: F405
    raise RuntimeError("Production requires secure cookies")

SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
MEDIA_ACCEL_REDIRECT = True
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": env("DJANGO_CACHE_URL", "redis://127.0.0.1:6379/1"),  # noqa: F405
    },
}
