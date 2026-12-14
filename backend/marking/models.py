import uuid

from django.conf import settings
from django.db import models


class Mark(models.Model):
    class Status(models.TextChoices):
        GRADED = "GRADED"
        MISSING = "MISSING"
        ABSENT = "ABSENT"
        EXCUSED = "EXCUSED"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assessment_item = models.ForeignKey(
        "assessments.AssessmentItem", on_delete=models.PROTECT, related_name="marks"
    )
    module_enrollment = models.ForeignKey(
        "teaching.ModuleEnrollment", on_delete=models.PROTECT, related_name="marks"
    )
    status = models.CharField(max_length=8, choices=Status.choices)
    raw_mark = models.DecimalField(max_digits=12, decimal_places=4, null=True)
    comment = models.TextField(blank=True)
    released_status = models.CharField(max_length=8, choices=Status.choices, blank=True)
    released_raw_mark = models.DecimalField(max_digits=12, decimal_places=4, null=True)
    released_comment = models.TextField(blank=True)
    released_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["assessment_item", "module_enrollment"], name="one_mark_per_student_item"
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(status="GRADED", raw_mark__isnull=False, raw_mark__gte=0)
                    | models.Q(status__in=["MISSING", "ABSENT", "EXCUSED"], raw_mark__isnull=True)
                ),
                name="mark_number_matches_status",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.assessment_item_id} · {self.module_enrollment_id}"

    @property
    def awaiting_release(self) -> bool:
        return self.released_at is None or (self.status, self.raw_mark, self.comment) != (
            self.released_status,
            self.released_raw_mark,
            self.released_comment,
        )


class MarkChange(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    mark = models.ForeignKey(Mark, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=16)
    previous = models.JSONField()
    current = models.JSONField()
    reason = models.CharField(max_length=500, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"{self.action} · {self.mark_id}"
