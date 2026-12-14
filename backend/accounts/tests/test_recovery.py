import pytest
from rest_framework.test import APIClient

from accounts.models import PasswordRecovery, User
from accounts.recovery import recovery_signer
from notifications.models import Delivery

pytestmark = pytest.mark.django_db


def test_generic_recovery_receipt_single_use_and_session_revocation(settings) -> None:
    settings.PASSWORD_RESET_URL = "https://synthetic.example.invalid/reset-password"
    client = APIClient(HTTP_CLIENT_TYPE="mobile")
    user = User.objects.create_user(
        username="synthetic_recovery",
        role=User.Role.STUDENT,
        email="synthetic@example.invalid",
        password="Synthetic-first-password-1",
    )
    session = client.post(
        "/api/v1/auth/login/",
        {"username": user.username, "password": "Synthetic-first-password-1"},
        format="json",
    ).json()
    for email in (
        "synthetic@example.invalid",
        "absent@example.invalid",
        "synthetic@example.invalid",
    ):
        response = client.post("/api/v1/auth/password-reset/", {"email": email}, format="json")
        assert response.status_code == 204
        assert response.content == b""
    recovery = PasswordRecovery.objects.get(user=user)
    assert Delivery.objects.filter(recovery=recovery).count() == 1
    token = recovery_signer().sign(str(recovery.pk))
    payload = {"token": token, "password": "A-different-synthetic-password-2"}
    assert (
        client.post("/api/v1/auth/password-reset/confirm/", payload, format="json").status_code
        == 204
    )
    assert (
        client.post("/api/v1/auth/password-reset/confirm/", payload, format="json").status_code
        == 400
    )
    assert (
        client.get("/api/v1/me/", HTTP_AUTHORIZATION=f"Bearer {session['access']}").status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/refresh/", {"refresh": session["refresh"]}, format="json"
        ).status_code
        == 401
    )
