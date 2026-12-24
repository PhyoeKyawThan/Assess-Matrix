from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from accounts.models import User
from assessments.models import AssessmentChange, AssessmentItem, AssessmentPlan
from assessments.services import lock_plan
from common.api import StateConflict
from notifications.inbox import notify
from results.services import assert_roster_mutable, invalidate_ready
from teaching.models import ModuleEnrollment

from .models import Mark, MarkChange


@dataclass(frozen=True)
class Entry:
    roster_id: UUID
    status: str
    raw_mark: Decimal | None
    reason: str = ""


def lock_item(item: AssessmentItem, actor: User, revision: int) -> AssessmentItem:
    plan = lock_plan(item.category.assessment_plan, actor)
    if plan.state != AssessmentPlan.State.PUBLISHED:
        raise StateConflict("Marks can be changed only on an active published plan.")
    assert_roster_mutable(plan.module_offering)
    item = AssessmentItem.objects.select_for_update().get(pk=item.pk)
    if item.mark_revision != revision:
        raise StateConflict("The markbook has changed. Reload it before writing.")
    if not item.published_at or item.starts_at > timezone.now():
        raise StateConflict("The assessment must be published and started before grading.")
    return item


def bump(item: AssessmentItem, *fields: str) -> None:
    invalidate_ready(item.category.assessment_plan.module_offering)
    item.mark_revision += 1
    item.save(update_fields=["mark_revision", *fields])


def state(mark: Mark, *, released: bool = False) -> dict[str, Any]:
    raw = mark.released_raw_mark if released else mark.raw_mark
    return {
        "status": mark.released_status if released else mark.status,
        "raw_mark": format(raw, ".4f") if raw is not None else None,
        "comment": mark.released_comment if released else mark.comment,
    }


@transaction.atomic
def record_marks(
    item: AssessmentItem,
    actor: User,
    revision: int,
    entries: list[Entry],
) -> tuple[AssessmentItem, list[Mark]]:
    item = lock_item(item, actor, revision)
    roster_ids = {entry.roster_id for entry in entries}
    offering_id = item.category.assessment_plan.module_offering_id
    if len(roster_ids) != len(entries):
        raise ValidationError({"marks": "Enter each roster entry at most once."})
    matching = ModuleEnrollment.objects.filter(pk__in=roster_ids, module_offering_id=offering_id)
    if matching.count() != len(entries):
        raise ValidationError({"marks": "All rows must belong to this assessment's roster."})
    existing = {
        mark.module_enrollment_id: mark
        for mark in item.marks.filter(module_enrollment_id__in=roster_ids)
    }
    saved: list[Mark] = []
    changed = False
    for entry in entries:
        if entry.raw_mark is not None and entry.raw_mark > item.raw_max_mark:
            raise ValidationError({"raw_mark": "The raw mark exceeds the assessment maximum."})
        mark = existing.get(entry.roster_id)
        previous = state(mark) if mark else {}
        if mark is None:
            mark = Mark(assessment_item=item, module_enrollment_id=entry.roster_id)
        if (mark.status, mark.raw_mark) != (entry.status, entry.raw_mark):
            if mark.released_at and not entry.reason:
                raise ValidationError({"reason": "Explain the correction to this released mark."})
            mark.status = entry.status
            mark.raw_mark = entry.raw_mark
            mark.save()
            MarkChange.objects.create(
                mark=mark,
                actor=actor,
                action="GRADE",
                previous=previous,
                current=state(mark),
                reason=entry.reason,
            )
            changed = True
        saved.append(mark)
    if changed:
        bump(item)
    return item, saved


@transaction.atomic
def record_feedback(
    mark: Mark,
    actor: User,
    revision: int,
    comment: str,
    reason: str,
) -> tuple[AssessmentItem, Mark]:
    item = lock_item(mark.assessment_item, actor, revision)
    mark = Mark.objects.get(pk=mark.pk)
    if mark.comment != comment:
        if mark.released_at and not reason:
            raise ValidationError({"reason": "Explain the correction to this released feedback."})
        previous = state(mark)
        mark.comment = comment
        mark.save(update_fields=["comment"])
        MarkChange.objects.create(
            mark=mark,
            actor=actor,
            action="FEEDBACK",
            previous=previous,
            current=state(mark),
            reason=reason,
        )
        bump(item)
    return item, mark


def require_all_marks(item: AssessmentItem) -> None:
    roster = item.category.assessment_plan.module_offering.roster.all()
    if not roster.exists() or roster.exclude(marks__assessment_item=item).exists():
        raise StateConflict("Record a status for every student in a nonempty offering roster.")


@transaction.atomic
def complete_item(item: AssessmentItem, actor: User, revision: int) -> AssessmentItem:
    item = lock_item(item, actor, revision)
    if item.completed_at:
        return item
    now = timezone.now()
    if item.state_at(now) != AssessmentItem.State.CLOSED:
        raise StateConflict("Close the assessment before completing it.")
    if not item.closed_at and item.extensions.filter(ends_at__gt=now).exists():
        raise StateConflict("An individual submission deadline is still open.")
    require_all_marks(item)
    item.completed_at = now
    bump(item, "completed_at")
    AssessmentChange.objects.create(
        plan=item.category.assessment_plan, item=item, actor=actor, action="COMPLETE_ITEM"
    )
    return item


@transaction.atomic
def release_item(item: AssessmentItem, actor: User, revision: int) -> AssessmentItem:
    item = lock_item(item, actor, revision)
    if not item.completed_at:
        raise StateConflict("Complete the assessment item before releasing marks.")
    require_all_marks(item)
    now = timezone.now()
    pending = [mark for mark in item.marks.all() if mark.awaiting_release]
    changes = []
    for mark in pending:
        previous = state(mark, released=True) if mark.released_at else {}
        mark.released_at = now
        mark.released_status = mark.status
        mark.released_raw_mark = mark.raw_mark
        mark.released_comment = mark.comment
        changes.append(
            MarkChange(
                mark=mark,
                actor=actor,
                action="RELEASE",
                previous=previous,
                current=state(mark, released=True),
            )
        )
    if pending:
        Mark.objects.bulk_update(
            pending, ["released_at", "released_status", "released_raw_mark", "released_comment"]
        )
        MarkChange.objects.bulk_create(changes)
        bump(item)
        notify(
            item.category.assessment_plan.module_offering.roster.filter(
                marks__in=pending
            ).values_list("semester_enrollment__student_id", flat=True),
            f"marks-released:{item.pk}:{item.mark_revision}",
            "Assessment marks released",
            item.title,
        )
    return item
