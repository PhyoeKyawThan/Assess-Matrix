import uuid

from django.conf import settings
from django.db import models


class ModuleOffering(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    academic_period = models.ForeignKey("academics.AcademicPeriod", on_delete=models.PROTECT)
    module = models.ForeignKey("curriculum.Module", on_delete=models.PROTECT)
    section = models.ForeignKey("academics.Section", on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["academic_period", "module", "section"],
                name="offering_period_module_section",
            )
        ]

    def __str__(self) -> str:
        return f"{self.module} · {self.section}"


class AcademicYearLecturer(models.Model):
    academic_year = models.ForeignKey("academics.AcademicYear", on_delete=models.PROTECT)
    module = models.ForeignKey("curriculum.Module", on_delete=models.PROTECT)
    lecturer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["academic_year", "module"], name="year_module_lecturer"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.academic_year} · {self.module} · {self.lecturer_id}"


class TeachingAssignment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    module_offering = models.OneToOneField(
        ModuleOffering, on_delete=models.PROTECT, related_name="teaching_assignment"
    )
    lecturer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    yearly_assignment = models.ForeignKey(
        AcademicYearLecturer, on_delete=models.PROTECT, null=True, related_name="offerings"
    )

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
