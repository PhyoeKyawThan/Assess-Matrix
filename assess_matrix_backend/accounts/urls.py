from django.urls import path

from accounts import api

urlpatterns = [
    path("auth/csrf-token", api.csrf_token),
    path("auth/login", api.auth_login),
    path("auth/refresh", api.auth_refresh),
    path("auth/logout", api.auth_logout),
    path("auth/password-reset-requests", api.recovery_disabled),
    path("auth/password-reset-confirmations", api.recovery_disabled),
    path("me", api.me),
    path("me/password", api.change_password),
    path("me/preferences", api.preferences),
    path("users", api.list_users),
    path("users/<str:user_id>", api.user_detail),
    path("users/<str:user_id>/activate", api.activate_user),
    path("users/<str:user_id>/deactivate", api.deactivate_user),
    path("audit-events", api.audit_events),
]
