from uuid import UUID

from django.db import transaction
from django.utils import timezone

from academics.models import AcademicPeriod
from common.api import StateConflict
from curriculum.models import Module
from enrollments.models import SemesterEnrollment

from .models import ModuleEnrollment, ModuleOffering


def current_academic_period() -> AcademicPeriod | None:
    now = timezone.now()
    periods = AcademicPeriod.objects.filter(starts_at__lte=now, ends_at__gt=now).order_by("pk")
    if periods.count() > 1:
        raise StateConflict(
            "More than one academic period contains the current date. Fix the calendar."
        )
    return periods.first()


def populate_roster(offering: ModuleOffering) -> int:
    module = offering.module
    placements = SemesterEnrollment.objects.filter(
        academic_period_id=offering.academic_period_id,
        semester=module.semester,
    )
    created = ModuleEnrollment.objects.bulk_create(
        [
            ModuleEnrollment(module_offering=offering, semester_enrollment_id=placement_id)
            for placement_id in placements.values_list("pk", flat=True)
        ],
        ignore_conflicts=True,
    )
    return len(created)


def create_delivery_offering(period: AcademicPeriod, module_id: UUID) -> ModuleOffering:
    Module.objects.select_for_update().get(pk=module_id)
    offering, _ = ModuleOffering.objects.get_or_create(
        academic_period=period, module_id=module_id
    )
    populate_roster(offering)
    return offering


@transaction.atomic
def sync_module_to_current_period(module: Module) -> ModuleOffering | None:
    period = current_academic_period()
    if period is None:
        return None
    period = AcademicPeriod.objects.select_for_update().get(pk=period.pk)
    module = Module.objects.select_for_update().get(pk=module.pk)
    return create_delivery_offering(period, module.pk)


def placement_offerings(period: AcademicPeriod, semester: int) -> list[ModuleOffering]:
    # Placement and offering writes serialize on the same academic-period row.
    period = AcademicPeriod.objects.select_for_update().get(pk=period.pk)
    module_ids = list(
        Module.objects.filter(semester=semester)
        .order_by("pk")
        .values_list("pk", flat=True)
    )
    if not module_ids:
        raise StateConflict(
            "Add at least one module for this semester before placement."
        )
    return [create_delivery_offering(period, module_id) for module_id in module_ids]


@transaction.atomic
def create_offering(period: AcademicPeriod, module: Module) -> ModuleOffering:
    period = AcademicPeriod.objects.select_for_update().get(pk=period.pk)
    module = Module.objects.select_for_update().get(pk=module.pk)
    if ModuleOffering.objects.filter(academic_period=period, module=module).exists():
        raise StateConflict("A matching module offering already exists for this academic period.")
    return create_delivery_offering(period, module.pk)
