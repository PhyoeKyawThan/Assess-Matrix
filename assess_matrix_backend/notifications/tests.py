from datetime import timedelta
from unittest.mock import patch

from django.db import transaction
from django.test import TestCase
from django.utils import timezone

from notifications.events import deadlines, drain, enqueue
from notifications.models import Device, Notification, Outbox
from results.tests import Review


class InboxTests(Review, TestCase):
    def test_rollback_retry_publication_and_ownership(self):
        with self.assertRaises(RuntimeError), transaction.atomic():
            enqueue("submission_received", 42, [self.student.pk])
            raise RuntimeError()
        self.assertFalse(Outbox.objects.exists())
        self.grade_both()
        self.lock()
        pub = self.call("post", self.preview, self.scope, 201)
        self.ids["publication_id"] = pub["id"]
        self.call("post", self.publish, {})
        enqueue("results_published", pub["id"], [self.student.pk])
        self.assertEqual(Outbox.objects.count(), 1)
        with patch("notifications.events.deliver", side_effect=RuntimeError):
            self.assertEqual(drain(), 0)
        self.assertEqual(drain(), 0)
        Outbox.objects.update(next_attempt_at=timezone.now())
        self.assertEqual(drain(), 1)
        self.assertEqual(drain(), 0)
        self.ids["notification_id"] = Notification.objects.get().pk
        self.login(self.other_student, "student")
        self.assertFalse(self.call("get", "/me/notifications")["results"])
        self.call("post", "/notifications/{notification_id}/read", {}, 404)
        self.login(self.student, "student")
        self.assertEqual(self.call("get", "/me/notifications")["results"][0]["event_type"], "results_published")
        self.assertTrue(self.call("post", "/notifications/{notification_id}/read", {})["read_at"])
        self.call("post", "/me/notifications/read-all", {})

    def test_device_digest_revocation_and_deadline_boundary(self):
        device = self.call("post", "/me/devices", {"platform_code": "ios", "provider_token": "synthetic-token"}, 200)
        self.ids["device_id"] = device["id"]
        self.assertNotIn("synthetic-token", Device.objects.get().token_digest)
        self.call("delete", "/me/devices/{device_id}", status=204)
        self.assertIsNotNone(Device.objects.get().revoked_at)
        now = timezone.now()
        self.first_task.opens_at, self.first_task.closes_at = now - timedelta(days=1), now
        self.first_task.save()
        deadlines(now - timedelta(seconds=1))
        self.assertFalse(Outbox.objects.exists())
        deadlines(now)
        deadlines(now)
        self.assertEqual(drain(), 1)
        self.assertEqual(Notification.objects.get().recipient, self.student)
