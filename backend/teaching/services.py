from uuid import UUID

from django.db import transaction
from django.utils import timezone

from academics.models import AcademicPeriod
from assessments.models import AssessmentPlan
from common.api import StateConflict
from curriculum.models import Module
from enrollments.models import SemesterEnrollment
from results.models import ResultSheet
from results.services import assert_roster_mutable

from .cohorts import PROTECTED, RECONCILE, normalize_section, offering_program, require_same_mode
from .models import LEGACY, ModuleEnrollment, ModuleOffering


def current_academic_period() -> AcademicPeriod | None:
    now = timezone.now()
    periods = AcademicPeriod.objects.filter(starts_at__lte=now, ends_at__gt=now).order_by("pk")
    if periods.count() > 1:
        raise StateConflict(
            "More than one academic period contains the current date. Fix the calendar."
        )
    return periods.first()


def assert_assignable(offering: ModuleOffering) -> None:
    if offering.program_code == LEGACY:
        raise StateConflict(RECONCILE)
    if (
        AssessmentPlan.objects.filter(module_offering=offering).exists()
        or ResultSheet.objects.filter(module_offering=offering).exists()
    ):
        raise StateConflict(PROTECTED)


def check_mode(
    period: AcademicPeriod, semester: int, program: str, section: str, moving: UUID | None = None
) -> None:
    placements = SemesterEnrollment.objects.filter(
        academic_period=period, semester=semester, program_code=program
    )
    if moving is not None:
        placements = placements.exclude(pk=moving)
    assigned = ModuleOffering.objects.filter(
        academic_period=period,
        module__semester=semester,
        program_code=program,
        teaching_assignment__isnull=False,
    )
    require_same_mode(
        section,
        set(placements.values_list("section", flat=True))
        | set(assigned.values_list("section", flat=True)),
    )


def populate_roster(offering: ModuleOffering) -> None:
    if offering.program_code == LEGACY:
        raise StateConflict(RECONCILE)
    placements = SemesterEnrollment.objects.filter(
        academic_period_id=offering.academic_period_id,
        semester=offering.module.semester,
        program_code=offering.program_code,
        section=offering.section,
    ).exclude(moduleenrollment__module_offering=offering)
    missing = list(placements.values_list("pk", flat=True))
    if missing:
        assert_roster_mutable(offering)
        ModuleEnrollment.objects.bulk_create(
            [
                ModuleEnrollment(module_offering=offering, semester_enrollment_id=pk)
                for pk in missing
            ]
        )


def create_delivery_offering(
    period: AcademicPeriod,
    module: Module,
    program_code: str,
    section: str,
    *,
    new_only: bool = False,
) -> ModuleOffering:
    # All callers first lock the period, then the module, then any offerings.
    rows = ModuleOffering.objects.select_for_update().filter(academic_period=period, module=module)
    if rows.filter(program_code=LEGACY).exists():
        raise StateConflict(RECONCILE)
    offering, created = rows.get_or_create(
        academic_period=period,
        module=module,
        program_code=program_code,
        section=section,
    )
    if new_only and not created:
        raise StateConflict("This cohort already has a matching offering.")
    if created:
        populate_roster(offering)
    return offering


@transaction.atomic
def sync_module_to_current_period(module: Module) -> None:
    current = current_academic_period()
    if current is None:
        return
    period = AcademicPeriod.objects.select_for_update().get(pk=current.pk)
    module = Module.objects.select_for_update().get(pk=module.pk)
    cohorts = (
        SemesterEnrollment.objects.filter(academic_period=period, semester=module.semester)
        .values_list("program_code", "section")
        .distinct()
    )
    for program, section in sorted(cohorts):
        create_delivery_offering(period, module, program, section)


def placement_offerings(
    period: AcademicPeriod, semester: int, program: str, section: str, moving: UUID | None = None
) -> list[ModuleOffering]:
    check_mode(period, semester, program, section, moving)
    modules = list(Module.objects.select_for_update().filter(semester=semester).order_by("pk"))
    if not modules:
        raise StateConflict("Add at least one module for this semester before placement.")
    return [create_delivery_offering(period, m, program, section) for m in modules]


@transaction.atomic
def create_offering(
    period: AcademicPeriod, module: Module, program_code: str | None = None, section: str = ""
) -> ModuleOffering:
    period = AcademicPeriod.objects.select_for_update().get(pk=period.pk)
    module = Module.objects.select_for_update().get(pk=module.pk)
    program = offering_program(module.semester, program_code)
    section = normalize_section(section)
    check_mode(period, module.semester, program, section)
    return create_delivery_offering(period, module, program, section, new_only=True)
