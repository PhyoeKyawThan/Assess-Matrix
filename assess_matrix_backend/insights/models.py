from django.db import models


class Target(models.Model):
    student = models.ForeignKey("accounts.StudentProfile", on_delete=models.PROTECT)
    scope = models.TextField()
    target_value = models.TextField()
    revision = models.PositiveIntegerField(default=1)

    class Meta:
        db_table = "am_personal_target"
