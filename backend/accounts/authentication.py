from typing import cast

from django.conf import settings
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import SAFE_METHODS
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed

from .models import User


class CookieOrBearerJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):  # type: ignore[no-untyped-def]
        header = self.get_header(request)
        if header is not None:
            return super().authenticate(request)
        raw_token = request.COOKIES.get(settings.ACCESS_COOKIE_NAME)
        if not raw_token:
            return None
        if request.method not in SAFE_METHODS:
            SessionAuthentication().enforce_csrf(request)
        validated = self.get_validated_token(raw_token)
        return self.get_user(validated), validated

    def get_user(self, validated_token):  # type: ignore[no-untyped-def]
        user = cast(User, super().get_user(validated_token))
        if validated_token.get("token_version") != user.token_version:
            raise AuthenticationFailed("Session is no longer valid.")
        return user
