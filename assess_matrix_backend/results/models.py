from django.conf import settings
from django.db import models


class ResultSheet(models.Model):
    # A second version requires a future approved supersession policy.
    module_offering = models.OneToOneField("academics.ModuleOffering", related_name="result_sheet", on_delete=models.PROTECT)
    version = models.PositiveIntegerField(default=1)
    revision = models.PositiveIntegerField(default=1)
    state = models.CharField(max_length=12, default="draft")
    review_digest = models.CharField(max_length=64, blank=True)
    locked_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "am_result_sheet"


class ResultSnapshot(models.Model):
    result_sheet = models.ForeignKey(ResultSheet, related_name="snapshots", on_delete=models.PROTECT)
    module_enrollment = models.ForeignKey("academics.ModuleEnrollment", on_delete=models.PROTECT)
    student = models.ForeignKey("accounts.StudentProfile", on_delete=models.PROTECT)
    evidence = models.JSONField()
    evidence_digest = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "am_result_snapshot"
        constraints = [
            models.UniqueConstraint(fields=["result_sheet", "student"], name="am_snapshot_sheet_student"),
            models.UniqueConstraint(fields=["result_sheet", "module_enrollment"], name="am_snapshot_sheet_enrollment"),
        ]


class Publication(models.Model):
    term = models.ForeignKey("academics.Term", on_delete=models.PROTECT)
    scope_code = models.CharField(max_length=24)
    scope_id = models.PositiveBigIntegerField()
    sheets = models.ManyToManyField(ResultSheet, db_table="am_publication_sheet")
    manifest_digest = models.CharField(max_length=64)
    state = models.CharField(max_length=12, default="prepared")
    revision = models.PositiveIntegerField(default=1)
    published_at = models.DateTimeField(null=True)
    published_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True)

    class Meta:
        db_table = "am_publication"


class PublicationEntry(models.Model):
    publication = models.ForeignKey(Publication, related_name="entries", on_delete=models.PROTECT)
    snapshot = models.OneToOneField(ResultSnapshot, related_name="publication_entry", on_delete=models.PROTECT)

    class Meta:
        db_table = "am_publication_entry"
