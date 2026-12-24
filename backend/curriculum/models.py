import uuid

from django.db import models

MAX_STUDY_SEMESTERS = 10
class ModuleProgram(models.TextChoices):
    CS = "CS", "CS"
    CT = "CT", "CT"
    CST = "CST", "CST"


class Program(models.Model):
    """Stable program identity used by student enrollment history."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=150)

    def __str__(self) -> str:
        return self.code


class Module(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=32, unique=True)
    title = models.CharField(max_length=150)
    semester = models.PositiveSmallIntegerField()
    # A module can be common to CS and CT. Semester 1–2 modules use CST.
    program_codes = models.JSONField(default=list)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(semester__range=(1, MAX_STUDY_SEMESTERS)),
                name="module_semester_valid",
            ),
        ]

    def __str__(self) -> str:
        return self.code
