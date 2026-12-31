import hashlib
import json
from datetime import timedelta
from uuid import uuid4

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.hashers import check_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.middleware.csrf import get_token
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.exceptions import AuthenticationFailed, NotFound, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.tokens import RefreshToken, TokenError

from accounts.models import (
    AccountPreference,
    AuthSession,
    IdempotencyRecord,
    LecturerProfile,
    RoleAssignment,
    StudentProfile,
    UserAccount,
)
from accounts.permissions import ActiveRolePermission
from audit.models import AuditEvent
from core.errors import Conflict, ServiceUnavailable


class LoginInput(serializers.Serializer):
    login_id = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True)
    client_kind = serializers.ChoiceField(choices=("native", "browser"))
    role_context = serializers.ChoiceField(choices=tuple(x[0] for x in RoleAssignment.ROLES), required=False)


class AccountPatch(serializers.Serializer):
    display_name = serializers.CharField(required=False, max_length=200)
    email = serializers.EmailField(required=False, max_length=254)


class UserCreate(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    login_id = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, min_length=1)
    display_name = serializers.CharField(max_length=200, min_length=1)
    role = serializers.ChoiceField(choices=tuple(x[0] for x in RoleAssignment.ROLES))

    def to_internal_value(self, data):
        extra = set(data) - set(self.fields)
        if extra:
            raise ValidationError({key: "Unknown field." for key in sorted(extra)})
        return super().to_internal_value(data)

    def validate(self, attrs):
        email = UserAccount.objects.normalize_login_id(attrs["email"])
        login_id = UserAccount.objects.normalize_login_id(attrs["login_id"])
        if login_id != email:
            raise serializers.ValidationError({"login_id": "Login ID must equal the normalized email address."})
        attrs["email"] = attrs["login_id"] = email
        return attrs


class PasswordChange(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, min_length=1)
    new_password = serializers.CharField(write_only=True, min_length=1)

    def to_internal_value(self, data):
        extra = set(data) - set(self.fields)
        if extra:
            raise ValidationError({key: "Unknown field." for key in sorted(extra)})
        return super().to_internal_value(data)


class LoginThrottle(ScopedRateThrottle):
    scope = "login"


class RecoveryThrottle(ScopedRateThrottle):
    scope = "password_recovery"


def account_data(user):
    return {"id": str(user.pk), "login_id": user.login_id, "display_name": user.display_name,
            "email": user.email, "is_active": user.is_active,
            "active_roles": ([r.role for r in user.directory_roles] if hasattr(user, "directory_roles") else list(user.role_assignments.filter(active=True).order_by("role").values_list("role", flat=True))),
            "revision": user.revision}


def require_revision(request, user):
    raw = request.headers.get("If-Match", "").strip().strip('"')
    if not raw.isdigit():
        raise Conflict("if_match_required", "A numeric If-Match revision is required.")
    if int(raw) != user.revision:
        raise Conflict("revision_conflict", "The resource changed after it was read.")


def receipt(state, identifier=None):
    return {"data": {"id": str(identifier or uuid4()), "state": state, "created_at": timezone.now().isoformat()}}


def audit(actor, action, target):
    AuditEvent.objects.create(actor=actor, action_code=action, target_type="user_account", target_id=str(target.pk))


@api_view(["GET"])
@permission_classes([AllowAny])
def csrf_token(request):
    return Response({"data": {"csrf_token": get_token(request)}})


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([LoginThrottle])
def auth_login(request):
    data = LoginInput(data=request.data)
    data.is_valid(raise_exception=True)
    payload = data.validated_data
    normalized_email = UserAccount.objects.normalize_login_id(payload["login_id"])
    user = authenticate(request, username=normalized_email, password=payload["password"])
    if user is None or not user.is_active:
        raise AuthenticationFailed("Login credentials are invalid.")
    roles = list(user.role_assignments.filter(active=True).order_by("role").values_list("role", flat=True))
    role = payload.get("role_context")
    if not role and len(roles) == 1:
        role = roles[0]
    if not roles or (role and role not in roles):
        raise AuthenticationFailed("A valid active role context is required.")
    if not role:
        raise AuthenticationFailed("A valid active role context is required.")
    session = AuthSession.objects.create(user=user, active_role=role, expires_at=timezone.now() + timedelta(days=7))
    if payload["client_kind"] == "browser":
        login(request, user)
        request.session["auth_sid"] = str(session.pk)
        request.session["active_role"] = role
        return Response({"data": {"account": account_data(user), "active_role": role, "access_token": None, "refresh_token": None, "expires_in": None, "password_change_required": user.password_change_required}})
    refresh = RefreshToken.for_user(user)
    refresh["sid"] = str(session.pk)
    refresh["role"] = role
    session.refresh_jti = str(refresh["jti"])
    session.save(update_fields=["refresh_jti"])
    return Response({"data": {"account": account_data(user), "active_role": role, "access_token": str(refresh.access_token), "refresh_token": str(refresh), "expires_in": 300, "password_change_required": user.password_change_required}})


@api_view(["POST"])
@permission_classes([ActiveRolePermission])
def change_password(request):
    data = PasswordChange(data=request.data)
    data.is_valid(raise_exception=True)
    user = request.user
    if not check_password(data.validated_data["current_password"], user.password):
        raise AuthenticationFailed("Current password is invalid.")
    try:
        validate_password(data.validated_data["new_password"], user)
    except DjangoValidationError as exc:
        raise ValidationError({"new_password": exc.messages}) from None
    user.set_password(data.validated_data["new_password"])
    user.password_change_required = False
    user.revision += 1
    user.save(update_fields=["password", "password_change_required", "revision", "updated_at"])
    sid = (getattr(request, "auth", None) and request.auth.get("sid")) or request.session.get("auth_sid")
    if sid:
        AuthSession.objects.filter(user=user, revoked_at__isnull=True).exclude(pk=sid).update(revoked_at=timezone.now())
    audit(user, "password_changed", user)
    return Response({"data": {"id": str(user.pk), "state": "changed", "created_at": timezone.now().isoformat()}})


@api_view(["POST"])
@permission_classes([AllowAny])
def auth_refresh(request):
    raw = request.data.get("refresh_token")
    if not raw:
        sid = request.session.get("auth_sid")
        if sid and request.user.is_authenticated:
            request.session.cycle_key()
            return Response({"data": {"access_token": None, "refresh_token": None, "expires_in": None}})
        raise AuthenticationFailed("Refresh credentials are required.")
    try:
        old = RefreshToken(raw)
        with transaction.atomic():
            session = AuthSession.objects.select_for_update().get(
                pk=old.get("sid"), revoked_at__isnull=True, expires_at__gt=timezone.now())
            if not session.user.is_active or not RoleAssignment.objects.filter(
                    user_id=session.user_id, role=session.active_role, active=True).exists():
                raise AuthenticationFailed("Account or role is inactive.")
            replayed = session.refresh_jti != old.get("jti")
            if replayed:
                session.revoked_at = timezone.now()
                session.save(update_fields=["revoked_at"])
            else:
                new = RefreshToken.for_user(session.user)
                new["sid"], new["role"] = str(session.pk), session.active_role
                session.refresh_jti = str(new["jti"])
                session.save(update_fields=["refresh_jti"])
        if replayed:
            raise AuthenticationFailed("Refresh token replay detected.")
        return Response({"data": {"access_token": str(new.access_token), "refresh_token": str(new), "expires_in": 300}})
    except (TokenError, AuthSession.DoesNotExist, TypeError):
        raise AuthenticationFailed("Refresh credentials are invalid.") from None


@api_view(["POST"])
@permission_classes([AllowAny])
def auth_logout(request):
    sid = getattr(request.user, "active_role", None) and getattr(request, "auth", None) and request.auth.get("sid")
    sid = sid or request.session.get("auth_sid")
    if sid:
        AuthSession.objects.filter(pk=sid, revoked_at__isnull=True).update(revoked_at=timezone.now())
    if request.user.is_authenticated:
        logout(request)
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([RecoveryThrottle])
def recovery_disabled(request):
    raise ServiceUnavailable("policy_gate_pending", "Password recovery is disabled until U07 is approved.")


@api_view(["GET"])
@permission_classes([ActiveRolePermission])
def me(request):
    return Response({"data": account_data(request.user)})


@api_view(["PATCH"])
@permission_classes([ActiveRolePermission])
def preferences(request):
    user = request.user
    require_revision(request, user)
    allowed = {k: v for k, v in request.data.items() if k in {"locale", "timezone"}}
    if set(request.data) - set(allowed) or not allowed:
        from rest_framework.exceptions import ValidationError
        raise ValidationError({"preferences": "Provide locale and/or timezone only."})
    pref, _ = AccountPreference.objects.get_or_create(user=user)
    for key, value in allowed.items():
        setattr(pref, key, value)
    pref.save()
    user.revision += 1
    user.save(update_fields=["revision", "updated_at"])
    audit(user, "preferences_updated", user)
    return Response(receipt("updated", user.pk))


@api_view(["GET", "POST"])
@permission_classes([ActiveRolePermission])
def list_users(request):
    if request.method == "POST":
        data = UserCreate(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        key = request.headers.get("Idempotency-Key", "").strip()
        if not 16 <= len(key) <= 128:
            raise Conflict("idempotency_key_required", "A 16–128 character Idempotency-Key is required.")
        request_hash = hashlib.sha256(json.dumps({k: v for k, v in values.items()}, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        with transaction.atomic():
            old = IdempotencyRecord.objects.select_for_update().filter(actor=request.user, endpoint=request.path, key=key).first()
            if old:
                if old.request_hash != request_hash:
                    raise Conflict("idempotency_conflict", "The Idempotency-Key was already used for a different request.")
                return Response(old.response_body, status=old.status_code)
            if UserAccount.objects.filter(email=values["email"]).exists():
                raise Conflict("email_not_unique", "Another account already uses this email address.")
            try:
                with transaction.atomic():
                    user = UserAccount.objects.create_user(values["email"], values["password"], display_name=values["display_name"])
                    RoleAssignment.objects.create(user=user, role=values["role"])
                    if values["role"] == "student":
                        StudentProfile.objects.create(user=user)
                    if values["role"] == "lecturer":
                        LecturerProfile.objects.create(user=user)
            except IntegrityError as exc:
                raise Conflict("email_not_unique", "Another account already uses this email address.") from exc
            audit(request.user, "account_created", user)
            body = {"data": account_data(user)}
            IdempotencyRecord.objects.create(actor=request.user, endpoint=request.path, key=key, request_hash=request_hash, status_code=201, response_body=body)
            return Response(body, status=201)
    users = UserAccount.objects.all().order_by("id")
    role = request.query_params.get("role")
    if role:
        users = users.filter(role_assignments__role=role, role_assignments__active=True).distinct()
    active = request.query_params.get("is_active")
    if active in {"true", "false"}:
        users = users.filter(is_active=(active == "true"))
    page, size = int(request.query_params.get("page", 1)), min(int(request.query_params.get("page_size", 20)), 100)
    total = users.count()
    rows = list(users[(page-1)*size:page*size])
    return Response({"data": {"results": [account_data(u) for u in rows], "page": {"number": page, "size": size, "total": total, "next": None, "previous": None}}})


def _target(user_id):
    try:
        return UserAccount.objects.get(pk=user_id)
    except UserAccount.DoesNotExist:
        raise NotFound("Account not found.") from None


@api_view(["GET", "PATCH"])
@permission_classes([ActiveRolePermission])
def user_detail(request, user_id):
    target = _target(user_id)
    if request.method == "GET":
        return Response({"data": account_data(target)})
    require_revision(request, target)
    data = AccountPatch(data=request.data)
    data.is_valid(raise_exception=True)
    for key, value in data.validated_data.items():
        setattr(target, key, UserAccount.objects.normalize_login_id(value) if key == "email" else value)
    if data.validated_data:
        target.revision += 1
        try:
            target.save()
        except IntegrityError as exc:
            raise Conflict("email_not_unique", "Another account already uses this email address.") from exc
        audit(request.user, "account_updated", target)
    return Response({"data": account_data(target)})


def _set_active(request, user_id, enabled):
    key = request.headers.get("Idempotency-Key", "").strip()
    if not 16 <= len(key) <= 128:
        raise Conflict("idempotency_key_required", "A 16–128 character Idempotency-Key is required.")
    endpoint = request.path
    request_hash = hashlib.sha256(json.dumps({"body": request.data, "if_match": request.headers.get("If-Match")}, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    with transaction.atomic():
        previous = IdempotencyRecord.objects.select_for_update().filter(actor=request.user, endpoint=endpoint, key=key).first()
        if previous:
            if previous.request_hash != request_hash:
                raise Conflict("idempotency_conflict", "The Idempotency-Key was already used for a different request.")
            return Response(previous.response_body, status=previous.status_code)
        target = _target(user_id)
        require_revision(request, target)
        if not isinstance(request.data.get("reason"), str) or not request.data["reason"].strip():
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"reason": "This field is required."})
        target.is_active = enabled
        target.revision += 1
        target.save(update_fields=["is_active", "revision", "updated_at"])
        if not enabled:
            AuthSession.objects.filter(user=target, revoked_at__isnull=True).update(revoked_at=timezone.now())
        audit(request.user, "account_activated" if enabled else "account_deactivated", target)
        body = receipt("activated" if enabled else "deactivated", target.pk)
        try:
            with transaction.atomic():
                IdempotencyRecord.objects.create(actor=request.user, endpoint=endpoint, key=key, request_hash=request_hash, status_code=200, response_body=body)
        except IntegrityError:
            previous = IdempotencyRecord.objects.get(actor=request.user, endpoint=endpoint, key=key)
            if previous.request_hash != request_hash:
                raise Conflict("idempotency_conflict", "The Idempotency-Key was already used for a different request.") from None
            return Response(previous.response_body, status=previous.status_code)
        return Response(body)


@api_view(["POST"])
@permission_classes([ActiveRolePermission])
def activate_user(request, user_id):
    return _set_active(request, user_id, True)


@api_view(["POST"])
@permission_classes([ActiveRolePermission])
def deactivate_user(request, user_id):
    return _set_active(request, user_id, False)


@api_view(["GET"])
@permission_classes([ActiveRolePermission])
def audit_events(request):
    events = AuditEvent.objects.select_related("actor").all()
    target_type, target_id = request.query_params.get("target_type"), request.query_params.get("target_id")
    if target_type:
        events = events.filter(target_type=target_type)
    if target_id:
        events = events.filter(target_id=target_id)
    page, size = int(request.query_params.get("page", 1)), min(int(request.query_params.get("page_size", 20)), 100)
    rows = list(events[(page-1)*size:page*size])
    return Response({"data": {"results": [{"id": str(e.pk), "actor_id": str(e.actor_id) if e.actor_id else None, "action_code": e.action_code, "target_type": e.target_type, "target_id": e.target_id, "event_at": e.event_at.isoformat(), "metadata": e.metadata} for e in rows], "page": {"number": page, "size": size, "total": events.count(), "next": None, "previous": None}}})


list_users.cls.allowed_roles = ["administrator"]
user_detail.cls.allowed_roles = ["administrator"]
activate_user.cls.allowed_roles = ["administrator"]
deactivate_user.cls.allowed_roles = ["administrator"]
audit_events.cls.allowed_roles = ["administrator", "student_affairs"]
auth_login.cls.throttle_scope = "login"
recovery_disabled.cls.throttle_scope = "password_recovery"
