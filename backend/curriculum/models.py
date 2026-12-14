import uuid

from django.db import models

MAX_STUDY_SEMESTERS = 10
PROGRAM_STAGE_ERROR = "Use CST for semesters 1 and 2, and CS or CT for semesters 3 onward."


class ModuleProgram(models.TextChoices):
    CS = "CS", "CS"
    CT = "CT", "CT"
    CST = "CST", "CST"


def program_covers_year(program_code: str, study_year: int) -> bool:
    if program_code == ModuleProgram.CST:
        return study_year == 1
    if program_code in (ModuleProgram.CS, ModuleProgram.CT):
        return 2 <= study_year <= MAX_STUDY_SEMESTERS // 2
    return True


class Program(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=150)
    duration_years = models.PositiveSmallIntegerField(
        choices=[(4, "4 years"), (5, "5 years")], null=True
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(duration_years__in=[4, 5])
                | models.Q(duration_years__isnull=True),
                name="program_duration_valid",
            )
        ]

    def __str__(self) -> str:
        return self.code


class Curriculum(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    program = models.ForeignKey(Program, on_delete=models.PROTECT)
    version = models.CharField(max_length=32)
    is_frozen = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["program", "version"], name="curriculum_program_version"
            )
        ]

    def __str__(self) -> str:
        return f"{self.program} · {self.version}"


class CurriculumSemester(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    curriculum = models.ForeignKey(Curriculum, on_delete=models.PROTECT, related_name="semesters")
    study_year = models.PositiveSmallIntegerField()
    term = models.PositiveSmallIntegerField(choices=[(1, "Term 1"), (2, "Term 2")])

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["curriculum", "study_year", "term"], name="stage_curriculum_year_term"
            ),
            models.CheckConstraint(condition=models.Q(term__in=[1, 2]), name="stage_valid_term"),
            models.CheckConstraint(
                condition=models.Q(study_year__gte=1), name="stage_positive_year"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.curriculum} · Year {self.study_year} · Term {self.term}"

    @property
    def number(self) -> int:
        return (self.study_year - 1) * 2 + self.term

    @property
    def matches_program(self) -> bool:
        return program_covers_year(self.curriculum.program.code, self.study_year)


class Module(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=32, unique=True)
    title = models.CharField(max_length=150)
    semester = models.PositiveSmallIntegerField(null=True)
    # NULL represents modules created before program classification was available.
    program_name = models.CharField(  # noqa: DJ001
        max_length=3, choices=ModuleProgram.choices, null=True
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(semester__range=(1, MAX_STUDY_SEMESTERS))
                | models.Q(semester__isnull=True),
                name="module_semester_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(program_name__in=ModuleProgram.values)
                | models.Q(program_name__isnull=True),
                name="module_program_name_valid",
            ),
        ]

    def __str__(self) -> str:
        return self.code


class CurriculumSemesterModule(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    curriculum_semester = models.ForeignKey(
        CurriculumSemester, on_delete=models.PROTECT, related_name="module_mappings"
    )
    module = models.ForeignKey(Module, on_delete=models.PROTECT, related_name="curriculum_mappings")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["curriculum_semester", "module"], name="stage_module_mapping"
            )
        ]

    def __str__(self) -> str:
        return f"{self.curriculum_semester} · {self.module}"
