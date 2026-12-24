from rest_framework.permissions import BasePermission
from rest_framework.exceptions import APIException


class PasswordChangeRequired(APIException):
    status_code = 403
    default_code = "password_change_required"
    default_detail = "Change the initial password before using this operation."


class ActiveRolePermission(BasePermission):
    def has_permission(self, request, view):
        roles = getattr(view, "allowed_roles", None)
        if not request.user or not getattr(request.user, "is_authenticated", False):
            return False
        if request.user.password_change_required and request.path != "/api/v2/me/password":
            raise PasswordChangeRequired()
        return roles is None or getattr(request.user, "active_role", None) in roles
