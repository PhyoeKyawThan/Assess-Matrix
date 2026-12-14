from datetime import timedelta
from uuid import uuid4

from django.conf import settings
from django.db import connection, transaction
from django.db.models import Q
from django.utils import timezone

from .models import Delivery, Device, Preferences
from .providers import DeliveryError, send

MAX_ATTEMPTS = 8


@transaction.atomic
def claim() -> Delivery | None:
    now = timezone.now()
    candidates = Delivery.objects.filter(
        Q(lease_expires_at__isnull=True) | Q(lease_expires_at__lte=now),
        status=Delivery.Status.PENDING,
        next_attempt_at__lte=now,
    ).order_by("next_attempt_at", "pk")
    candidates = candidates.select_for_update(
        skip_locked=connection.features.has_select_for_update_skip_locked
    )
    delivery = candidates.first()
    if delivery is not None:
        delivery.lease = uuid4()
        delivery.lease_expires_at = now + timedelta(minutes=2)
        delivery.attempts += 1
        delivery.save(update_fields=["lease", "lease_expires_at", "attempts"])
    return delivery


def deliver(delivery: Delivery) -> None:
    user = delivery.notification.user
    preferences = Preferences.objects.filter(user=user).first()
    allowed = False
    recovery = delivery.recovery
    if recovery is not None:
        allowed = (
            user.is_active
            and user.email == delivery.destination
            and recovery.used_at is None
            and user.token_version == recovery.token_version
            and recovery.expires_at > timezone.now()
        )
    elif preferences and user.is_active:
        if delivery.channel == Delivery.Channel.EMAIL:
            allowed = preferences.email and user.email == delivery.destination
        else:
            allowed = bool(
                preferences.push and delivery.device and delivery.device.user_id == user.pk
            )
    status = Delivery.Status.CANCELLED
    failure = ""
    next_attempt = timezone.now()
    if allowed and delivery.attempts <= MAX_ATTEMPTS:
        try:
            send(delivery)
            status = Delivery.Status.SENT
        except DeliveryError as exc:
            failure = str(exc)
            status = Delivery.Status.FAILED
            if exc.invalid_device and delivery.device_id:
                Device.objects.filter(pk=delivery.device_id).delete()
            if exc.retry and delivery.attempts < MAX_ATTEMPTS:
                status = Delivery.Status.PENDING
                next_attempt += timedelta(seconds=30 * 2 ** (delivery.attempts - 1))
    elif allowed:
        status = Delivery.Status.FAILED
        failure = "retry_budget"
    Delivery.objects.filter(pk=delivery.pk, lease=delivery.lease).update(
        status=status,
        last_failure=failure,
        next_attempt_at=next_attempt,
        lease=None,
        lease_expires_at=None,
    )


def dispatch_notifications(limit: int = 30) -> int:
    if not settings.NOTIFICATION_DELIVERY_ENABLED:
        return 0
    count = 0
    while count < limit:
        delivery = claim()
        if delivery is None:
            break
        deliver(delivery)
        count += 1
    return count
