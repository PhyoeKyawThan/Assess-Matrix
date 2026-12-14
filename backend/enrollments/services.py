from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from academics.models import AcademicPeriod, Section
from accounts.models import User
from common.api import StateConflict
from curriculum.models import PROGRAM_STAGE_ERROR, CurriculumSemester, ModuleProgram
from results.services import assert_roster_mutable
from teaching.models import ModuleEnrollment
from teaching.services import placement_offerings

from .models import ProgramEnrollment, ProgressionDecision, SemesterEnrollment


@transaction.atomic
def place_student(
    *,
    student: User,
    academic_period: AcademicPeriod,
    curriculum_semester: CurriculumSemester,
    section: Section,
    roll_number: str,
) -> SemesterEnrollment:
    AcademicPeriod.objects.select_for_update().get(pk=academic_period.pk)
    student = User.objects.select_for_update().get(pk=student.pk)
    if not student.is_active or student.role != User.Role.STUDENT:
        raise ValidationError({"student_id": "Select an active student."})
    if section.academic_period_id != academic_period.pk:
        raise ValidationError({"section_id": "The section must belong to the selected period."})
    if section.curriculum_semester_id != curriculum_semester.pk:
        raise ValidationError({"section_id": "The section must belong to the selected stage."})
    if not curriculum_semester.matches_program:
        raise ValidationError({"curriculum_semester_id": PROGRAM_STAGE_ERROR})

    offerings = placement_offerings(academic_period, curriculum_semester, section)
    for offering in offerings:
        assert_roster_mutable(offering)
    program_id = curriculum_semester.curriculum.program_id
    history, _ = ProgramEnrollment.objects.get_or_create(student=student, program_id=program_id)
    placement = SemesterEnrollment.objects.create(
        student=student,
        program_enrollment=history,
        academic_period=academic_period,
        curriculum_semester=curriculum_semester,
        section=section,
        roll_number=roll_number,
    )
    ModuleEnrollment.objects.bulk_create(
        [
            ModuleEnrollment(semester_enrollment=placement, module_offering=offering)
            for offering in offerings
        ]
    )
    return placement


def promotion_program_matches(source: SemesterEnrollment, target_stage: CurriculumSemester) -> bool:
    source_stage = source.curriculum_semester
    return source.program_enrollment.program_id == target_stage.curriculum.program_id or (
        source_stage.curriculum.program.code == ModuleProgram.CST
        and source_stage.number == 2
        and target_stage.curriculum.program.code in (ModuleProgram.CS, ModuleProgram.CT)
        and target_stage.number == 3
    )


@transaction.atomic
def apply_progression(
    decision: ProgressionDecision,
    *,
    target_period: AcademicPeriod,
    target_stage: CurriculumSemester,
    target_section: Section,
    roll_number: str,
    actor: User,
) -> SemesterEnrollment:
    target_period = AcademicPeriod.objects.select_for_update().get(pk=target_period.pk)
    decision = ProgressionDecision.objects.select_for_update().get(pk=decision.pk)
    if decision.applied_enrollment_id:
        placement = decision.applied_enrollment
        if placement is None:
            raise RuntimeError("The applied decision is missing its enrollment.")
        if (
            placement.academic_period_id,
            placement.curriculum_semester_id,
            placement.section_id,
            placement.roll_number,
        ) != (target_period.pk, target_stage.pk, target_section.pk, roll_number):
            raise StateConflict("This decision was already applied to a different placement.")
        return placement
    if not decision.eligible:
        raise StateConflict("The external decision does not authorize progression.")
    source = decision.semester_enrollment
    if target_period.starts_at < source.academic_period.ends_at:
        raise ValidationError({"target_period_id": "Select a period after the source period."})
    source_stage = source.curriculum_semester
    if source_stage.curriculum.program.code in ModuleProgram.values and (
        target_stage.number != source_stage.number + 1
    ):
        raise ValidationError({"target_stage_id": "Select the next semester for promotion."})
    if not promotion_program_matches(source, target_stage):
        raise ValidationError(
            {"target_stage_id": "Select the same program, or CS/CT after CST Semester 2."}
        )
    placement = place_student(
        student=source.student,
        academic_period=target_period,
        curriculum_semester=target_stage,
        section=target_section,
        roll_number=roll_number,
    )
    decision.applied_enrollment = placement
    decision.applied_at = timezone.now()
    decision.applied_by = actor
    decision.save(update_fields=["applied_enrollment", "applied_at", "applied_by"])
    return placement
