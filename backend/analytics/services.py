from decimal import Decimal, localcontext
from fractions import Fraction
from statistics import median
from typing import Any
from uuid import UUID

from django.db.models import QuerySet
from rest_framework import serializers

from assessments.models import AssessmentItem, AssessmentPlan
from marking.models import Mark
from submissions.models import Submission
from teaching.models import ModuleEnrollment, ModuleOffering

from .models import PerformanceTarget


def as_decimal(ratio: Fraction) -> Decimal:
    with localcontext() as context:
        context.prec = 38
        return Decimal(ratio.numerator) / Decimal(ratio.denominator)


def percentage(numerator: Fraction | int, denominator: Fraction | int) -> str | None:
    if not denominator:
        return None
    return format(as_decimal(Fraction(numerator, denominator) * 100), ".2f")


def active_items(offering: ModuleOffering) -> QuerySet[AssessmentItem]:
    return AssessmentItem.objects.filter(
        category__assessment_plan__module_offering=offering,
        category__assessment_plan__state__in=(
            AssessmentPlan.State.PUBLISHED,
            AssessmentPlan.State.COMPLETED,
        ),
        published_at__isnull=False,
    ).order_by("starts_at", "pk")


def contribution_for(mark: Mark) -> Fraction:
    raw = mark.released_raw_mark
    if raw is None:
        raise RuntimeError("A released graded mark is missing its raw value.")
    item = mark.assessment_item
    return Fraction(raw) * Fraction(item.allocated_mark) / Fraction(item.raw_max_mark)


def module_progress(enrollment: ModuleEnrollment) -> dict[str, Any]:
    offering = enrollment.module_offering
    plan = AssessmentPlan.objects.filter(
        module_offering=offering,
        state__in=(AssessmentPlan.State.PUBLISHED, AssessmentPlan.State.COMPLETED),
    ).first()
    planned = Fraction(plan.allocated_mark) if plan else Fraction(0)
    items = list(active_items(offering))
    marks = (
        Mark.objects.filter(
            assessment_item__in=items,
            module_enrollment=enrollment,
            released_status=Mark.Status.GRADED,
            released_at__isnull=False,
        )
        .select_related("assessment_item")
        .order_by("assessment_item__starts_at", "assessment_item_id")
    )
    submitted = set(
        Submission.objects.filter(
            assessment_item__in=items,
            module_enrollment=enrollment,
        ).values_list("assessment_item_id", flat=True)
    )
    contributions = [(mark, contribution_for(mark)) for mark in marks]
    target = (
        PerformanceTarget.objects.filter(
            module_offering=offering,
            student_id=enrollment.semester_enrollment.student_id,
        )
        .values_list("target_percentage", flat=True)
        .first()
    )
    total = sum((earned for _, earned in contributions), Fraction(0))
    graded = sum(
        (Fraction(mark.assessment_item.allocated_mark) for mark, _ in contributions), Fraction(0)
    )
    online = {item.pk for item in items if item.submission_types}
    completed = submitted | {mark.assessment_item_id for mark, _ in contributions}
    achievement = percentage(total, graded)
    return {
        "module_offering_id": str(offering.pk),
        "offering_label": str(offering),
        "earned": format(as_decimal(total), "f"),
        "graded_allocation": format(as_decimal(graded), "f"),
        "planned_allocation": format(as_decimal(planned), "f"),
        "current_achievement": achievement,
        "earned_progress": percentage(total, planned),
        "completed_items": len(completed),
        "planned_items": len(items),
        "submitted_items": len(submitted & online),
        "online_items": len(online),
        "completion": percentage(len(completed), len(items)),
        "submission_rate": percentage(len(submitted & online), len(online)),
        "target_percentage": format(target, ".2f") if target is not None else None,
        "target_gap": format(target - Decimal(achievement), ".2f")
        if target is not None and achievement
        else None,
        "trend": [
            {
                "item_id": str(mark.assessment_item_id),
                "title": mark.assessment_item.title,
                "starts_at": serializers.DateTimeField().to_representation(
                    mark.assessment_item.starts_at
                ),
                "contribution": format(as_decimal(value), "f"),
                "allocated_mark": format(mark.assessment_item.allocated_mark, "f"),
            }
            for mark, value in contributions
        ],
    }


def module_analytics(offering: ModuleOffering) -> dict[str, Any]:
    items = list(active_items(offering))
    expected = len(items)
    allocation = sum((Fraction(item.allocated_mark) for item in items), Fraction(0))
    grades = Mark.objects.filter(
        assessment_item__in=items,
        module_enrollment__module_offering=offering,
        released_at__isnull=False,
        released_status=Mark.Status.GRADED,
    ).select_related("assessment_item")
    totals: dict[UUID, list[Fraction]] = {}
    for mark in grades.iterator():
        totals.setdefault(mark.module_enrollment_id, []).append(contribution_for(mark))
    cohort = [sum(values, Fraction(0)) for values in totals.values() if len(values) == expected]
    return {
        "scope_id": str(offering.pk),
        "offering_label": str(offering),
        "student_count": offering.roster.count(),
        "comparable_item_count": expected,
        "graded_count": len(cohort),
        "mean": percentage(sum(cohort, Fraction(0)), allocation * len(cohort)) if cohort else None,
        "median": percentage(median(cohort), allocation) if cohort else None,
    }
