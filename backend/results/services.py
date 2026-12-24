from decimal import Decimal, localcontext
from fractions import Fraction
from typing import Any, Literal

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from academics.models import AcademicPeriod
from accounts.models import User
from assessments.models import AssessmentItem, AssessmentPlan
from assessments.services import lock_offering
from common.api import StateConflict
from marking.models import Mark
from notifications.inbox import notify
from teaching.models import ModuleOffering

from .models import Readiness, ResultSheet, ReviewEvent, ReviewSnapshot

FROZEN_STATES = (ResultSheet.State.SUBMITTED, ResultSheet.State.VERIFIED, ResultSheet.State.LOCKED)


def invalidate_ready(offering: ModuleOffering) -> None:
    sheet = (
        ResultSheet.objects.select_for_update()
        .filter(module_offering=offering, status__in=["DRAFT", "RETURNED"])
        .first()
    )
    if sheet:
        sheet.approvals.filter(cleared_at__isnull=True).update(cleared_at=timezone.now())
        sheet.revision += 1
        sheet.save(update_fields=["revision"])


def assert_roster_mutable(offering: ModuleOffering) -> None:
    if ResultSheet.objects.filter(module_offering=offering, status__in=FROZEN_STATES).exists():
        raise StateConflict("This offering's result evidence is under review or locked.")


@transaction.atomic
def open_draft(offering: ModuleOffering, actor: User) -> tuple[ResultSheet, bool]:
    locked = lock_offering(offering.pk, actor)
    sheet, created = ResultSheet.objects.get_or_create(module_offering=locked)
    if created:
        ReviewEvent.objects.create(
            sheet=sheet, actor=actor, status=sheet.status, revision=sheet.revision
        )
    return sheet, created


def build_evidence(offering: ModuleOffering) -> tuple[AssessmentPlan, list[dict[str, Any]]]:
    plan = AssessmentPlan.objects.filter(
        module_offering=offering, state=AssessmentPlan.State.PUBLISHED
    ).first()
    if plan is None:
        raise StateConflict("Publish an assessment plan before submitting result evidence.")
    items = list(AssessmentItem.objects.filter(category__assessment_plan=plan).order_by("pk"))
    if not items or any(not item.completed_at for item in items):
        raise StateConflict("Complete every assessment item before submitting.")
    roster = offering.roster.select_related("semester_enrollment__student").order_by(
        "semester_enrollment__roll_number", "pk"
    )
    if not roster.exists():
        raise StateConflict("The offering must have a roster.")
    marks = {
        (mark.module_enrollment_id, mark.assessment_item_id): mark
        for mark in Mark.objects.filter(assessment_item__in=items, module_enrollment__in=roster)
    }
    records = []
    for entry in roster:
        total = Fraction(0)
        evidence = []
        for item in items:
            mark = marks.get((entry.pk, item.pk))
            if mark is None or mark.status != Mark.Status.GRADED or mark.raw_mark is None:
                raise StateConflict(
                    "Every roster entry must have a graded value on every completed item."
                )
            weighted = (
                Fraction(mark.raw_mark)
                * Fraction(item.allocated_mark)
                / Fraction(item.raw_max_mark)
            )
            total += weighted
            evidence.append(
                {
                    "assessment_item_id": str(item.pk),
                    "title": item.title,
                    "mark_id": str(mark.pk),
                    "raw_mark": format(mark.raw_mark, "f"),
                    "raw_max_mark": format(item.raw_max_mark, "f"),
                    "allocation": format(item.allocated_mark, "f"),
                    "exact_contribution": f"{weighted.numerator}/{weighted.denominator}",
                }
            )
        with localcontext() as context:
            context.prec = 38
            display_total = format(Decimal(total.numerator) / Decimal(total.denominator), "f")
        student = entry.semester_enrollment.student
        records.append(
            {
                "module_enrollment_id": str(entry.pk),
                "roll_number": entry.semester_enrollment.roll_number,
                "section": entry.semester_enrollment.section,
                "program_code": entry.semester_enrollment.program_code,
                "student_name": student.get_full_name() or student.username,
                "allocation": format(plan.allocated_mark, "f"),
                "total": display_total,
                "exact_total": f"{total.numerator}/{total.denominator}",
                "evidence": evidence,
            }
        )
    return plan, records


Action = Literal["submit", "return", "verify", "lock"]


@transaction.atomic
def transition(
    sheet: ResultSheet,
    actor: User,
    action: Action,
    revision: int,
    reason: str = "",
    withdraw: bool = False,
) -> ResultSheet:
    candidate = sheet.module_offering
    if action == "submit":
        offering = lock_offering(candidate.pk, actor)
    else:
        AcademicPeriod.objects.select_for_update().get(pk=candidate.academic_period_id)
        offering = get_object_or_404(ModuleOffering.objects.select_for_update(), pk=candidate.pk)
    sheet = ResultSheet.objects.select_for_update().get(pk=sheet.pk)
    if sheet.revision != revision:
        raise StateConflict("The result sheet changed. Reload it before continuing.")
    allowed, next_status = {
        "submit": (
            (ResultSheet.State.DRAFT, ResultSheet.State.RETURNED),
            ResultSheet.State.SUBMITTED,
        ),
        "return": ((ResultSheet.State.SUBMITTED,), ResultSheet.State.RETURNED),
        "verify": ((ResultSheet.State.SUBMITTED,), ResultSheet.State.VERIFIED),
        "lock": ((ResultSheet.State.VERIFIED,), ResultSheet.State.LOCKED),
    }[action]
    if sheet.status not in allowed:
        raise StateConflict("The result sheet is not in the state required for this action.")
    approvals = sheet.approvals.filter(cleared_at__isnull=True)
    if action == "submit":
        mine = approvals.filter(actor=actor)
        if withdraw:
            if not mine.update(cleared_at=timezone.now()):
                raise StateConflict("No active approval to withdraw.")
            return sheet
        plan, evidence = build_evidence(offering)
        if offering.teachers.filter(lecturer__is_active=False).exists():
            raise StateConflict("An assigned lecturer is inactive. Reconcile the teaching team.")
        if not mine.exists():
            approval = Readiness.objects.create(sheet=sheet, actor=actor, revision=revision)
            remaining = set(offering.teachers.values_list("lecturer_id", flat=True)) - set(
                approvals.values_list("actor_id", flat=True)
            )
            if remaining:
                notify(remaining, f"ready:{approval.pk}", "Result review requested", str(offering))
                return sheet
        else:
            return sheet
    elif action == "return":
        approvals.update(cleared_at=timezone.now())
    sheet.status = next_status
    sheet.revision += 1
    sheet.return_reason = reason
    if action == "submit":
        ReviewSnapshot.objects.create(
            sheet=sheet,
            plan=plan,
            sheet_revision=sheet.revision,
            recorded_at=timezone.now(),
            records=evidence,
        )
    elif action == "lock":
        snapshot = sheet.snapshots.select_related("plan").latest("sheet_revision")
        snapshot.plan.state = AssessmentPlan.State.COMPLETED
        snapshot.plan.save(update_fields=["state"])
    sheet.save(update_fields=["status", "revision", "return_reason"])
    ReviewEvent.objects.create(
        sheet=sheet,
        actor=actor,
        status=sheet.status,
        revision=sheet.revision,
        reason=reason,
    )
    if action == "submit":
        recipients = User.objects.filter(
            role__in=[User.Role.STUDENT_AFFAIRS, User.Role.ADMIN]
        ).values_list("pk", flat=True)
    else:
        recipients = User.objects.filter(teachingassignment__module_offering=offering).values_list(
            "pk", flat=True
        )
    notify(
        recipients,
        f"review:{sheet.pk}:{sheet.revision}",
        "Result sheet updated",
        f"{offering} · {sheet.get_status_display()}",
    )
    return sheet
