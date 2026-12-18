from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from academics.models import AcademicPeriod
from accounts.models import User
from common.api import StateConflict
from curriculum.models import Module, ModuleProgram, Program
from results.services import assert_roster_mutable
from teaching.models import ModuleEnrollment
from teaching.services import placement_offerings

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
) -> SemesterEnrollment:
    academic_period = AcademicPeriod.objects.select_for_update().get(pk=academic_period.pk)
    student = User.objects.select_for_update().get(pk=student.pk)
    if not student.is_active or student.role != User.Role.STUDENT:
        raise ValidationError({"student_id": "Select an active student."})
    if not 1 <= semester <= 10:
        raise ValidationError({"semester": "Select a semester from 1 to 10."})
    validate_program_semester(program_code, semester)

    offerings = placement_offerings(academic_period, semester)
    for offering in offerings:
        assert_roster_mutable(offering)
    program, _ = Program.objects.get_or_create(code=program_code, defaults={"name": program_code})
    history, _ = ProgramEnrollment.objects.get_or_create(student=student, program=program)
    placement = SemesterEnrollment.objects.create(
        student=student,
        program_enrollment=history,
        academic_period=academic_period,
        program_code=program_code,
        semester=semester,
        roll_number=roll_number,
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
    target_program_code: str | None,
    roll_number: str,
    actor: User,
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
        ) != (target_period.pk, selected_program, next_semester, roll_number):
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
    if not Module.objects.filter(semester=next_semester).exists():
        raise StateConflict("Add modules for the next semester before applying progression.")

    placement = place_student(
        student=source.student,
        academic_period=target_period,
        program_code=selected_program,
        semester=next_semester,
        roll_number=roll_number,
    )
    decision.applied_enrollment = placement
    decision.applied_at = timezone.now()
    decision.applied_by = actor
    decision.save(update_fields=["applied_enrollment", "applied_at", "applied_by"])
    return placement
