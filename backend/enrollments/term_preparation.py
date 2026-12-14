from typing import Any, cast
from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef, QuerySet
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response

from academics.models import AcademicPeriod, Section
from accounts.models import User
from common.api import StateConflict, StrictRequestSerializer

from .models import SemesterEnrollment, TermPlacementReview
from .services import apply_progression, place_student, promotion_program_matches
from .views import EnrollmentSearch, StudentAffairsScope, search_placements

Outcome = TermPlacementReview.Outcome


class TermReviewFilters(EnrollmentSearch):
    status = serializers.ChoiceField(
        choices=["APPROVED", "UNREVIEWED", Outcome.PENDING, Outcome.REPEAT, "ENROLLED"],
        required=False,
    )


class TermPeriods(StrictRequestSerializer):
    source_period_id = serializers.PrimaryKeyRelatedField(
        source="source_period", queryset=AcademicPeriod.objects.all()
    )
    target_period_id = serializers.PrimaryKeyRelatedField(
        source="target_period", queryset=AcademicPeriod.objects.all()
    )

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs["target_period"].starts_at < attrs["source_period"].ends_at:
            raise serializers.ValidationError({"target_period_id": "Select a later academic term."})
        return attrs


class TermChoice(StrictRequestSerializer):
    source_enrollment_id = serializers.UUIDField()
    outcome = serializers.ChoiceField(choices=Outcome.choices)
    section_id = serializers.UUIDField(required=False)
    roll_number = serializers.CharField(required=False, max_length=32)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        has_section, has_roll = "section_id" in attrs, "roll_number" in attrs
        if has_section != has_roll or (attrs["outcome"] == Outcome.PROMOTE and not has_section):
            raise serializers.ValidationError("Select a section and enter a roll number.")
        if attrs["outcome"] == Outcome.PENDING and has_section:
            raise serializers.ValidationError("Pending reviews do not create placements.")
        return attrs


class TermConfirmation(TermPeriods):
    choices: serializers.ListSerializer[Any] = serializers.ListSerializer(
        child=TermChoice(), min_length=1, max_length=100
    )

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        attrs = super().validate(attrs)
        sources = [row["source_enrollment_id"] for row in attrs["choices"]]
        if len(sources) != len(set(sources)):
            raise serializers.ValidationError({"choices": "Review each student once per batch."})
        return attrs


def term_candidates(source: AcademicPeriod, target: AcademicPeriod) -> QuerySet[SemesterEnrollment]:
    intervening = SemesterEnrollment.objects.filter(
        student_id=OuterRef("student_id"),
        academic_period__starts_at__gte=source.ends_at,
        academic_period__starts_at__lt=target.starts_at,
    )
    return (
        SemesterEnrollment.objects.filter(
            academic_period=source, student__role=User.Role.STUDENT, student__is_active=True
        )
        .filter(~Exists(intervening))
        .select_related(
            "student",
            "program_enrollment",
            "curriculum_semester__curriculum__program",
            "section",
            "progressiondecision__applied_enrollment",
        )
        .order_by("student__username", "pk")
    )


def filter_candidates(
    rows: QuerySet[SemesterEnrollment], target: AcademicPeriod, status: str
) -> QuerySet[SemesterEnrollment]:
    if not status:
        return rows
    enrolled = Exists(
        SemesterEnrollment.objects.filter(academic_period=target, student_id=OuterRef("student_id"))
    )
    if status == "ENROLLED":
        return rows.filter(enrolled)
    rows = rows.filter(~enrolled)
    reviews = TermPlacementReview.objects.filter(target_period=target, source_id=OuterRef("pk"))
    if status == "APPROVED":
        return rows.filter(
            progressiondecision__eligible=True, progressiondecision__applied_enrollment__isnull=True
        )
    if status == "UNREVIEWED":
        return rows.filter(~Exists(reviews))
    return rows.filter(Exists(reviews.filter(outcome=status)))


def term_sections(target: AcademicPeriod) -> list[Section]:
    return [
        section
        for section in Section.objects.filter(
            academic_period=target, curriculum_semester__curriculum__is_frozen=True
        )
        .select_related("curriculum_semester__curriculum__program")
        .order_by("name", "pk")
        if section.curriculum_semester.matches_program
        and section.curriculum_semester.term == target.term
    ]


def matches_placement(source: SemesterEnrollment, section: Section, outcome: str) -> bool:
    stage = section.curriculum_semester
    current = source.curriculum_semester.number
    if outcome == Outcome.PROMOTE:
        return stage.number == current + 1 and promotion_program_matches(source, stage)
    return (
        stage.number == current
        and source.program_enrollment.program_id == stage.curriculum.program_id
    )


def section_option(section: Section) -> dict[str, str]:
    stage = section.curriculum_semester
    return {
        "id": str(section.pk),
        "label": (
            f"{stage.curriculum.program.code} · Semester {stage.number} · "
            f"{section.name} · {stage.curriculum.version}"
        ),
    }


def preview_row(
    row: SemesterEnrollment,
    sections: list[Section],
    review: TermPlacementReview | None,
    enrollment: UUID | None,
) -> dict[str, Any]:
    decision = getattr(row, "progressiondecision", None)
    has_approval = bool(decision and decision.eligible and not decision.applied_enrollment_id)
    return {
        "source_enrollment_id": str(row.pk),
        "student_name": row.student.get_full_name() or row.student.username,
        "username": row.student.username,
        "program": row.curriculum_semester.curriculum.program.code,
        "semester": row.curriculum_semester.number,
        "section": row.section.name,
        "roll_number": row.roll_number,
        "approved": has_approval,
        "decision_reason": decision.reason if decision else None,
        "promotion_sections": [
            section_option(s) for s in sections if matches_placement(row, s, Outcome.PROMOTE)
        ],
        "repeat_sections": [
            section_option(s) for s in sections if matches_placement(row, s, Outcome.REPEAT)
        ],
        "saved_outcome": review.outcome if review else None,
        "target_enrollment_id": str(enrollment) if enrollment else None,
    }


def confirm_choice(
    row: SemesterEnrollment,
    target: AcademicPeriod,
    sections: dict[UUID, Section],
    choice: dict[str, Any],
    actor: User,
) -> TermPlacementReview:
    outcome = choice["outcome"]
    section = sections.get(choice["section_id"]) if "section_id" in choice else None
    roll = choice.get("roll_number")
    review = (
        TermPlacementReview.objects.select_related("enrollment")
        .filter(source=row, target_period=target)
        .first()
    )
    if review and review.enrollment:
        if (review.outcome, review.enrollment.section_id, review.enrollment.roll_number) != (
            outcome,
            choice.get("section_id"),
            roll,
        ):
            raise StateConflict("This student already has a confirmed placement.")
        return review
    if SemesterEnrollment.objects.filter(
        student_id=row.student_id, academic_period=target
    ).exists():
        raise StateConflict("This student already has an enrollment in the target term.")
    if "section_id" in choice and (section is None or not matches_placement(row, section, outcome)):
        raise serializers.ValidationError("Select a compatible section for the chosen placement.")
    enrollment = None
    if outcome == Outcome.PROMOTE:
        decision = getattr(row, "progressiondecision", None)
        if not decision or not decision.eligible:
            raise serializers.ValidationError("Record an eligible progression decision first.")
        if not section or not roll:
            raise serializers.ValidationError("Select a section and enter a roll number.")
        enrollment = apply_progression(
            decision,
            target_period=target,
            target_stage=section.curriculum_semester,
            target_section=section,
            roll_number=roll,
            actor=actor,
        )
    elif outcome == Outcome.REPEAT and section and roll:
        enrollment = place_student(
            student=row.student,
            academic_period=target,
            curriculum_semester=section.curriculum_semester,
            section=section,
            roll_number=roll,
        )
    saved, _ = TermPlacementReview.objects.update_or_create(
        source=row,
        target_period=target,
        defaults={"outcome": outcome, "enrollment": enrollment, "reviewed_by": actor},
    )
    return saved


@transaction.atomic
def confirm_terms(
    source: AcademicPeriod, target: AcademicPeriod, choices: list[dict[str, Any]], actor: User
) -> list[dict[str, Any]]:
    target = AcademicPeriod.objects.select_for_update().get(pk=target.pk)
    if target.starts_at < source.ends_at:
        raise serializers.ValidationError({"target_period_id": "Select a later academic term."})
    sections = {section.pk: section for section in term_sections(target)}
    rows = {
        row.pk: row
        for row in term_candidates(source, target).filter(
            pk__in=[choice["source_enrollment_id"] for choice in choices]
        )
    }
    results = []
    for choice in choices:
        key = choice["source_enrollment_id"]
        try:
            if key not in rows:
                raise serializers.ValidationError("This source placement is no longer eligible.")
            review = confirm_choice(rows[key], target, sections, choice, actor)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({"choices": {str(key): exc.detail}}) from exc
        results.append(
            {
                "source_enrollment_id": str(key),
                "outcome": review.outcome,
                "enrollment_id": str(review.enrollment_id) if review.enrollment_id else None,
            }
        )
    return results


@method_decorator(never_cache, name="dispatch")
class TermPreparation(StudentAffairsScope[SemesterEnrollment]):
    def get(self, request: Request) -> Response:
        params = TermPeriods(
            data={
                field: request.query_params[field]
                for field in ("source_period_id", "target_period_id")
                if field in request.query_params
            }
        )
        params.is_valid(raise_exception=True)
        source, target = (params.validated_data[key] for key in ("source_period", "target_period"))
        filters = TermReviewFilters(data=request.query_params)
        filters.is_valid(raise_exception=True)
        candidates = search_placements(
            term_candidates(source, target), filters.validated_data.get("search", "")
        )
        page = self.paginate_queryset(
            filter_candidates(candidates, target, filters.validated_data.get("status", ""))
        )
        if page is None:
            raise RuntimeError("Term preparation requires pagination.")
        sections = term_sections(target)
        reviews = {
            review.source_id: review
            for review in TermPlacementReview.objects.filter(
                target_period=target, source_id__in=[row.pk for row in page]
            )
        }
        enrollments = dict(
            SemesterEnrollment.objects.filter(
                academic_period=target, student_id__in=[row.student_id for row in page]
            ).values_list("student_id", "pk")
        )
        return self.get_paginated_response(
            [
                preview_row(row, sections, reviews.get(row.pk), enrollments.get(row.student_id))
                for row in page
            ]
        )

    def post(self, request: Request) -> Response:
        serializer = TermConfirmation(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            results = confirm_terms(
                data["source_period"],
                data["target_period"],
                data["choices"],
                cast(User, request.user),
            )
        except IntegrityError as exc:
            raise StateConflict(
                "An enrollment or roll number already exists. No reviews were saved."
            ) from exc
        return Response({"results": results})
