from collections import defaultdict
from datetime import datetime, timedelta
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.db.models import Exists, OuterRef, Q, Subquery
from django.utils import timezone

from accounts.models import User
from assessments.models import AssessmentItem, AssessmentPlan
from submissions.models import Extension, Submission
from teaching.models import ModuleEnrollment

from .inbox import notify


def queue_due_reminders() -> None:
    lead_minutes = settings.ASSESSMENT_REMINDER_LEAD_MINUTES
    if not lead_minutes:
        return
    now = timezone.now()
    cutoff = now + timedelta(minutes=lead_minutes)
    candidates = AssessmentItem.objects.filter(
        category__assessment_plan__state=AssessmentPlan.State.PUBLISHED,
        published_at__isnull=False,
        starts_at__lte=now,
        closed_at__isnull=True,
        completed_at__isnull=True,
        delivery_mode__in=(AssessmentItem.Mode.ONLINE, AssessmentItem.Mode.HYBRID),
    ).filter(
        Q(ends_at__gt=now, ends_at__lte=cutoff)
        | Q(extensions__ends_at__gt=now, extensions__ends_at__lte=cutoff)
    )
    for item_id in candidates.order_by("pk").values_list("pk", flat=True).distinct().iterator():
        queue_item_reminders(item_id, now, cutoff)


@transaction.atomic
def queue_item_reminders(item_id: UUID, now: datetime, cutoff: datetime) -> None:
    # Submission, manual closure and extension writes acquire this same lock.
    item = AssessmentItem.objects.select_for_update().get(pk=item_id)
    plan = item.category.assessment_plan
    if item.closed_at or item.completed_at or plan.state != AssessmentPlan.State.PUBLISHED:
        return
    submissions = Submission.objects.filter(assessment_item=item, module_enrollment=OuterRef("pk"))
    extensions = Extension.objects.filter(
        assessment_item=item, module_enrollment=OuterRef("pk")
    ).values("ends_at")[:1]
    due = Q(extension_deadline__gt=now, extension_deadline__lte=cutoff)
    if now < item.ends_at <= cutoff:
        due |= Q(extension_deadline__isnull=True)
    recipients = (
        ModuleEnrollment.objects.filter(
            module_offering_id=plan.module_offering_id,
            semester_enrollment__student__role=User.Role.STUDENT,
        )
        .filter(~Exists(submissions))
        .annotate(extension_deadline=Subquery(extensions))
        .filter(due)
        .values_list("extension_deadline", "semester_enrollment__student_id")
    )
    by_deadline: dict[datetime, list[UUID]] = defaultdict(list)
    for deadline, student_id in recipients.iterator():
        by_deadline[deadline or item.ends_at].append(student_id)
    for deadline, students in by_deadline.items():
        notify(
            students,
            f"assessment-reminder:{item_id}:{deadline.isoformat()}",
            "Assessment deadline approaching",
            f"Check the current deadline for {item.title}.",
        )
