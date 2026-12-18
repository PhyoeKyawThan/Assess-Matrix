import uuid

from django.conf import settings
from django.db import models

from curriculum.models import ModuleProgram


class ProgramEnrollment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    program = models.ForeignKey("curriculum.Program", on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["student", "program"], name="program_student_once")
        ]

    def __str__(self) -> str:
        return f"{self.student_id} · {self.program_id}"


class SemesterEnrollment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    program_enrollment = models.ForeignKey(ProgramEnrollment, on_delete=models.PROTECT)
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    academic_period = models.ForeignKey("academics.AcademicPeriod", on_delete=models.PROTECT)
    program_code = models.CharField(max_length=3, choices=ModuleProgram.choices)
    semester = models.PositiveSmallIntegerField(default=1)
    roll_number = models.CharField(max_length=32)
    section = models.CharField(max_length=12, blank=True, default="")

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(semester__range=(1, 10)), name="placement_semester_valid"
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(program_code=ModuleProgram.CST, semester__range=(1, 2))
                    | models.Q(
                        program_code__in=[ModuleProgram.CS, ModuleProgram.CT],
                        semester__range=(3, 10),
                    )
                ),
                name="placement_program_semester_valid",
            ),
            models.UniqueConstraint(
                fields=["student", "academic_period"], name="student_single_placement_per_period"
            ),
            models.UniqueConstraint(
                fields=["academic_period", "program_code", "semester", "roll_number"],
                name="placement_cohort_roll_unique",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.program_code} · Semester {self.semester} · {self.roll_number}"


class ProgressionDecision(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    semester_enrollment = models.OneToOneField(SemesterEnrollment, on_delete=models.PROTECT)
    eligible = models.BooleanField()
    reason = models.CharField(max_length=500)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="recorded_progression", on_delete=models.PROTECT
    )
    recorded_at = models.DateTimeField(auto_now_add=True)

    applied_enrollment = models.OneToOneField(
        SemesterEnrollment, null=True, on_delete=models.PROTECT, related_name="progression_source"
    )
    applied_at = models.DateTimeField(null=True)
    applied_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        related_name="applied_progression",
        on_delete=models.PROTECT,
    )

    def __str__(self) -> str:
        return str(self.semester_enrollment_id)


class TermPlacementReview(models.Model):
    class Outcome(models.TextChoices):
        PROMOTE = "PROMOTE", "Promote"
        REPEAT = "REPEAT", "Repeat"
        PENDING = "PENDING", "Pending"

    source = models.ForeignKey(SemesterEnrollment, on_delete=models.PROTECT)
    target_period = models.ForeignKey("academics.AcademicPeriod", on_delete=models.PROTECT)
    outcome = models.CharField(max_length=8, choices=Outcome.choices)
    enrollment = models.OneToOneField(
        SemesterEnrollment, null=True, on_delete=models.PROTECT, related_name="term_review"
    )
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    reviewed_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["source", "target_period"], name="term_review_once"),
        ]

    def __str__(self) -> str:
        return f"{self.source_id} · {self.target_period_id} · {self.outcome}"
