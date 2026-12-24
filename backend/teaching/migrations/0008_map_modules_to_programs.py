from django.db import migrations


def map_module_programs(apps, schema_editor):
    Module = apps.get_model("curriculum", "Module")
    Offering = apps.get_model("teaching", "ModuleOffering")
    Roster = apps.get_model("teaching", "ModuleEnrollment")
    Enrollment = apps.get_model("enrollments", "SemesterEnrollment")
    alias = schema_editor.connection.alias
    unresolved = []
    for module in Module.objects.using(alias).all().iterator():
        codes = set(
            Offering.objects.using(alias)
            .filter(module_id=module.pk)
            .exclude(program_code="LEGACY")
            .values_list("program_code", flat=True)
        )
        legacy_ids = Offering.objects.using(alias).filter(
            module_id=module.pk, program_code="LEGACY"
        ).values_list("pk", flat=True)
        if legacy_ids:
            placement_ids = Roster.objects.using(alias).filter(
                module_offering_id__in=legacy_ids
            ).values_list("semester_enrollment_id", flat=True)
            codes.update(
                Enrollment.objects.using(alias)
                .filter(pk__in=placement_ids)
                .values_list("program_code", flat=True)
            )
        if module.semester <= 2:
            codes.add("CST")
        if not codes or (module.semester <= 2 and codes != {"CST"}) or (
            module.semester > 2 and not codes.issubset({"CS", "CT"})
        ):
            unresolved.append(module.code)
            continue
        module.program_codes = sorted(codes)
        module.save(using=alias, update_fields=["program_codes"])
    if unresolved:
        sample = ", ".join(unresolved[:20])
        raise RuntimeError(
            "Cannot infer compatible program mappings for modules: "
            f"{sample}. Reconcile the local module offerings and retry the migration."
        )


class Migration(migrations.Migration):
    dependencies = [
        ("curriculum", "0007_module_program_codes"),
        ("teaching", "0007_moduleoffering_elective_group_and_more"),
    ]

    operations = [migrations.RunPython(map_module_programs, migrations.RunPython.noop)]
