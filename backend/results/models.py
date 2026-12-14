import uuid

from django.conf import settings
from django.db import models


class ResultSheet(models.Model):
    class State(models.TextChoices):
        DRAFT = "DRAFT"
        SUBMITTED = "SUBMITTED"
        RETURNED = "RETURNED"
        VERIFIED = "VERIFIED"
        LOCKED = "LOCKED"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    module_offering = models.OneToOneField("teaching.ModuleOffering", on_delete=models.PROTECT)
    status = models.CharField(max_length=10, choices=State.choices, default=State.DRAFT)
    revision = models.PositiveIntegerField(default=1)
    return_reason = models.CharField(max_length=500, blank=True)

    def __str__(self) -> str:
        return str(self.module_offering_id)


class ReviewSnapshot(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sheet = models.ForeignKey(ResultSheet, on_delete=models.PROTECT, related_name="snapshots")
    plan = models.ForeignKey("assessments.AssessmentPlan", on_delete=models.PROTECT)
    sheet_revision = models.PositiveIntegerField()
    recorded_at = models.DateTimeField()
    calculation_policy = models.CharField(max_length=50, default="exact-ratio-v1")
    records = models.JSONField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["sheet", "sheet_revision"], name="sheet_snapshot_revision"
            )
        ]

    def __str__(self) -> str:
        return f"{self.sheet_id} · Revision {self.sheet_revision}"


class ReviewEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sheet = models.ForeignKey(ResultSheet, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    status = models.CharField(max_length=10, choices=ResultSheet.State.choices)
    revision = models.PositiveIntegerField()
    reason = models.CharField(max_length=500, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"{self.sheet_id} · {self.status}"
