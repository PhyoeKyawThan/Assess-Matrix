"""Transactional inbox events. Never enqueue credentials, scores, feedback or documents."""
from datetime import timedelta

from django.db import transaction
from django.db.models import DateTimeField, OuterRef, Subquery
from django.db.models.functions import Cast, Coalesce
from django.utils import timezone

from academics.models import ModuleEnrollment
from assessments.models import AssessmentItem
from notifications.models import Notification, Outbox
from submissions.models import AssessmentExtension


MESSAGES = {
    "submission_received": ("Submission received", "A version of your work was saved."),
    "feedback_released": ("Feedback available", "Open your marks to review the latest feedback."),
    "results_published": ("Results published", "Your official results are available."),
    "assessment_deadline": ("Assessment deadline", "An assessment deadline has passed. Check your tasks."),
}


def enqueue(event_type, key, recipients):
    if event_type not in MESSAGES:
        raise ValueError("Unsupported notification type.")
    Outbox.objects.bulk_create([
        Outbox(event_type=event_type, event_key=str(key), recipient_id=pk) for pk in sorted(set(recipients))
    ], ignore_conflicts=True)


def deadlines(now):
    items = AssessmentItem.objects.filter(
        state="published", closes_at__lte=now, module_offering__state="active",
        mode_code__in=["online", "hybrid"],
    ).exclude(module_offering__term__state="archived")
    for item in items.iterator():
        extensions = AssessmentExtension.objects.filter(assessment_item=item, module_enrollment_id=OuterRef("pk"))
        rows = ModuleEnrollment.objects.filter(
            module_offering_id=item.module_offering_id, membership_state="active", term_placement__state="active",
        ).annotate(due=Coalesce(Subquery(extensions.values("revised_deadline")[:1]), Cast(item.closes_at, DateTimeField()))).filter(due__lte=now)
        Outbox.objects.bulk_create([
            Outbox(event_type="assessment_deadline", event_key=f"{item.pk}:{due.isoformat()}", recipient_id=user)
            for user, due in rows.values_list("term_placement__student__user_id", "due")
        ], ignore_conflicts=True)


def deliver(event):
    title, body = MESSAGES[event.event_type]
    Notification.objects.get_or_create(event=event, defaults={"recipient_id": event.recipient_id, "title": title, "body": body})


def drain(limit=200):
    now = timezone.now()
    ready = Outbox.objects.filter(delivered_at=None, attempts__lt=8, next_attempt_at__lte=now)
    delivered = 0
    for pk in list(ready.order_by("pk").values_list("pk", flat=True)[:limit]):
        with transaction.atomic():
            event = ready.select_for_update().filter(pk=pk).first()
            if event is None:
                continue
            event.attempts += 1
            try:
                with transaction.atomic():
                    deliver(event)
            except Exception:
                # A failed recipient must not roll back the rest of the batch.
                event.next_attempt_at = now + timedelta(seconds=30 * 2 ** (event.attempts - 1))
            else:
                event.delivered_at = timezone.now()
                delivered += 1
            event.save(update_fields=["attempts", "next_attempt_at", "delivered_at"])
    return delivered
