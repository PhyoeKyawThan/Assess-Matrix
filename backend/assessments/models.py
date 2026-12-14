import uuid
from datetime import datetime

from django.conf import settings
from django.db import models


class AssessmentPlan(models.Model):
    class State(models.TextChoices):
        DRAFT = "DRAFT"
        PUBLISHED = "PUBLISHED"
        SUPERSEDED = "SUPERSEDED"
        COMPLETED = "COMPLETED"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    module_offering = models.ForeignKey("teaching.ModuleOffering", on_delete=models.PROTECT)
    revision = models.PositiveIntegerField(default=1)
    state = models.CharField(max_length=12, choices=State.choices, default=State.DRAFT)
    allocated_mark = models.DecimalField(max_digits=12, decimal_places=4)
    revised_from = models.ForeignKey("self", on_delete=models.PROTECT, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["module_offering", "revision"], name="plan_offering_revision"
            ),
            models.CheckConstraint(condition=models.Q(allocated_mark__gt=0), name="plan_positive"),
        ]

    def __str__(self) -> str:
        return f"{self.module_offering} · Revision {self.revision}"


class AssessmentCategory(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assessment_plan = models.ForeignKey(
        AssessmentPlan, on_delete=models.PROTECT, related_name="categories"
    )
    title = models.CharField(max_length=150)
    allocated_mark = models.DecimalField(max_digits=12, decimal_places=4)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["assessment_plan", "title"], name="category_plan_title"
            ),
            models.CheckConstraint(
                condition=models.Q(allocated_mark__gt=0), name="category_positive"
            ),
        ]

    def __str__(self) -> str:
        return self.title


class AssessmentItem(models.Model):
    class Mode(models.TextChoices):
        ONLINE = "ONLINE"
        IN_PERSON = "IN_PERSON"
        HYBRID = "HYBRID"

    class State(models.TextChoices):
        DRAFT = "DRAFT"
        SCHEDULED = "SCHEDULED"
        OPEN = "OPEN"
        CLOSED = "CLOSED"
        COMPLETED = "COMPLETED"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    category = models.ForeignKey(
        AssessmentCategory, on_delete=models.PROTECT, related_name="assessment_items"
    )
    title = models.CharField(max_length=150)
    description = models.CharField(max_length=500, blank=True)
    instructions = models.TextField(blank=True)
    delivery_mode = models.CharField(max_length=12, choices=Mode.choices)
    submission_types = models.JSONField(default=list)
    raw_max_mark = models.DecimalField(max_digits=12, decimal_places=4)
    allocated_mark = models.DecimalField(max_digits=12, decimal_places=4)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    published_at = models.DateTimeField(null=True)
    closed_at = models.DateTimeField(null=True)
    completed_at = models.DateTimeField(null=True)
    mark_revision = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ends_at__gt=models.F("starts_at")), name="assessment_item_window"
            ),
            models.CheckConstraint(
                condition=models.Q(raw_max_mark__gt=0, allocated_mark__gt=0),
                name="assessment_item_positive",
            ),
        ]

    def __str__(self) -> str:
        return self.title

    def state_at(self, now: datetime) -> State:
        if self.completed_at:
            return self.State.COMPLETED
        if self.published_at is None:
            return self.State.DRAFT
        if self.closed_at or now >= self.ends_at:
            return self.State.CLOSED
        if now < self.starts_at:
            return self.State.SCHEDULED
        return self.State.OPEN


class AssessmentChange(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    plan = models.ForeignKey(AssessmentPlan, on_delete=models.PROTECT)
    item = models.ForeignKey(AssessmentItem, on_delete=models.PROTECT, null=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=32)
    reason = models.CharField(max_length=500, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"{self.action} · {self.plan_id}"
