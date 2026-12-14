import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from django.db import transaction
from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from django.utils import timezone

from accounts.models import User
from assessments.models import AssessmentItem, AssessmentPlan
from assessments.services import lock_plan, require_draft
from common.api import StateConflict
from notifications.inbox import notify
from teaching.models import ModuleEnrollment

from .media import CheckedUpload, atomic_upload, scan
from .models import (
    Attachment,
    Extension,
    ExtensionChange,
    PrivateFile,
    Submission,
    SubmissionVersion,
)


@dataclass(frozen=True)
class Payload:
    text: str
    links: list[str]
    files: list[CheckedUpload]

    def fingerprint(self) -> str:
        values = [self.text, self.links, [(file.name, file.sha256) for file in self.files]]
        return hashlib.sha256(json.dumps(values, separators=(",", ":")).encode()).hexdigest()


def visible_items(actor: User) -> QuerySet[AssessmentItem]:
    items = AssessmentItem.objects.select_related("category__assessment_plan__module_offering")
    if actor.role == User.Role.LECTURER:
        return items.filter(
            category__assessment_plan__module_offering__teaching_assignment__lecturer=actor
        )
    if actor.role == User.Role.STUDENT:
        return items.filter(
            category__assessment_plan__module_offering__roster__semester_enrollment__student=actor,
            category__assessment_plan__state__in=(
                AssessmentPlan.State.PUBLISHED,
                AssessmentPlan.State.COMPLETED,
            ),
            published_at__isnull=False,
        )
    return items.none()


def visible_submissions(actor: User) -> QuerySet[Submission]:
    rows = Submission.objects.filter(assessment_item__in=visible_items(actor))
    if actor.role == User.Role.STUDENT:
        rows = rows.filter(module_enrollment__semester_enrollment__student=actor)
    return rows


def effective_end(item: AssessmentItem, roster: ModuleEnrollment) -> datetime:
    override = (
        item.extensions.filter(module_enrollment=roster).values_list("ends_at", flat=True).first()
    )
    return override if override is not None else item.ends_at


def offering_roster(item: AssessmentItem, actor: User) -> ModuleEnrollment:
    return get_object_or_404(
        ModuleEnrollment,
        module_offering_id=item.category.assessment_plan.module_offering_id,
        semester_enrollment__student=actor,
    )


def submit(
    item: AssessmentItem,
    actor: User,
    payload: Payload,
    key: UUID,
    existing: Submission | None = None,
) -> tuple[SubmissionVersion, bool]:
    roster = offering_roster(item, actor)
    fingerprint = payload.fingerprint()

    def replay() -> SubmissionVersion | None:
        receipt = (
            SubmissionVersion.objects.select_related("submission")
            .filter(
                submission__assessment_item=item,
                submission__module_enrollment=roster,
                idempotency_key=key,
            )
            .first()
        )
        if receipt and (
            receipt.payload_hash != fingerprint or (existing is None and receipt.sequence != 1)
        ):
            raise StateConflict("The idempotency key is already used for a different request.")
        return receipt

    if receipt := replay():
        return receipt, False
    for file in payload.files:
        scan(file)

    with atomic_upload() as batch:
        item = AssessmentItem.objects.select_for_update().get(pk=item.pk)
        get_object_or_404(visible_items(actor), pk=item.pk)
        if receipt := replay():
            return receipt, False
        now = timezone.now()
        if (
            item.closed_at
            or item.completed_at
            or not item.starts_at <= now < effective_end(item, roster)
        ):
            raise StateConflict("The submission window is closed.")
        provided = {
            key
            for key, value in (
                ("TEXT", payload.text),
                ("LINK", payload.links),
                ("FILE", payload.files),
            )
            if value
        }
        if not provided or provided - set(item.submission_types):
            raise StateConflict("Use the submission types allowed for this assessment.")
        record = Submission.objects.filter(assessment_item=item, module_enrollment=roster).first()
        if existing is None:
            if record is not None:
                raise StateConflict("Append a version using the existing submission.")
            record = Submission.objects.create(
                assessment_item=item, module_enrollment=roster, submitted_at=now
            )
        elif record is None or record.pk != existing.pk:
            raise StateConflict("The submission changed.")
        last_sequence = (
            record.versions.order_by("-sequence").values_list("sequence", flat=True).first()
        )
        version = SubmissionVersion.objects.create(
            submission=record,
            sequence=(last_sequence or 0) + 1,
            submitted_at=now,
            text=payload.text,
            links=payload.links,
            idempotency_key=key,
            payload_hash=fingerprint,
        )
        version.files.set([batch.save(file) for file in payload.files])
        if last_sequence is not None:
            record.submitted_at = now
            record.save(update_fields=["submitted_at"])
        return version, True


def attach(item: AssessmentItem, actor: User, file: CheckedUpload) -> PrivateFile:
    scan(file)
    with atomic_upload() as batch:
        require_draft(lock_plan(item.category.assessment_plan, actor))
        saved = batch.save(file)
        Attachment.objects.create(assessment_item=item, file=saved)
        return saved


@transaction.atomic
def save_extension(
    item: AssessmentItem,
    actor: User,
    roster: ModuleEnrollment,
    ends_at: datetime | None,
    reason: str | None,
    extension: Extension | None = None,
) -> Extension:
    plan = lock_plan(item.category.assessment_plan, actor)
    item = AssessmentItem.objects.select_for_update().get(pk=item.pk)
    if (
        plan.state != AssessmentPlan.State.PUBLISHED
        or not item.published_at
        or item.closed_at
        or item.completed_at
        or not item.submission_types
    ):
        raise StateConflict("Extensions require a published item that accepts online submissions.")
    if roster.module_offering_id != plan.module_offering_id:
        raise StateConflict("Choose a roster entry in this item's offering.")
    current = Extension.objects.filter(assessment_item=item, module_enrollment=roster).first()
    if extension is None and current is not None:
        raise StateConflict("An extension already exists for this student.")
    deadline = ends_at if ends_at is not None else current.ends_at if current else item.ends_at
    if (
        deadline <= item.ends_at
        or deadline <= timezone.now()
        or deadline > plan.module_offering.academic_period.ends_at
        or (current and deadline < current.ends_at)
    ):
        raise StateConflict(
            "Provide a future deadline within the academic period without shortening the window."
        )
    explanation = reason if reason is not None else current.reason if current else ""
    saved = current or Extension(assessment_item=item, module_enrollment=roster)
    saved.ends_at = deadline
    saved.reason = explanation
    saved.save()
    change = ExtensionChange.objects.create(
        extension=saved, actor=actor, ends_at=deadline, reason=explanation
    )
    notify(
        [roster.semester_enrollment.student_id],
        f"extension:{change.pk}",
        "Assessment deadline extended",
        item.title,
    )
    return saved
