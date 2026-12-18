import uuid

from django.db import models


class AcademicYear(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=150, unique=True)
    starts_on = models.DateField()
    ends_on = models.DateField()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ends_on__gte=models.F("starts_on")), name="year_ordered_dates"
            )
        ]

    def __str__(self) -> str:
        return self.name


class AcademicPeriod(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    academic_year = models.ForeignKey(
        AcademicYear, on_delete=models.PROTECT, related_name="periods"
    )
    term = models.PositiveSmallIntegerField(choices=[(1, "Term 1"), (2, "Term 2")])
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["academic_year", "term"], name="period_year_term"),
            models.CheckConstraint(condition=models.Q(term__in=[1, 2]), name="period_valid_term"),
            models.CheckConstraint(
                condition=models.Q(ends_at__gt=models.F("starts_at")), name="period_ordered_dates"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.academic_year} · Term {self.term}"


class AcademicImport(models.Model):
    """A confirmed workbook receipt. No uploaded file or student details are retained."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey("accounts.User", on_delete=models.PROTECT)
    academic_period = models.ForeignKey(AcademicPeriod, on_delete=models.PROTECT)
    academic_year_name = models.CharField(max_length=150)
    preview_digest = models.CharField(max_length=64, unique=True)
    summary = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"{self.academic_year_name} · {self.created_at}"
