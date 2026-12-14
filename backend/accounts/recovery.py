from datetime import timedelta
from uuid import UUID

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core import signing
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response

from common.api import StrictRequestSerializer
from notifications.models import Delivery, Notification

from .models import PasswordRecovery, User
from .views import SessionView, _client_type


class ResetRequestValidator(StrictRequestSerializer):
    email = serializers.EmailField(max_length=254)


class ResetConfirmValidator(StrictRequestSerializer):
    token = serializers.CharField(max_length=256, trim_whitespace=False)
    password = serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)


def recovery_signer() -> signing.Signer:
    return signing.Signer(salt="assess-matrix.password-recovery")


@transaction.atomic
def queue_recovery(email: str) -> None:
    if not settings.PASSWORD_RESET_URL:
        return
    users = list(User.objects.filter(is_active=True, email__iexact=email).order_by("pk")[:2])
    if len(users) != 1:
        return
    user = User.objects.select_for_update().get(pk=users[0].pk)
    if (
        not user.is_active
        or not user.has_usable_password()
        or user.email.casefold() != email.casefold()
    ):
        return
    now = timezone.now()
    if PasswordRecovery.objects.filter(
        user=user,
        used_at__isnull=True,
        token_version=user.token_version,
        requested_at__gte=now - timedelta(minutes=5),
    ).exists():
        return
    recovery = PasswordRecovery.objects.create(
        user=user,
        token_version=user.token_version,
        requested_at=now,
        expires_at=now + timedelta(minutes=30),
    )
    notice = Notification.objects.create(
        user=user,
        event_key=f"account-recovery:{recovery.pk}",
        title="Password reset requested",
        body="A password reset was requested for your account.",
    )
    Delivery.objects.create(
        notification=notice,
        channel=Delivery.Channel.EMAIL,
        destination=user.email,
        recovery=recovery,
    )


@transaction.atomic
def redeem_recovery(token: str, password: str) -> None:
    invalid = serializers.ValidationError({"token": "The recovery token is invalid or expired."})
    try:
        key = UUID(recovery_signer().unsign(token))
        candidate = PasswordRecovery.objects.get(pk=key)
        user = User.objects.select_for_update().get(pk=candidate.user_id)
        recovery = PasswordRecovery.objects.select_for_update().get(pk=key)
    except (signing.BadSignature, ValueError, PasswordRecovery.DoesNotExist, User.DoesNotExist):
        raise invalid from None
    now = timezone.now()
    if (
        recovery.used_at is not None
        or recovery.expires_at <= now
        or not user.is_active
        or not user.has_usable_password()
        or recovery.token_version != user.token_version
    ):
        raise invalid
    try:
        validate_password(password, user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError({"password": exc.messages}) from exc
    user.set_password(password)
    user.token_version += 1
    user.save(update_fields=["password", "token_version"])
    recovery.used_at = now
    recovery.save(update_fields=["used_at"])


class PasswordResetRequest(SessionView):
    throttle_scope = "password-reset"

    def post(self, request: Request) -> Response:
        _client_type(request)
        data = ResetRequestValidator(data=request.data)
        data.is_valid(raise_exception=True)
        queue_recovery(data.validated_data["email"])
        return Response(status=204, headers={"Cache-Control": "no-store"})


class PasswordResetConfirm(SessionView):
    throttle_scope = "password-reset-confirm"

    def post(self, request: Request) -> Response:
        _client_type(request)
        data = ResetConfirmValidator(data=request.data)
        data.is_valid(raise_exception=True)
        redeem_recovery(data.validated_data["token"], data.validated_data["password"])
        return Response(status=204, headers={"Cache-Control": "no-store"})
