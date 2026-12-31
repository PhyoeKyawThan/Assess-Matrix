from django.conf import settings
from django.db import models
from django.utils import timezone


class Outbox(models.Model):
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    event_type = models.CharField(max_length=64)
    event_key = models.CharField(max_length=128)
    created_at = models.DateTimeField(auto_now_add=True)
    delivered_at = models.DateTimeField(null=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    next_attempt_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "am_notification_outbox"
        constraints = [models.UniqueConstraint(fields=["recipient", "event_type", "event_key"], name="am_one_inbox_event")]
        indexes = [models.Index(fields=["delivered_at", "next_attempt_at"], name="am_outbox_ready")]


class Notification(models.Model):
    event = models.OneToOneField(Outbox, on_delete=models.PROTECT)
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    title = models.CharField(max_length=160)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "am_notification"
        indexes = [models.Index(fields=["recipient", "created_at"], name="am_inbox_order")]


class Device(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    token_digest = models.CharField(max_length=64, unique=True)
    platform_code = models.CharField(max_length=12)
    revoked_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "am_device_registration"
