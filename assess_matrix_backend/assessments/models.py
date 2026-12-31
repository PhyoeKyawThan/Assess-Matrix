from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from academics.models import CurriculumModule, ModuleOffering, Term


class AssessmentCategory(models.Model):
    code = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=120)
    is_active = models.BooleanField(default=True)
    revision = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "am_assessment_category"
        ordering = ["code", "id"]
        constraints = [models.CheckConstraint(condition=models.Q(revision__gte=1), name="am_assessment_category_revision_positive")]

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        self.name = self.name.strip()
        super().save(*args, **kwargs)


class AssessmentPlan(models.Model):
    STATES = [("draft", "Draft"), ("active", "Active"), ("retired", "Retired")]

    term = models.ForeignKey(Term, related_name="assessment_plans", on_delete=models.PROTECT)
    curriculum_module = models.ForeignKey(CurriculumModule, related_name="assessment_plans", on_delete=models.PROTECT)
    total_mark = models.DecimalField(max_digits=5, decimal_places=2)
    scheduled_start_at = models.DateTimeField(null=True, blank=True)
    scheduled_end_at = models.DateTimeField(null=True, blank=True)
    state = models.CharField(max_length=24, choices=STATES, default="draft")
    revision = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="created_assessment_plans", on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "am_assessment_plan"
        ordering = ["term_id", "curriculum_module__module__code", "id"]
        constraints = [
            models.UniqueConstraint(fields=["term", "curriculum_module"], name="am_unique_term_curriculum_plan"),
            models.CheckConstraint(condition=models.Q(total_mark__gt=0, total_mark__lte=Decimal("100.00")), name="am_plan_total_positive_max_100"),
            models.CheckConstraint(
                condition=(models.Q(scheduled_start_at__isnull=True, scheduled_end_at__isnull=True)
                           | models.Q(scheduled_start_at__isnull=False, scheduled_end_at__isnull=False, scheduled_start_at__lt=models.F("scheduled_end_at"))),
                name="am_plan_schedule_ordered",
            ),
            models.CheckConstraint(condition=models.Q(revision__gte=1), name="am_assessment_plan_revision_positive"),
        ]

    def clean(self):
        errors = {}
        if self.scheduled_start_at is None and self.scheduled_end_at is not None:
            errors["scheduled_start_at"] = "Provide both plan schedule endpoints or leave both empty."
        if self.scheduled_start_at is not None and self.scheduled_end_at is None:
            errors["scheduled_end_at"] = "Provide both plan schedule endpoints or leave both empty."
        if self.scheduled_start_at and self.scheduled_end_at and self.scheduled_start_at >= self.scheduled_end_at:
            errors["scheduled_end_at"] = "Plan end time must be later than its start time."
        if self.term_id and self.curriculum_module_id:
            eligible = self.term.term_programs.filter(
                is_active=True,
                term_program_semesters__is_active=True,
                term_program_semesters__program_semester_id=self.curriculum_module.program_semester_id,
                term_program_semesters__term_curriculum_modules__is_active=True,
                term_program_semesters__term_curriculum_modules__curriculum_module_id=self.curriculum_module_id,
            ).exists()
            if not eligible:
                errors["curriculum_module"] = "The curriculum module must be active in this term."
            if self.term.state == "archived":
                errors["term"] = "Archived terms are read-only."
        if self.state == "active" and self.pk:
            total = self.categories.aggregate(total=models.Sum("allocated_marks"))["total"] or Decimal("0.00")
            if total != self.total_mark:
                errors["categories"] = "Category allocations must sum exactly to the plan total before activation."
            if not self.categories.exists():
                errors["categories"] = "At least one category allocation is required before activation."
        if errors:
            raise ValidationError(errors)


class PlanCategory(models.Model):
    assessment_plan = models.ForeignKey(AssessmentPlan, related_name="categories", on_delete=models.PROTECT)
    assessment_category = models.ForeignKey(AssessmentCategory, related_name="plan_allocations", on_delete=models.PROTECT)
    allocated_marks = models.DecimalField(max_digits=5, decimal_places=2)
    position = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])

    class Meta:
        db_table = "am_plan_category"
        ordering = ["position", "id"]
        constraints = [
            models.UniqueConstraint(fields=["assessment_plan", "assessment_category"], name="am_unique_plan_category"),
            models.UniqueConstraint(fields=["assessment_plan", "position"], name="am_unique_plan_category_position"),
            models.CheckConstraint(condition=models.Q(allocated_marks__gt=0, allocated_marks__lte=Decimal("100.00")), name="am_plan_category_marks_positive"),
            models.CheckConstraint(condition=models.Q(position__gte=1), name="am_plan_category_position_positive"),
        ]

    def clean(self):
        errors = {}
        if self.assessment_plan_id and self.assessment_category_id and not self.assessment_category.is_active:
            if not PlanCategory.objects.filter(pk=self.pk, assessment_category_id=self.assessment_category_id).exists():
                errors["assessment_category"] = "Choose an active assessment category."
        if self.assessment_plan_id and self.assessment_plan.state != "draft":
            errors["assessment_plan"] = "Only draft plans can change category allocations."
        if errors:
            raise ValidationError(errors)


class AssessmentItem(models.Model):
    MODES = [("online", "Online"), ("in_person", "In person"), ("hybrid", "Hybrid")]
    STATES = [("draft", "Draft"), ("published", "Published"), ("closed", "Closed"), ("cancelled", "Cancelled")]

    assessment_plan = models.ForeignKey(AssessmentPlan, related_name="items", on_delete=models.PROTECT)
    plan_category = models.ForeignKey(PlanCategory, related_name="items", on_delete=models.PROTECT)
    module_offering = models.ForeignKey(ModuleOffering, related_name="assessment_items", on_delete=models.PROTECT)
    item_code = models.CharField(max_length=64)
    item_name = models.CharField(max_length=200)
    distributed_mark = models.DecimalField(max_digits=5, decimal_places=2)
    mode_code = models.CharField(max_length=24, choices=MODES)
    opens_at = models.DateTimeField(null=True, blank=True)
    closes_at = models.DateTimeField(null=True, blank=True)
    state = models.CharField(max_length=24, choices=STATES, default="draft")
    revision = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "am_assessment_item"
        ordering = ["module_offering__section_code", "item_code", "id"]
        constraints = [
            models.UniqueConstraint(fields=["module_offering", "item_code"], name="am_unique_offering_item_code"),
            models.CheckConstraint(condition=models.Q(distributed_mark__gt=0, distributed_mark__lte=Decimal("100.00")), name="am_item_marks_positive"),
            models.CheckConstraint(
                condition=(models.Q(opens_at__isnull=True, closes_at__isnull=True)
                           | models.Q(opens_at__isnull=False, closes_at__isnull=False, opens_at__lt=models.F("closes_at"))),
                name="am_item_window_ordered",
            ),
            models.CheckConstraint(condition=models.Q(revision__gte=1), name="am_assessment_item_revision_positive"),
        ]

    def clean(self):
        errors = {}
        if self.assessment_plan_id and self.module_offering_id:
            if (self.assessment_plan.term_id != self.module_offering.term_id
                    or self.assessment_plan.curriculum_module_id != self.module_offering.curriculum_module_id):
                errors["module_offering"] = "The offering must belong to the assessment plan's term and curriculum module."
        if self.plan_category_id and self.assessment_plan_id and self.plan_category.assessment_plan_id != self.assessment_plan_id:
            errors["plan_category"] = "The plan category must belong to the selected assessment plan."
        if self.plan_category_id and self.distributed_mark and self.distributed_mark > self.plan_category.allocated_marks:
            errors["distributed_mark"] = "An item cannot exceed its plan category allocation."
        if self.opens_at is None and self.closes_at is not None:
            errors["opens_at"] = "Provide both item window endpoints or leave both empty."
        if self.opens_at is not None and self.closes_at is None:
            errors["closes_at"] = "Provide both item window endpoints or leave both empty."
        if self.assessment_plan_id and self.opens_at and self.closes_at:
            plan = self.assessment_plan
            if plan.scheduled_start_at and self.opens_at < plan.scheduled_start_at:
                errors["opens_at"] = "Item window must start within the plan schedule."
            if plan.scheduled_end_at and self.closes_at > plan.scheduled_end_at:
                errors["closes_at"] = "Item window must end within the plan schedule."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.item_code = self.item_code.strip().upper()
        self.item_name = self.item_name.strip()
        super().save(*args, **kwargs)


class AssessmentImportBatch(models.Model):
    STATES = [("previewed", "Previewed"), ("confirmed", "Confirmed"), ("expired", "Expired")]

    term = models.ForeignKey(Term, related_name="assessment_import_batches", on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="assessment_import_batches", on_delete=models.PROTECT)
    state = models.CharField(max_length=24, choices=STATES, default="previewed")
    source_sha256 = models.CharField(max_length=64)
    preview_digest = models.CharField(max_length=64)
    base_revision = models.PositiveIntegerField()
    expires_at = models.DateTimeField()
    errors = models.JSONField(default=list)
    warnings = models.JSONField(default=list)
    proposed_counts = models.JSONField(default=dict)
    staged_data = models.JSONField(default=dict)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "am_assessment_import_batch"
        indexes = [models.Index(fields=["term", "state", "created_at"], name="am_assess_import_idx")]
