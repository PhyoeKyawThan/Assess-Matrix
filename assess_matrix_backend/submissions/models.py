from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from academics.models import ModuleEnrollment
from assessments.models import AssessmentItem


class Submission(models.Model):
    STATES = [("submitted", "Submitted")]

    module_enrollment = models.ForeignKey(
        ModuleEnrollment,
        related_name="submissions",
        on_delete=models.PROTECT,
    )
    assessment_item = models.ForeignKey(
        AssessmentItem,
        related_name="submissions",
        on_delete=models.PROTECT,
    )
    state = models.CharField(max_length=24, choices=STATES, default="submitted")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "am_submission"
        ordering = ["assessment_item_id", "module_enrollment_id", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["module_enrollment", "assessment_item"],
                name="am_unique_enrollment_submission_item",
            ),
        ]
        indexes = [models.Index(fields=["assessment_item", "state"], name="am_submission_item_state_idx")]

    def clean(self):
        if (
            self.module_enrollment_id
            and self.assessment_item_id
            and self.module_enrollment.module_offering_id != self.assessment_item.module_offering_id
        ):
            raise ValidationError({"assessment_item": "The assessment item must belong to the enrolled offering."})


class SubmissionVersion(models.Model):
    submission = models.ForeignKey(Submission, related_name="versions", on_delete=models.PROTECT)
    version_number = models.PositiveIntegerField()
    submitted_at = models.DateTimeField(auto_now_add=True)
    text_payload = models.TextField(null=True, blank=True)
    url_payload = models.TextField(null=True, blank=True)

    class Meta:
        db_table = "am_submission_version"
        ordering = ["version_number", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["submission", "version_number"],
                name="am_unique_submission_version_number",
            ),
            models.CheckConstraint(
                condition=models.Q(version_number__gte=1),
                name="am_submission_version_positive",
            ),
        ]
        indexes = [models.Index(fields=["submission", "submitted_at"], name="am_sub_version_time_idx")]

    def clean(self):
        if not (self.text_payload and self.text_payload.strip()) and not self.url_payload:
            raise ValidationError("A submission version needs text or a URL payload.")

    def save(self, *args, **kwargs):
        if self.pk and not self._state.adding:
            raise ValidationError("Submitted versions are immutable. Create another version to make a change.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Submitted versions cannot be deleted.")


class AssessmentExtension(models.Model):
    module_enrollment = models.ForeignKey(
        ModuleEnrollment,
        related_name="assessment_extensions",
        on_delete=models.PROTECT,
    )
    assessment_item = models.ForeignKey(
        AssessmentItem,
        related_name="student_extensions",
        on_delete=models.PROTECT,
    )
    revised_deadline = models.DateTimeField()
    reason = models.CharField(max_length=1000)
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="granted_assessment_extensions",
        on_delete=models.PROTECT,
    )
    revision = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "am_assessment_extension"
        ordering = ["assessment_item_id", "module_enrollment_id", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["module_enrollment", "assessment_item"],
                name="am_unique_enrollment_extension_item",
            ),
            models.CheckConstraint(
                condition=models.Q(revision__gte=1),
                name="am_assess_extension_revision_positive",
            ),
        ]
        indexes = [
            models.Index(
                fields=["assessment_item", "module_enrollment"],
                name="am_extension_item_enroll_idx",
            ),
        ]

    def clean(self):
        errors = {}
        if (
            self.module_enrollment_id
            and self.assessment_item_id
            and self.module_enrollment.module_offering_id != self.assessment_item.module_offering_id
        ):
            errors["assessment_item"] = "The assessment item must belong to the enrolled offering."
        if self.assessment_item_id:
            item = self.assessment_item
            if item.closes_at is None:
                errors["revised_deadline"] = "An extension requires an assessment item with an original close time."
            elif self.revised_deadline and self.revised_deadline <= item.closes_at:
                errors["revised_deadline"] = "The revised deadline must be after the item's original close time."
        if self.revision < 1:
            errors["revision"] = "Revision must be positive."
        if errors:
            raise ValidationError(errors)
