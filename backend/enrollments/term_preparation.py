from typing import Any, cast
from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef, QuerySet
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response

from academics.models import AcademicPeriod
from accounts.models import User
from common.api import StateConflict, StrictRequestSerializer
from curriculum.models import Module, ModuleProgram
from teaching.cohorts import SectionField, filter_cohort

from .models import SemesterEnrollment, TermPlacementReview
from .services import place_student
from .views import EnrollmentSearch, StudentAffairsScope, search_placements

Outcome = TermPlacementReview.Outcome


class TermReviewFilters(EnrollmentSearch):
    status = serializers.ChoiceField(
        choices=["UNREVIEWED", Outcome.PROMOTE, Outcome.PENDING, "ENROLLED"], required=False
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
    target_section = SectionField(required=False)
    outcome = serializers.ChoiceField(choices=[Outcome.PROMOTE, Outcome.PENDING])
    target_program_code = serializers.ChoiceField(
        choices=[ModuleProgram.CS, ModuleProgram.CT], required=False
    )

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs["outcome"] == Outcome.PENDING and (
            "target_program_code" in attrs or "target_section" in attrs
        ):
            raise serializers.ValidationError(
                "Pending reviews do not include a target program or section."
            )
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
        .select_related("student")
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
    if status == "UNREVIEWED":
        return rows.filter(~Exists(reviews))
    return rows.filter(Exists(reviews.filter(outcome=status)))


def target_program_options(row: SemesterEnrollment) -> list[str]:
    target_semester = row.semester + 1
    if target_semester > 10:
        return []
    current_program = row.program_code
    candidates: list[str]
    if row.semester == 2 and current_program == ModuleProgram.CST:
        candidates = [ModuleProgram.CS, ModuleProgram.CT]
    elif target_semester <= 2:
        candidates = [ModuleProgram.CST]
    else:
        candidates = [current_program]
    mapped = [
        module
        for module in Module.objects.filter(semester=target_semester)
        if any(code in module.program_codes for code in candidates)
    ]
    return [
        code
        for code in candidates
        if any(code in module.program_codes for module in mapped)
    ]


def preview_row(
    row: SemesterEnrollment,
    review: TermPlacementReview | None,
    enrollment: UUID | None,
) -> dict[str, Any]:
    return {
        "source_enrollment_id": str(row.pk),
        "student_name": row.student.get_full_name() or row.student.username,
        "username": row.student.username,
        "program": row.program_code,
        "semester": row.semester,
        "roll_number": row.roll_number,
        "section": row.section,
        "target_program_options": target_program_options(row),
        "saved_outcome": review.outcome if review else None,
        "target_enrollment_id": str(enrollment) if enrollment else None,
    }


def confirm_choice(
    row: SemesterEnrollment,
    target: AcademicPeriod,
    choice: dict[str, Any],
    actor: User,
) -> TermPlacementReview:
    outcome = choice["outcome"]
    current_program = row.program_code
    next_semester = row.semester + 1
    section = choice.get("target_section", "")
    selected_program = choice.get("target_program_code", current_program)
    options = target_program_options(row)
    if outcome == Outcome.PROMOTE and (next_semester > 10 or selected_program not in options):
        raise serializers.ValidationError("Choose a valid available next semester and program.")
    if outcome == Outcome.PROMOTE and (
        (next_semester <= 2) != (selected_program == ModuleProgram.CST)
    ):
        raise serializers.ValidationError(
            "CST is used for semesters 1 and 2; CS or CT from semester 3."
        )

    review = (
        TermPlacementReview.objects.select_related("enrollment")
        .filter(source=row, target_period=target)
        .first()
    )
    if review and review.enrollment:
        prior = review.enrollment
        if (
            review.outcome != outcome
            or outcome != Outcome.PROMOTE
            or prior.semester != next_semester
            or prior.program_code != selected_program
            or prior.section != section
        ):
            raise StateConflict("This student already has a confirmed placement.")
        return review
    existing = SemesterEnrollment.objects.filter(
        student_id=row.student_id, academic_period=target
    ).first()
    if existing:
        if outcome == Outcome.PROMOTE and (
            existing.semester != next_semester
            or existing.program_code != selected_program
            or existing.section != section
        ):
            raise StateConflict("The student already has a different placement in the target term.")
        enrollment = existing if outcome == Outcome.PROMOTE else None
    elif outcome == Outcome.PROMOTE:
        enrollment = place_student(
            student=row.student,
            academic_period=target,
            program_code=selected_program,
            semester=next_semester,
            roll_number=row.roll_number,
            section=section,
        )
    else:
        enrollment = None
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
            review = confirm_choice(rows[key], target, choice, actor)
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
    read_roles = (User.Role.ADMIN, User.Role.STUDENT_AFFAIRS)
    write_roles = read_roles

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
            filter_candidates(
                filter_cohort(candidates, request.query_params),
                target,
                filters.validated_data.get("status", ""),
            )
        )
        if page is None:
            raise RuntimeError("Term preparation requires pagination.")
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
            [preview_row(row, reviews.get(row.pk), enrollments.get(row.student_id)) for row in page]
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
            raise StateConflict("An enrollment already exists. No reviews were saved.") from exc
        return Response({"results": results})
