import json
import re
from functools import lru_cache, partial
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

import google.auth
from django.conf import settings
from google.auth import exceptions as google_exceptions
from google.auth.transport.requests import Request as GoogleRequest

from accounts.recovery import recovery_signer

from .models import Delivery

GENERIC_SUBJECT = "New activity in Assess-Matrix"
GENERIC_BODY = "Sign in to Assess-Matrix to view your notification."


class DeliveryError(Exception):
    def __init__(self, reason: str, *, retry: bool, invalid_device: bool = False) -> None:
        super().__init__(reason)
        self.retry = retry
        self.invalid_device = invalid_device


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(
        self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str
    ) -> None:
        return None


def post_json(url: str, token: str, body: dict[str, Any], *, idempotency_key: str = "") -> None:
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
    if idempotency_key:
        headers["Idempotency-Key"] = idempotency_key
    request = Request(url, data=json.dumps(body).encode(), method="POST", headers=headers)
    try:
        with build_opener(NoRedirect()).open(request, timeout=8):
            pass
    except HTTPError as exc:
        with exc:
            error = exc.read(4096)
        invalid = exc.code == 404 and b'"UNREGISTERED"' in error
        raise DeliveryError(
            f"http_{exc.code}",
            retry=exc.code in {408, 429} or exc.code >= 500,
            invalid_device=invalid,
        ) from None
    except (URLError, TimeoutError):
        raise DeliveryError("transport", retry=True) from None


@lru_cache(maxsize=1)
def google_credentials() -> Any:
    credentials, _ = google.auth.default(
        scopes=["https://www.googleapis.com/auth/firebase.messaging"]
    )
    return credentials


def fcm_token() -> str:
    try:
        credentials = google_credentials()
        headers: dict[str, str] = {}
        credentials.before_request(
            partial(GoogleRequest(), timeout=8),
            "POST",
            "https://fcm.googleapis.com/",
            headers,
        )
        token = credentials.token
    except google_exceptions.GoogleAuthError:
        raise DeliveryError("fcm_auth", retry=True) from None
    if not isinstance(token, str) or not token:
        raise DeliveryError("fcm_auth", retry=True)
    return token


def send(delivery: Delivery) -> None:
    if delivery.channel == Delivery.Channel.EMAIL:
        if not settings.RESEND_API_KEY or not settings.RESEND_FROM:
            raise DeliveryError("resend_configuration", retry=True)
        subject, text = GENERIC_SUBJECT, GENERIC_BODY
        if delivery.recovery_id:
            reset_url = settings.PASSWORD_RESET_URL
            url = urlsplit(reset_url)
            if url.scheme != "https" or not url.hostname or url.fragment or url.query:
                raise DeliveryError("recovery_configuration", retry=True)
            token = quote(recovery_signer().sign(str(delivery.recovery_id)), safe="")
            subject = "Reset your Assess-Matrix password"
            text = (
                "Use this link within 30 minutes to reset your password:\n"
                f"{reset_url}#token={token}"
            )
        post_json(
            "https://api.resend.com/emails",
            settings.RESEND_API_KEY,
            {
                "from": settings.RESEND_FROM,
                "to": [delivery.destination],
                "subject": subject,
                "text": text,
            },
            idempotency_key=str(delivery.pk),
        )
    else:
        project = settings.FCM_PROJECT_ID
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{3,50}", project) or delivery.device is None:
            raise DeliveryError("fcm_configuration", retry=True)
        post_json(
            f"https://fcm.googleapis.com/v1/projects/{project}/messages:send",
            fcm_token(),
            {
                "message": {
                    "token": delivery.device.token,
                    "notification": {"title": GENERIC_SUBJECT, "body": GENERIC_BODY},
                    "android": {
                        "notification": {
                            "channel_id": "assessment-updates",
                            "tag": str(delivery.notification_id),
                        }
                    },
                }
            },
        )
