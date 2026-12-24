from django.core.validators import MinValueValidator
from django.db import migrations, models


def backfill_module_semesters(apps, schema_editor):
    Module = apps.get_model("academics", "Module")
    alias = schema_editor.connection.alias
    unresolved = []
    for module in Module.objects.using(alias).all().iterator():
        values = set(
            module.curriculum_mappings.using(alias)
            .filter(is_active=True)
            .values_list("program_semester__semester_number", flat=True)
        )
        if len(values) != 1:
            unresolved.append((module.pk, module.code, sorted(values)))
            continue
        Module.objects.using(alias).filter(pk=module.pk).update(semester_number=values.pop())
    if unresolved:
        examples = "; ".join(f"id={pk}, code={code}, active_semesters={semesters}" for pk, code, semesters in unresolved[:10])
        raise RuntimeError(
            "Cannot backfill am_module.semester_number: every module must have exactly one "
            f"distinct active curriculum semester. Resolve these modules and retry: {examples}"
        )


class Migration(migrations.Migration):
    dependencies = [("academics", "0004_imports_and_multiple_lecturers")]

    operations = [
        migrations.AddField(
            model_name="module",
            name="semester_number",
            field=models.PositiveSmallIntegerField(null=True, validators=[MinValueValidator(1)]),
        ),
        migrations.RunPython(backfill_module_semesters, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="module",
            name="semester_number",
            field=models.PositiveSmallIntegerField(validators=[MinValueValidator(1)]),
        ),
        migrations.AddConstraint(
            model_name="module",
            constraint=models.CheckConstraint(condition=models.Q(semester_number__gte=1), name="am_module_semester_positive"),
        ),
    ]
