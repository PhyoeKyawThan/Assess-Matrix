import hashlib
from collections.abc import Iterable
from uuid import UUID

from django.db import transaction

from accounts.models import User
from common.api import StateConflict

from .models import Delivery, Device, Notification, Preferences


@transaction.atomic
def notify(recipients: Iterable[UUID], event: str, title: str, body: str) -> None:
    for user in User.objects.filter(pk__in=set(recipients), is_active=True).order_by("pk"):
        notice, created = Notification.objects.get_or_create(
            user=user,
            event_key=event,
            defaults={"title": title, "body": body},
        )
        if not created:
            continue
        preferences = Preferences.objects.filter(user=user).first()
        if preferences is None:
            continue
        if preferences.email and user.email:
            Delivery.objects.create(
                notification=notice,
                channel=Delivery.Channel.EMAIL,
                destination=user.email,
            )
        if preferences.push:
            Delivery.objects.bulk_create(
                [
                    Delivery(
                        notification=notice,
                        channel=Delivery.Channel.PUSH,
                        destination=str(device.pk),
                        device=device,
                    )
                    for device in Device.objects.filter(user=user)
                ]
            )


@transaction.atomic
def register_device(user: User, token: str) -> tuple[Device, bool]:
    digest = hashlib.sha256(token.encode()).hexdigest()
    device, created = Device.objects.get_or_create(
        token_digest=digest,
        defaults={"user": user, "token": token},
    )
    if device.user_id != user.pk:
        raise StateConflict("This device is already registered to another account.")
    return device, created
