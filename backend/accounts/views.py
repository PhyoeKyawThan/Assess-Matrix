from typing import Any, Literal, cast

from django.conf import settings
from django.db import transaction
from django.db.models import Q, QuerySet, Value
from django.db.models.functions import Concat
from django.middleware.csrf import rotate_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import generics, status
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import JSONParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User
from .permissions import IsAdministrator
from .serializers import (
    AdminUserSerializer,
    LoginSerializer,
    UserCreateSerializer,
    UserDirectoryFilters,
    UserPatchSerializer,
    UserSerializer,
)
from .tokens import tokens_for_user


def _client_type(request: Request) -> Literal["mobile", "web"]:
    value = request.headers.get("Client-Type")
    if value not in {"mobile", "web"}:
        raise ValidationError({"Client-Type": ["Must be 'mobile' or 'web'."]})
    if value == "web":
        SessionAuthentication().enforce_csrf(request)
    elif any(request.headers.get(name) for name in ("Origin", "Sec-Fetch-Site", "Cookie")):
        raise PermissionDenied("Browser requests must use the web session transport.")
    return cast(Literal["mobile", "web"], value)


def _refresh_credential(request: Request, client_type: str) -> str | None:
    data = request.data
    if not isinstance(data, dict) or set(data) - {"refresh"}:
        raise ValidationError("Expected a JSON object with only a refresh field.")
    if client_type == "web":
        if data:
            raise ValidationError("Web clients use the refresh cookie.")
        return request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
    raw = data.get("refresh")
    if not isinstance(raw, str) or not raw:
        raise ValidationError({"refresh": ["Provide a nonempty refresh token."]})
    return raw


def _set_web_cookies(response: Response, tokens: dict[str, str]) -> None:
    response.set_cookie(
        settings.ACCESS_COOKIE_NAME,
        tokens["access"],
        max_age=600,
        path="/api/",
        secure=settings.COOKIE_SECURE,
        httponly=True,
        samesite="Lax",
    )
    response.set_cookie(
        settings.REFRESH_COOKIE_NAME,
        tokens["refresh"],
        max_age=86400,
        path="/api/v1/auth/",
        secure=settings.COOKIE_SECURE,
        httponly=True,
        samesite="Lax",
    )


class SessionView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    parser_classes = [JSONParser]

    def get_authenticate_header(self, request: Request) -> str:
        return 'Bearer realm="api"'

    def finalize_response(self, request: Request, response: Any, *args: Any, **kwargs: Any) -> Any:
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "no-store"
        return response


class CsrfView(SessionView):

    @method_decorator(ensure_csrf_cookie)
    def get(self, request):  # type: ignore[no-untyped-def]
        return Response(status=status.HTTP_204_NO_CONTENT)


class LoginView(SessionView):
    throttle_scope = "login"
    def post(self, request):  # type: ignore[no-untyped-def]
        client_type = _client_type(request)
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        tokens = tokens_for_user(user)
        if client_type == "mobile":
            return Response(tokens)
        rotate_token(request)
        response = Response({"user": UserSerializer(user).data})
        _set_web_cookies(response, tokens)
        return response


class RefreshView(SessionView):
    throttle_scope = "refresh"
    def post(self, request):  # type: ignore[no-untyped-def]
        client_type = _client_type(request)
        raw = _refresh_credential(request, client_type)
        if not raw:
            raise AuthenticationFailed("Refresh credentials are required.")
        try:
            with transaction.atomic():
                token = RefreshToken(raw)  # type: ignore[arg-type]
                outstanding = OutstandingToken.objects.select_for_update().get(jti=token["jti"])
                if outstanding.user_id is None:
                    raise TokenError("Session is no longer valid.")
                _, consumed = BlacklistedToken.objects.get_or_create(token=outstanding)
                user = User.objects.get(pk=outstanding.user_id, is_active=True)
                if not consumed or token.get("token_version") != user.token_version:
                    raise TokenError("Session is no longer valid.")
                tokens = tokens_for_user(user)
        except (TokenError, User.DoesNotExist, OutstandingToken.DoesNotExist) as exc:
            raise AuthenticationFailed(
                "Refresh token is invalid or expired."
            ) from exc
        if client_type == "mobile":
            return Response(tokens)
        response = Response({"user": UserSerializer(user).data})
        _set_web_cookies(response, tokens)
        return response


class LogoutView(SessionView):
    def post(self, request):  # type: ignore[no-untyped-def]
        client_type = _client_type(request)
        raw = _refresh_credential(request, client_type)
        if raw:
            try:
                RefreshToken(raw).blacklist()  # type: ignore[arg-type]
            except TokenError:
                pass
        response = Response(status=status.HTTP_204_NO_CONTENT)
        if client_type == "web":
            response.delete_cookie(settings.ACCESS_COOKIE_NAME, path="/api/", samesite="Lax")
            response.delete_cookie(
                settings.REFRESH_COOKIE_NAME, path="/api/v1/auth/", samesite="Lax"
            )
        return response


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):  # type: ignore[no-untyped-def]
        return Response(UserSerializer(request.user).data, headers={"Cache-Control": "no-store"})


class UserPagination(PageNumberPagination):
    page_size_query_param = "page_size"
    max_page_size = 100


class UserListCreateView(generics.ListCreateAPIView[User]):
    queryset = User.objects.order_by("username")
    permission_classes = [IsAdministrator]
    pagination_class = UserPagination

    def get_queryset(self) -> QuerySet[User]:
        queryset = super().get_queryset()
        filters = UserDirectoryFilters(data=self.request.query_params.dict())
        filters.is_valid(raise_exception=True)
        values = filters.validated_data
        if search := values.get("search"):
            queryset = queryset.alias(
                full_name=Concat("first_name", Value(" "), "last_name")
            ).filter(
                Q(username__icontains=search)
                | Q(email__icontains=search)
                | Q(full_name__icontains=search)
            )
        if role := values.get("role"):
            queryset = queryset.filter(role=role)
        if "is_active" in values:
            queryset = queryset.filter(is_active=values["is_active"])
        return queryset

    def get_serializer_class(self) -> type[BaseSerializer[Any]]:
        return (
            UserCreateSerializer
            if self.request.method == "POST"
            else AdminUserSerializer
        )


class UserDetailView(generics.RetrieveUpdateAPIView[User]):
    queryset = User.objects.all()
    permission_classes = [IsAdministrator]
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self) -> QuerySet[User]:
        queryset = super().get_queryset()
        return queryset.select_for_update() if self.request.method == "PATCH" else queryset

    def get_serializer_class(self) -> type[BaseSerializer[Any]]:
        return (
            UserPatchSerializer
            if self.request.method == "PATCH"
            else AdminUserSerializer
        )

    @transaction.atomic
    def patch(self, request, *args, **kwargs):  # type: ignore[no-untyped-def]
        response = super().patch(request, *args, **kwargs)
        response.data = AdminUserSerializer(self.get_object()).data
        return response
