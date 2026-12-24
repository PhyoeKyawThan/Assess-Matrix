import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def populate_active_pair_key(apps, schema_editor):
    Assignment = apps.get_model("academics", "TeachingAssignment")
    db = schema_editor.connection.alias
    for assignment in Assignment.objects.using(db).filter(ended_at__isnull=True).iterator():
        assignment.active_pair_key = f"{assignment.module_offering_id}:{assignment.lecturer_id}"
        assignment.save(using=db, update_fields=["active_pair_key"])


class Migration(migrations.Migration):
    dependencies = [("academics", "0003_remove_teachingassignment_am_unique_active_responsible_assignment_and_more"), ("accounts", "0004_email_identity_and_profile_codes")]
    operations = [
        migrations.RemoveField(model_name="teachingassignment", name="active_offering"),
        migrations.AddField(model_name="teachingassignment", name="active_pair_key", field=models.CharField(blank=True, max_length=64, null=True, unique=True)),
        migrations.RunPython(populate_active_pair_key, migrations.RunPython.noop),
        migrations.CreateModel(name="AcademicImportBatch", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("kind", models.CharField(default="academic_term_setup", max_length=32)),
            ("state", models.CharField(choices=[("previewed", "Previewed"), ("confirmed", "Confirmed"), ("expired", "Expired")], default="previewed", max_length=24)),
            ("source_sha256", models.CharField(max_length=64)),
            ("preview_digest", models.CharField(max_length=64)),
            ("base_revision", models.PositiveIntegerField()),
            ("expires_at", models.DateTimeField()),
            ("errors", models.JSONField(default=list)),
            ("warnings", models.JSONField(default=list)),
            ("proposed_counts", models.JSONField(default=dict)),
            ("staged_data", models.JSONField(default=dict)),
            ("confirmed_at", models.DateTimeField(blank=True, null=True)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="academic_import_batches", to=settings.AUTH_USER_MODEL)),
            ("term", models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name="import_batches", to="academics.term")),
        ], options={"db_table": "am_academic_import_batch"}),
        migrations.AddIndex(model_name="academicimportbatch", index=models.Index(fields=["term", "state"], name="am_import_term_state_idx")),
    ]
