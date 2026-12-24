from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from academics.models import AcademicPeriod
from accounts.models import User
from analytics.models import PerformanceTarget
from common.api import StateConflict
from curriculum.models import Module, ModuleProgram, Program
from results.services import assert_roster_mutable, invalidate_ready
from teaching.cohorts import normalize_section
from teaching.models import ModuleEnrollment
from teaching.services import assert_assignable, placement_offerings

from .models import ProgramEnrollment, ProgressionDecision, SemesterEnrollment


def validate_program_semester(program_code: str, semester: int) -> None:
    if program_code not in ModuleProgram.values:
        raise ValidationError({"program_code": "Select CS, CT, or CST."})
    if (semester <= 2) != (program_code == ModuleProgram.CST):
        raise ValidationError(
            {"program_code": "CST is for semesters 1 and 2; CS or CT from semester 3."}
        )


@transaction.atomic
def place_student(
    *,
    student: User,
    academic_period: AcademicPeriod,
    program_code: str,
    semester: int,
    roll_number: str,
    section: str = "",
) -> SemesterEnrollment:
    academic_period = AcademicPeriod.objects.select_for_update().get(pk=academic_period.pk)
    student = User.objects.select_for_update().get(pk=student.pk)
    if not student.is_active or student.role != User.Role.STUDENT:
        raise ValidationError({"student_id": "Select an active student."})
    if not 1 <= semester <= 10:
        raise ValidationError({"semester": "Select a semester from 1 to 10."})
    validate_program_semester(program_code, semester)

    section = normalize_section(section)
    existing = SemesterEnrollment.objects.filter(
        student=student, academic_period=academic_period
    ).first()
    if existing:
        if (
            existing.program_code,
            existing.semester,
            existing.roll_number,
            existing.section,
        ) == (program_code, semester, roll_number, section):
            return existing
        raise StateConflict("This student already has a different placement in this term.")
    offerings = placement_offerings(academic_period, semester, program_code, section)
    for offering in offerings:
        assert_roster_mutable(offering)
        invalidate_ready(offering)
    program, _ = Program.objects.get_or_create(code=program_code, defaults={"name": program_code})
    history, _ = ProgramEnrollment.objects.get_or_create(student=student, program=program)
    placement = SemesterEnrollment.objects.create(
        student=student,
        program_enrollment=history,
        academic_period=academic_period,
        program_code=program_code,
        semester=semester,
        roll_number=roll_number,
        section=section,
    )
    ModuleEnrollment.objects.bulk_create(
        [
            ModuleEnrollment(semester_enrollment=placement, module_offering=offering)
            for offering in offerings
        ]
    )
    return placement


@transaction.atomic
def apply_progression(
    decision: ProgressionDecision,
    *,
    target_period: AcademicPeriod,
    roll_number: str,
    actor: User,
    target_program_code: str | None = None,
    target_section: str = "",
) -> SemesterEnrollment:
    target_period = AcademicPeriod.objects.select_for_update().get(pk=target_period.pk)
    decision = (
        ProgressionDecision.objects.select_for_update()
        .select_related("semester_enrollment__academic_period", "semester_enrollment__student")
        .get(pk=decision.pk)
    )
    source = decision.semester_enrollment
    selected_program = target_program_code or source.program_code
    next_semester = source.semester + 1

    if decision.applied_enrollment_id:
        placement = decision.applied_enrollment
        if placement is None:
            raise RuntimeError("The applied decision is missing its enrollment.")
        if (
            placement.academic_period_id,
            placement.program_code,
            placement.semester,
            placement.roll_number,
            placement.section,
        ) != (target_period.pk, selected_program, next_semester, roll_number, target_section):
            raise StateConflict("This decision was already applied to a different placement.")
        return placement
    if not decision.eligible:
        raise StateConflict("The external decision does not authorize progression.")
    if target_period.starts_at < source.academic_period.ends_at:
        raise ValidationError({"target_period_id": "Select a period after the source period."})
    if next_semester > 10:
        raise ValidationError({"target_period_id": "There is no later semester in this program."})
    if source.program_code == ModuleProgram.CST and source.semester == 2:
        if selected_program not in (ModuleProgram.CS, ModuleProgram.CT):
            raise ValidationError({"target_program_code": "Choose CS or CT after CST semester 2."})
    elif selected_program != source.program_code:
        raise ValidationError(
            {"target_program_code": "This placement must continue in its program."}
        )
    validate_program_semester(selected_program, next_semester)
    placement = place_student(
        student=source.student,
        academic_period=target_period,
        program_code=selected_program,
        semester=next_semester,
        section=target_section,
        roll_number=roll_number,
    )
    decision.applied_enrollment = placement
    decision.applied_at = timezone.now()
    decision.applied_by = actor
    decision.save(update_fields=["applied_enrollment", "applied_at", "applied_by"])
    return placement


@transaction.atomic
def correct_section(
    placement: SemesterEnrollment, expected_section: str, section: str
) -> SemesterEnrollment:
    period = AcademicPeriod.objects.select_for_update().get(pk=placement.academic_period_id)
    placement = SemesterEnrollment.objects.select_for_update().get(pk=placement.pk)
    section = normalize_section(section)
    if placement.section == section:
        return placement
    if placement.section != expected_section:
        raise StateConflict("The section has changed. Reload the placement.")
    previous = list(
        ModuleEnrollment.objects.filter(semester_enrollment=placement).select_related(
            "module_offering"
        )
    )
    if PerformanceTarget.objects.filter(
        student=placement.student, module_offering_id__in=[e.module_offering_id for e in previous]
    ).exists():
        raise StateConflict("Resolve the student's performance targets before moving sections.")
    destinations = placement_offerings(
        period,
        placement.semester,
        placement.program_code,
        section,
        placement.pk,
    )
    placement.section = section
    placement.save(update_fields=["section"])
    by_module = {o.module_id: o for o in destinations}
    for offering in destinations:
        assert_assignable(offering)
    for row in previous:
        assert_assignable(row.module_offering)
        if row.module_offering.module_id not in by_module:
            raise StateConflict("Reconcile the existing roster before moving the student.")
        row.module_offering = by_module[row.module_offering.module_id]
        row.save(update_fields=["module_offering"])
    for offering in destinations:
        ModuleEnrollment.objects.get_or_create(
            semester_enrollment=placement, module_offering=offering
        )
    return placement
