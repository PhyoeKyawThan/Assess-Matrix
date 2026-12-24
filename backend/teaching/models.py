import uuid

from django.conf import settings
from django.db import models

from curriculum.models import ModuleProgram

LEGACY = "LEGACY"


class ModuleOffering(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    academic_period = models.ForeignKey("academics.AcademicPeriod", on_delete=models.PROTECT)
    module = models.ForeignKey("curriculum.Module", on_delete=models.PROTECT)
    program_code = models.CharField(
        max_length=6, choices=[*ModuleProgram.choices, (LEGACY, "Legacy shared")]
    )
    # Retained for historical results created before automatic module mapping.
    enrollment_mode = models.CharField(
        max_length=8,
        choices=[("REQUIRED", "Required"), ("ELECTIVE", "Elective")],
        default="REQUIRED",
    )
    elective_group = models.CharField(max_length=40, blank=True, default="")
    section = models.CharField(max_length=12, blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["academic_period", "module", "program_code", "section"],
                name="offering_cohort_unique",
            ),
            models.CheckConstraint(
                condition=models.Q(program_code__in=ModuleProgram.values)
                | models.Q(program_code=LEGACY, section=""),
                name="offering_program_scope",
            ),
        ]

    def __str__(self) -> str:
        group = (
            "Legacy shared"
            if self.program_code == LEGACY
            else f"{self.program_code} {self.section}".strip()
        )
        return f"{self.module} · Semester {self.module.semester} · {group} · {self.academic_period}"


class TeachingAssignment(models.Model):
    lecturer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    module_offering = models.ForeignKey(
        ModuleOffering,
        on_delete=models.PROTECT,
        related_name="teachers",
        related_query_name="teaching_assignment",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["module_offering", "lecturer"], name="unique_offering_teacher"
            )
        ]

    def __str__(self) -> str:
        return f"{self.module_offering} · {self.lecturer_id}"


class ModuleEnrollment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    module_offering = models.ForeignKey(
        ModuleOffering, on_delete=models.PROTECT, related_name="roster"
    )
    semester_enrollment = models.ForeignKey(
        "enrollments.SemesterEnrollment", on_delete=models.PROTECT
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["module_offering", "semester_enrollment"],
                name="one_roster_entry_per_offering",
            )
        ]

    def __str__(self) -> str:
        return f"{self.module_offering} · {self.semester_enrollment}"
