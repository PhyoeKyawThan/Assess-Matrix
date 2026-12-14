from datetime import timedelta
from io import BytesIO
from unittest.mock import patch
from urllib.error import HTTPError

import pytest
from django.utils import timezone

from academics.test_catalog import client_for
from accounts.models import User
from notifications.inbox import notify
from notifications.models import Delivery
from notifications.providers import DeliveryError, post_json
from notifications.worker import dispatch_notifications

pytestmark = pytest.mark.django_db


def test_recipient_scope_retry_and_opt_out(settings) -> None:
    settings.NOTIFICATION_DELIVERY_ENABLED = True
    student = client_for(User.Role.STUDENT)
    owner = User.objects.get(username=User.Role.STUDENT)
    owner.email = "synthetic@example.invalid"
    owner.save(update_fields=["email"])
    lecturer = client_for(User.Role.LECTURER)
    assert student.get("/api/v1/me/notification-preferences/").json() == {
        "email": False,
        "push": False,
    }
    response = student.patch("/api/v1/me/notification-preferences/", {"email": True}, format="json")
    assert response.status_code == 200
    notify([owner.pk], "test-event", "Synthetic event", "Synthetic message")
    notify([owner.pk], "test-event", "Synthetic event", "Synthetic message")
    inbox = student.get("/api/v1/notifications/").json()
    assert inbox["count"] == 1
    id = inbox["results"][0]["id"]
    endpoint = f"/api/v1/notifications/{id}/read/"
    assert lecturer.post(endpoint, {}, format="json").status_code == 404
    assert student.post(endpoint, {}, format="json").status_code == 204
    assert student.get("/api/v1/dashboard/").json()["unread_notifications"] == 0
    with patch(
        "notifications.worker.send", side_effect=DeliveryError("http_503", retry=True)
    ) as send:
        assert dispatch_notifications() == 1
        send.assert_called_once()
        delivery = Delivery.objects.get()
        assert delivery.status == Delivery.Status.PENDING
        assert delivery.attempts == 1
        assert dispatch_notifications() == 0
    Delivery.objects.update(next_attempt_at=timezone.now() - timedelta(seconds=1))
    student.patch("/api/v1/me/notification-preferences/", {"email": False}, format="json")
    with patch("notifications.worker.send") as send:
        assert dispatch_notifications() == 1
        send.assert_not_called()
    delivery.refresh_from_db()
    assert delivery.status == Delivery.Status.CANCELLED


def test_provider_request_reuses_idempotency_key_and_classifies_failures() -> None:
    url = "https://provider.example.invalid/synthetic"
    with patch("notifications.providers.build_opener") as opener:
        opener.return_value.open.side_effect = HTTPError(url, 429, "rate limit", {}, BytesIO(b""))
        with pytest.raises(DeliveryError, match="http_429") as error:
            post_json(url, "synthetic-token", {"text": "Synthetic message"}, idempotency_key="test")
        assert error.value.retry
        request = opener.return_value.open.call_args.args[0]
        assert request.get_method() == "POST"
        assert request.get_header("Idempotency-key") == "test"
        assert request.data == b'{"text": "Synthetic message"}'
        opener.return_value.open.side_effect = HTTPError(
            url,
            404,
            "unregistered",
            {},
            BytesIO(b'{"errorCode":"UNREGISTERED"}'),
        )
        with pytest.raises(DeliveryError, match="http_404") as error:
            post_json(url, "synthetic-token", {"message": {"token": "synthetic-device"}})
        assert error.value.invalid_device
        assert not error.value.retry
