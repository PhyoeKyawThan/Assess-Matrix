from django.utils import timezone
from django.utils.crypto import salted_hmac
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.exceptions import NotFound

from assessments.api import StrictSerializer
from assessments.common import STAFF_ROLES, datetime_text, require_role
from core.errors import Conflict
from core.workflows import mutate, object_id, page, receipt, validate
from notifications.models import Device, Notification

ROLES = STAFF_ROLES | {"lecturer", "student"}


def data(row):
    return {"id": str(row.pk), "event_type": row.event.event_type, "title": row.title,
            "body": row.body, "created_at": datetime_text(row.created_at), "read_at": datetime_text(row.read_at)}


@api_view(["GET"])
def inbox(request):
    require_role(request, ROLES)
    rows = Notification.objects.filter(recipient=request.user).select_related("event").order_by("-created_at", "-pk")
    return page(request, rows, data)


@api_view(["POST"])
def read(request, notification_id=None):
    require_role(request, ROLES)

    def work():
        rows = Notification.objects.filter(recipient=request.user)
        if notification_id is None:
            rows.filter(read_at=None).update(read_at=timezone.now())
            return receipt(request.user.pk, "read")
        row = rows.select_for_update().filter(pk=object_id(notification_id)).first()
        if not row:
            raise NotFound()
        if not row.read_at:
            row.read_at = timezone.now()
            row.save(update_fields=["read_at"])
        return data(row)

    return mutate(request, work)


class DeviceInput(StrictSerializer):
    platform_code = serializers.ChoiceField(choices=["android", "ios"])
    provider_token = serializers.CharField()


@api_view(["POST"])
def register(request):
    require_role(request, ROLES)
    values = validate(DeviceInput, request.data)
    digest = salted_hmac("am-device", values["provider_token"], algorithm="sha256").hexdigest()

    def work():
        device, created = Device.objects.select_for_update().get_or_create(
            token_digest=digest, defaults={"owner": request.user, "platform_code": values["platform_code"]})
        if not created:
            if device.owner_id != request.user.pk and device.revoked_at is None:
                raise Conflict("device_conflict", "Device registration is unavailable.")
            device.owner, device.platform_code, device.revoked_at = request.user, values["platform_code"], None
            device.save()
        return receipt(device.pk, "registered")

    return mutate(request, work, payload=[values["platform_code"], digest])


@api_view(["DELETE"])
def revoke(request, device_id):
    require_role(request, ROLES)

    def work():
        device = Device.objects.select_for_update().filter(pk=object_id(device_id), owner=request.user).first()
        if not device:
            raise NotFound()
        if not device.revoked_at:
            device.revoked_at = timezone.now()
            device.save(update_fields=["revoked_at"])

    return mutate(request, work, status=204)
