from django.conf import settings
from django.db import models


class StudentMark(models.Model):
    enrollment = models.ForeignKey("academics.ModuleEnrollment", related_name="marks", on_delete=models.PROTECT)
    item = models.ForeignKey("assessments.AssessmentItem", related_name="marks", on_delete=models.PROTECT)
    total_mark = models.DecimalField(max_digits=5, decimal_places=2, null=True)
    grading_state = models.CharField(max_length=12)
    feedback = models.TextField(null=True)
    released_at = models.DateTimeField(null=True)
    revision = models.PositiveIntegerField(default=1)

    class Meta:
        db_table = "am_student_mark"
        constraints = [
            models.UniqueConstraint(fields=["enrollment", "item"], name="am_mark_enrollment_item"),
            models.CheckConstraint(condition=(
                models.Q(grading_state__in=["graded", "late"], total_mark__isnull=False,
                         total_mark__gte=0, total_mark__lte=100)
                | models.Q(grading_state__in=["ungraded", "absent", "missing", "excused"], total_mark__isnull=True)
            ), name="am_mark_state_amount"),
        ]


class MarkRevision(models.Model):
    mark = models.ForeignKey(StudentMark, related_name="history", on_delete=models.PROTECT)
    revision = models.PositiveIntegerField()
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    evidence = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "am_mark_revision"
        constraints = [models.UniqueConstraint(fields=["mark", "revision"], name="am_unique_mark_revision")]


class MarkImportBatch(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    item = models.ForeignKey("assessments.AssessmentItem", on_delete=models.PROTECT)
    base_revision = models.PositiveIntegerField()
    preview_digest = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    errors = models.JSONField()
    staged = models.JSONField()
    confirmed_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "am_mark_import_batch"
