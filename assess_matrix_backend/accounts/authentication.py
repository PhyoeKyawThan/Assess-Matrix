from django.utils import timezone
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication

from accounts.models import AuthSession, RoleAssignment, UserAccount


class BearerSessionAuthentication(JWTAuthentication):
    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        if not isinstance(user, UserAccount):
            raise AuthenticationFailed('Account is unavailable.')
        sid = validated_token.get("sid")
        role = validated_token.get("role")
        if not sid or not role or not AuthSession.objects.filter(pk=sid, user=user, active_role=role, revoked_at__isnull=True, expires_at__gt=timezone.now()).exists():
            raise AuthenticationFailed("Session is no longer active.", code="session_revoked")
        if not RoleAssignment.objects.filter(user=user, role=role, active=True).exists():
            raise AuthenticationFailed("Role is no longer active.", code="role_inactive")
        user.active_role = role
        return user


class BrowserSessionAuthentication(SessionAuthentication):
    def authenticate(self, request):
        result = super().authenticate(request)
        if result is None:
            return None
        user, _ = result
        sid, role = request.session.get("auth_sid"), request.session.get("active_role")
        if not sid or not role or not AuthSession.objects.filter(pk=sid, user=user, active_role=role, revoked_at__isnull=True, expires_at__gt=timezone.now()).exists():
            raise AuthenticationFailed("Session is no longer active.", code="session_revoked")
        if not RoleAssignment.objects.filter(user=user, role=role, active=True).exists():
            raise AuthenticationFailed("Role is no longer active.", code="role_inactive")
        user.active_role = role
        return user, None
