from rest_framework.permissions import BasePermission

from .models import User


class IsAdministrator(BasePermission):
    def has_permission(self, request, view):  # type: ignore[no-untyped-def]
        return bool(
            request.user.is_authenticated and request.user.role == User.Role.ADMIN
        )
