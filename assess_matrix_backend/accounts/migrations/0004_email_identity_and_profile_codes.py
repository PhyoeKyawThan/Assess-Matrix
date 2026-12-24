from django.db import migrations, models


def normalize_emails(apps, schema_editor):
    UserAccount = apps.get_model("accounts", "UserAccount")
    db = schema_editor.connection.alias
    for user in UserAccount.objects.using(db).all().iterator():
        email = (user.email or "").strip().casefold()
        if not email or "@" not in email:
            raise RuntimeError("Every existing account needs a valid email before applying account identity v2.3.")
        user.email = email
        user.login_id = email
        user.save(using=db, update_fields=["email", "login_id"])


class Migration(migrations.Migration):
    dependencies = [("accounts", "0003_idempotencyrecord")]
    operations = [
        migrations.RunPython(normalize_emails, migrations.RunPython.noop),
        migrations.AlterField(model_name="useraccount", name="login_id", field=models.EmailField(max_length=254, unique=True)),
        migrations.AlterField(model_name="useraccount", name="email", field=models.EmailField(max_length=254, unique=True)),
        migrations.AddField(model_name="useraccount", name="password_change_required", field=models.BooleanField(default=False)),
        migrations.RemoveField(model_name="studentprofile", name="student_code"),
        migrations.RemoveField(model_name="lecturerprofile", name="lecturer_code"),
    ]
