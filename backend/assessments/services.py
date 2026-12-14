from decimal import Decimal
from typing import Any
from uuid import UUID

from django.db import transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from academics.models import AcademicPeriod
from accounts.models import User
from common.api import StateConflict
from notifications.inbox import notify
from submissions.models import Attachment
from teaching.models import ModuleOffering

from .models import AssessmentCategory, AssessmentChange, AssessmentItem, AssessmentPlan


def lock_offering(offering_id: UUID, actor: User) -> ModuleOffering:
    candidate = get_object_or_404(ModuleOffering, pk=offering_id)
    AcademicPeriod.objects.select_for_update().get(pk=candidate.academic_period_id)
    offering = get_object_or_404(ModuleOffering.objects.select_for_update(), pk=offering_id)
    if not ModuleOffering.objects.filter(
        pk=offering.pk, teaching_assignment__lecturer=actor
    ).exists():
        raise NotFound()
    return offering


def lock_plan(plan: AssessmentPlan, actor: User) -> AssessmentPlan:
    lock_offering(plan.module_offering_id, actor)
    return AssessmentPlan.objects.select_for_update().get(pk=plan.pk)


def require_draft(plan: AssessmentPlan) -> None:
    if plan.state != AssessmentPlan.State.DRAFT:
        raise StateConflict("Only a draft assessment plan can be edited.")


@transaction.atomic
def start_plan(offering: ModuleOffering, mark: Decimal, actor: User) -> AssessmentPlan:
    lock_offering(offering.pk, actor)
    if AssessmentPlan.objects.filter(module_offering=offering).exists():
        raise StateConflict("Use the revision action for an existing plan.")
    return AssessmentPlan.objects.create(module_offering=offering, allocated_mark=mark)


def unused(plan: AssessmentPlan) -> bool:
    return (
        not AssessmentItem.objects.filter(category__assessment_plan=plan)
        .filter(published_at__isnull=False, starts_at__lte=timezone.now())
        .exists()
    )


def validate_tree(plan: AssessmentPlan) -> None:
    categories = list(plan.categories.annotate(total=Sum("assessment_items__allocated_mark")))
    if (
        not categories
        or sum((category.allocated_mark for category in categories), Decimal(0))
        != plan.allocated_mark
    ):
        raise StateConflict("Category allocations must equal the plan allocation.")
    if any(category.total != category.allocated_mark for category in categories):
        raise StateConflict("Item allocations must equal their category allocations.")
    period = plan.module_offering.academic_period
    if (
        AssessmentItem.objects.filter(category__assessment_plan=plan)
        .exclude(starts_at__gte=period.starts_at, ends_at__lte=period.ends_at)
        .exists()
    ):
        raise StateConflict("All assessment dates must still fall within the offering period.")


@transaction.atomic
def publish_plan(plan: AssessmentPlan, actor: User) -> AssessmentPlan:
    plan = lock_plan(plan, actor)
    if plan.state == AssessmentPlan.State.PUBLISHED:
        return plan
    require_draft(plan)
    validate_tree(plan)
    previous = plan.revised_from
    if previous is not None:
        if previous.state != AssessmentPlan.State.PUBLISHED or not unused(previous):
            raise StateConflict("The published revision is already in use.")
        previous.state = AssessmentPlan.State.SUPERSEDED
        previous.save(update_fields=["state"])
    plan.state = AssessmentPlan.State.PUBLISHED
    plan.save(update_fields=["state"])
    AssessmentChange.objects.create(plan=plan, actor=actor, action="PUBLISH_PLAN")
    return plan


@transaction.atomic
def revise_plan(plan: AssessmentPlan, actor: User, reason: str) -> AssessmentPlan:
    plan = lock_plan(plan, actor)
    if plan.state != AssessmentPlan.State.PUBLISHED or not unused(plan):
        raise StateConflict("A revision requires a published plan whose items have not opened.")
    if AssessmentPlan.objects.filter(
        module_offering_id=plan.module_offering_id, state="DRAFT"
    ).exists():
        raise StateConflict("A draft revision already exists.")
    revision = AssessmentPlan.objects.create(
        module_offering_id=plan.module_offering_id,
        revised_from=plan,
        revision=plan.revision + 1,
        allocated_mark=plan.allocated_mark,
    )
    for category in plan.categories.prefetch_related("assessment_items__attachments"):
        new_category = AssessmentCategory.objects.create(
            assessment_plan=revision, title=category.title, allocated_mark=category.allocated_mark
        )
        originals = list(category.assessment_items.all())
        copies = AssessmentItem.objects.bulk_create(
            [
                AssessmentItem(
                    category=new_category,
                    title=item.title,
                    description=item.description,
                    instructions=item.instructions,
                    delivery_mode=item.delivery_mode,
                    submission_types=item.submission_types,
                    raw_max_mark=item.raw_max_mark,
                    allocated_mark=item.allocated_mark,
                    starts_at=item.starts_at,
                    ends_at=item.ends_at,
                )
                for item in originals
            ]
        )
        Attachment.objects.bulk_create(
            [
                Attachment(assessment_item=copy, file_id=attachment.file_id)
                for original, copy in zip(originals, copies, strict=True)
                for attachment in original.attachments.all()
            ]
        )
    AssessmentChange.objects.create(plan=revision, actor=actor, action="REVISE_PLAN", reason=reason)
    return revision


def validate_item(
    fields: dict[str, Any], plan: AssessmentPlan, existing: AssessmentItem | None
) -> None:
    def value(name: str) -> Any:
        return fields[name] if name in fields else getattr(existing, name)

    start, end = value("starts_at"), value("ends_at")
    if start >= end:
        raise ValidationError({"ends_at": "The end must be after the start."})
    period = plan.module_offering.academic_period
    if start < period.starts_at or end > period.ends_at:
        raise ValidationError({"starts_at": "The time window must fit within the offering period."})
    if (value("delivery_mode") == AssessmentItem.Mode.IN_PERSON) == bool(value("submission_types")):
        raise ValidationError(
            {"submission_types": "Use submission types only for online or hybrid work."}
        )


@transaction.atomic
def transition_item(item: AssessmentItem, actor: User, action: str) -> AssessmentItem:
    plan = lock_plan(item.category.assessment_plan, actor)
    if plan.state != AssessmentPlan.State.PUBLISHED:
        raise StateConflict("This item is not on the active published plan.")
    item = AssessmentItem.objects.select_for_update().get(pk=item.pk)
    now = timezone.now()
    state = item.state_at(now)
    if action == "publish":
        if item.published_at is not None:
            return item
        if item.ends_at <= now:
            raise StateConflict("This assessment window has expired.")
        validate_item({}, plan, item)
        item.published_at = now
        item.save(update_fields=["published_at"])
        notify(
            plan.module_offering.roster.values_list("semester_enrollment__student_id", flat=True),
            f"assessment-published:{item.pk}",
            "Assessment published",
            item.title,
        )
    else:
        if state == AssessmentItem.State.CLOSED:
            return item
        if state != AssessmentItem.State.OPEN:
            raise StateConflict("Only an open assessment item can be closed.")
        item.closed_at = now
        item.save(update_fields=["closed_at"])
    AssessmentChange.objects.create(
        plan=plan, item=item, actor=actor, action=f"{action.upper()}_ITEM"
    )
    return item
