from django.db import transaction
from rest_framework.exceptions import ValidationError

from academics.models import AcademicPeriod, Section
from common.api import StateConflict
from curriculum.models import Module
from enrollments.models import SemesterEnrollment
from results.services import assert_roster_mutable

from .models import ModuleEnrollment, ModuleOffering


def validate_section(period: AcademicPeriod, module: Module, section: Section) -> None:
    if section.academic_period_id != period.pk:
        raise ValidationError({"section_ids": "The section must belong to the offering period."})
    stage = section.curriculum_semester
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


@transaction.atomic
def create_offering(period: AcademicPeriod, module: Module, section: Section) -> ModuleOffering:
    period = AcademicPeriod.objects.select_for_update().get(pk=period.pk)
    validate_section(period, module, section)
    offering = ModuleOffering.objects.create(academic_period=period, module=module, section=section)
    populate_roster(offering)
    return offering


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
    assert_roster_mutable(offering)
    return offering.roster.create(semester_enrollment=placement), True
