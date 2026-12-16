from uuid import UUID

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from academics.models import AcademicPeriod, Section
from accounts.models import User
from common.api import StateConflict
from curriculum.models import PROGRAM_STAGE_ERROR, CurriculumSemester, Module, ModuleProgram
from enrollments.models import SemesterEnrollment
from results.services import assert_roster_mutable

from .models import AcademicYearLecturer, ModuleEnrollment, ModuleOffering, TeachingAssignment


def validate_section(period: AcademicPeriod, module: Module, section: Section) -> None:
    if section.academic_period_id != period.pk:
        raise ValidationError({"section_ids": "The section must belong to the offering period."})
    stage = section.curriculum_semester
    if stage.curriculum.program.code in ModuleProgram.values:
        if not stage.matches_program:
            raise ValidationError({"section_ids": PROGRAM_STAGE_ERROR})
        if not stage.module_mappings.filter(module=module).exists():
            raise ValidationError(
                {"module_id": "Select a module in this program's curriculum semester."}
            )
        return
    matches_semester = (
        module.semester == stage.number
        if module.semester is not None
        else stage.module_mappings.filter(module=module).exists()
    )
    if not matches_semester:
        raise ValidationError({"section_ids": "The module must belong to the section's semester."})


def populate_roster(offering: ModuleOffering) -> None:
    ids = SemesterEnrollment.objects.filter(
        academic_period_id=offering.academic_period_id, section_id=offering.section_id
    ).values_list("pk", flat=True)
    ModuleEnrollment.objects.bulk_create(
        [
            ModuleEnrollment(module_offering=offering, semester_enrollment_id=placement)
            for placement in ids
        ]
    )


def create_delivery_offering(
    period: AcademicPeriod, module_id: UUID, section: Section
) -> ModuleOffering:
    # Annual updates and both paths that create offerings lock the module first.
    Module.objects.select_for_update().get(pk=module_id)
    year_assignment = AcademicYearLecturer.objects.filter(
        academic_year_id=period.academic_year_id,
        module_id=module_id,
        lecturer__is_active=True,
        lecturer__role=User.Role.LECTURER,
    ).first()
    offering = ModuleOffering.objects.create(
        academic_period=period, module_id=module_id, section=section
    )
    if year_assignment and period.ends_at > timezone.now():
        TeachingAssignment.objects.create(
            module_offering=offering,
            lecturer_id=year_assignment.lecturer_id,
            yearly_assignment=year_assignment,
        )
    populate_roster(offering)
    return offering


def placement_offerings(
    period: AcademicPeriod, stage: CurriculumSemester, section: Section
) -> list[ModuleOffering]:
    # Placement and offering writes serialize on the same academic-period row.
    existing = ModuleOffering.objects.filter(academic_period=period, section=section)
    if stage.curriculum.program.code not in ModuleProgram.values:
        return list(existing.order_by("pk"))

    module_ids = list(
        stage.module_mappings.order_by("module_id").values_list("module_id", flat=True)
    )
    if not module_ids:
        raise StateConflict("Set up the program's curriculum modules before enrolling students.")
    offerings = {row.module_id: row for row in existing.filter(module_id__in=module_ids)}
    for module_id in module_ids:
        if module_id not in offerings:
            offerings[module_id] = create_delivery_offering(period, module_id, section)
    return list(offerings.values())


@transaction.atomic
def create_offering(period: AcademicPeriod, module: Module, section: Section) -> ModuleOffering:
    period = AcademicPeriod.objects.select_for_update().get(pk=period.pk)
    module = Module.objects.select_for_update().get(pk=module.pk)
    validate_section(period, module, section)
    return create_delivery_offering(period, module.pk, section)


@transaction.atomic
def change_offering_section(offering: ModuleOffering, section: Section) -> ModuleOffering:
    period = AcademicPeriod.objects.select_for_update().get(pk=offering.academic_period_id)
    offering = ModuleOffering.objects.select_for_update().get(pk=offering.pk)
    if offering.section_id == section.pk:
        return offering
    if offering.roster.exists():
        raise StateConflict("An offering with an existing roster cannot change sections.")
    if offering.assessmentplan_set.exists():
        raise StateConflict("An offering with an assessment plan cannot change sections.")
    validate_section(period, offering.module, section)
    offering.section = section
    offering.save(update_fields=["section"])
    populate_roster(offering)
    return offering


@transaction.atomic
def ensure_roster_entry(
    offering: ModuleOffering,
    placement: SemesterEnrollment,
) -> tuple[ModuleEnrollment, bool]:
    AcademicPeriod.objects.select_for_update().get(pk=offering.academic_period_id)
    offering = ModuleOffering.objects.select_for_update().get(pk=offering.pk)
    if (offering.section_id, offering.academic_period_id) != (
        placement.section_id,
        placement.academic_period_id,
    ):
        raise ValidationError(
            {"semester_enrollment_id": "The student must belong to the offering section."}
        )
    existing = offering.roster.filter(semester_enrollment=placement).first()
    if existing:
        return existing, False
    stage = placement.curriculum_semester
    if stage.curriculum.program.code in ModuleProgram.values and not (
        stage.matches_program
        and stage.module_mappings.filter(module_id=offering.module_id).exists()
    ):
        raise ValidationError(
            {"module_offering_id": "The module must belong to the student's curriculum semester."}
        )
    assert_roster_mutable(offering)
    return offering.roster.create(semester_enrollment=placement), True
