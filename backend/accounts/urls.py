from django.urls import path

from .recovery import PasswordResetConfirm, PasswordResetRequest
from .views import (
    CsrfView,
    LoginView,
    LogoutView,
    MeView,
    RefreshView,
    UserDetailView,
    UserListCreateView,
)

urlpatterns = [
    path("auth/csrf/", CsrfView.as_view(), name="auth-csrf"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/refresh/", RefreshView.as_view(), name="auth-refresh"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/password-reset/", PasswordResetRequest.as_view()),
    path("auth/password-reset/confirm/", PasswordResetConfirm.as_view()),
    path("me/", MeView.as_view(), name="me"),
    path("users/", UserListCreateView.as_view(), name="users"),
    path("users/<uuid:pk>/", UserDetailView.as_view(), name="user-detail"),
]
