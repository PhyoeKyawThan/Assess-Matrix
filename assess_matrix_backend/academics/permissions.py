from rest_framework.permissions import BasePermission

from accounts.permissions import PasswordChangeRequired


class CatalogPermission(BasePermission):
    def has_permission(self, request, view):
        role = getattr(request.user, "active_role", None)
        if getattr(request.user, "password_change_required", False):
            raise PasswordChangeRequired()
        if request.method == "GET":
            return role in {"administrator", "student_affairs"}
        return role == "administrator"
