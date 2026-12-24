from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("curriculum", "0006_remove_module_module_program_name_valid_and_more")]

    operations = [
        migrations.AddField(
            model_name="module",
            name="program_codes",
            field=models.JSONField(default=list),
        ),
    ]
