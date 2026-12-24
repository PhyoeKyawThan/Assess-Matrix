from datetime import timedelta

import pytest
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone


@pytest.mark.django_db(transaction=True)
def test_existing_offerings_keep_ids_and_frozen_history() -> None:
    executor = MigrationExecutor(connection)
    latest = executor.loader.graph.leaf_nodes()
    prior = [
        ("teaching", "0006_optional_section"),
        ("enrollments", "0006_optional_section"),
    ]
    executor.migrate(prior)
    try:
        old = executor.loader.project_state(
            [p for p in latest if p[0] not in {"teaching", "enrollments"}] + prior, at_end=True
        ).apps
        now = timezone.now()
        year = old.get_model("academics", "AcademicYear").objects.create(
            name="Demo", starts_on=now.date(), ends_on=(now + timedelta(days=120)).date()
        )
        period = old.get_model("academics", "AcademicPeriod").objects.create(
            academic_year=year, term=1, starts_at=now, ends_at=now + timedelta(days=30)
        )
        Module = old.get_model("curriculum", "Module")
        Offering = old.get_model("teaching", "ModuleOffering")
        modules = {
            code: Module.objects.create(code=code, title=code, semester=3)
            for code in ("M1", "M2", "M3", "M4")
        }
        shared_cs = Offering.objects.create(
            module=modules["M1"], academic_period=period, program_code="CS"
        )
        shared_ct = Offering.objects.create(
            module=modules["M1"], academic_period=period, program_code="CT"
        )
        single = Offering.objects.create(
            module=modules["M2"], academic_period=period, program_code="CS"
        )
        empty = Offering.objects.create(
            module=modules["M3"], academic_period=period, program_code="CT"
        )
        legacy = Offering.objects.create(
            module=modules["M4"], academic_period=period, program_code="LEGACY"
        )
        user = old.get_model("accounts", "User")
        lecturer = user.objects.create(username="teacher", role="LECTURER")
        assignment = old.get_model("teaching", "TeachingAssignment").objects.create(
            lecturer=lecturer, module_offering=shared_cs
        )
        links = []
        placements = {}
        for code in ("CS", "CT"):
            student = user.objects.create(username=code, role="STUDENT")
            program = old.get_model("curriculum", "Program").objects.create(code=code, name=code)
            history = old.get_model("enrollments", "ProgramEnrollment").objects.create(
                student=student, program=program
            )
            placements[code] = old.get_model("enrollments", "SemesterEnrollment").objects.create(
                student=student,
                program_enrollment=history,
                academic_period=period,
                program_code=code,
                semester=3,
                roll_number="001",
            )
        for offering, code in (
            (shared_cs, "CS"), (shared_ct, "CT"), (single, "CS"), (legacy, "CS"), (legacy, "CT")
        ):
            link = old.get_model("teaching", "ModuleEnrollment").objects.create(
                module_offering=offering, semester_enrollment=placements[code]
            )
            links.append(link.pk)
        plan = old.get_model("assessments", "AssessmentPlan").objects.create(
            module_offering=shared_cs, allocated_mark=30
        )
        sheet = old.get_model("results", "ResultSheet").objects.create(
            module_offering=shared_cs, status="LOCKED"
        )
        evidence = [{"module_enrollment_id": str(links[0]), "exact_total": "10/3"}]
        snapshot = old.get_model("results", "ReviewSnapshot").objects.create(
            sheet=sheet, plan=plan, sheet_revision=1, recorded_at=now, records=evidence
        )
    finally:
        MigrationExecutor(connection).migrate(latest)
    from curriculum.models import Module
    from results.models import ReviewSnapshot
    from teaching.models import ModuleEnrollment, ModuleOffering, TeachingAssignment

    assert Module.objects.get(code="M1").program_codes == ["CS", "CT"]
    assert Module.objects.get(code="M2").program_codes == ["CS"]
    assert Module.objects.get(code="M3").program_codes == ["CT"]
    assert Module.objects.get(code="M4").program_codes == ["CS", "CT"]
    assert ModuleOffering.objects.get(pk=shared_cs.pk).program_code == "CS"
    assert ModuleOffering.objects.get(pk=shared_ct.pk).program_code == "CT"
    assert ModuleOffering.objects.get(pk=empty.pk).pk == empty.pk
    assert ModuleOffering.objects.get(pk=legacy.pk).program_code == "LEGACY"
    assert set(ModuleEnrollment.objects.values_list("id", flat=True)) == set(links)
    assert TeachingAssignment.objects.get(pk=assignment.pk).module_offering_id == shared_cs.pk
    assert ReviewSnapshot.objects.get(pk=snapshot.pk).records == evidence
    with pytest.raises(IntegrityError), transaction.atomic():
        ModuleOffering.objects.create(
            academic_period_id=period.pk, module_id=single.module_id, program_code="CS"
        )
    ModuleOffering.objects.create(
        academic_period_id=period.pk, module_id=single.module_id, program_code="CT"
    )
    ModuleOffering.objects.create(
        academic_period_id=period.pk, module_id=single.module_id, program_code="CS", section="A"
    )
