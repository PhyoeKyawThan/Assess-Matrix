import uuid

from django.conf import settings
from django.db import models


class Extension(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assessment_item = models.ForeignKey(
        "assessments.AssessmentItem", on_delete=models.PROTECT, related_name="extensions"
    )
    module_enrollment = models.ForeignKey("teaching.ModuleEnrollment", on_delete=models.PROTECT)
    ends_at = models.DateTimeField()
    reason = models.CharField(max_length=500)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["assessment_item", "module_enrollment"],
                name="one_extension_per_student_item",
            )
        ]

    def __str__(self) -> str:
        return f"{self.assessment_item_id} · {self.module_enrollment_id}"


class ExtensionChange(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    extension = models.ForeignKey(Extension, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    ends_at = models.DateTimeField()
    reason = models.CharField(max_length=500)
    recorded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return str(self.extension_id)


class Submission(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assessment_item = models.ForeignKey("assessments.AssessmentItem", on_delete=models.PROTECT)
    module_enrollment = models.ForeignKey("teaching.ModuleEnrollment", on_delete=models.PROTECT)
    submitted_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["assessment_item", "module_enrollment"],
                name="one_submission_per_student_item",
            )
        ]

    def __str__(self) -> str:
        return f"{self.assessment_item_id} · {self.module_enrollment_id}"


class PrivateFile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    storage_key = models.CharField(max_length=80, unique=True)
    name = models.CharField(max_length=255)
    size = models.PositiveIntegerField()
    content_type = models.CharField(max_length=100)
    sha256 = models.CharField(max_length=64)
    scanned_at = models.DateTimeField()

    def __str__(self) -> str:
        return self.name


class Attachment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assessment_item = models.ForeignKey(
        "assessments.AssessmentItem", on_delete=models.PROTECT, related_name="attachments"
    )
    file = models.ForeignKey(PrivateFile, on_delete=models.PROTECT, related_name="attachments")

    def __str__(self) -> str:
        return str(self.file_id)


class SubmissionVersion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    submission = models.ForeignKey(Submission, on_delete=models.PROTECT, related_name="versions")
    sequence = models.PositiveIntegerField()
    submitted_at = models.DateTimeField()
    files = models.ManyToManyField(PrivateFile, related_name="submission_versions")
    text = models.TextField(blank=True)
    links = models.JSONField(default=list)
    idempotency_key = models.UUIDField()
    payload_hash = models.CharField(max_length=64)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["submission", "sequence"], name="submission_sequence"),
            models.UniqueConstraint(
                fields=["submission", "idempotency_key"], name="submission_idempotency"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.submission_id} · {self.sequence}"
