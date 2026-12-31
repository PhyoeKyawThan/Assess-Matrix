from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


class CatalogTimestampModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class RevisedCatalogModel(CatalogTimestampModel):
    revision = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])

    class Meta:
        abstract = True


class AcademicYear(RevisedCatalogModel):
    STATES = [("draft", "Draft"), ("active", "Active"), ("archived", "Archived")]
    label = models.CharField(max_length=32, unique=True)
    start_date = models.DateField()
    end_date = models.DateField()
    state = models.CharField(max_length=24, choices=STATES, default="draft")

    class Meta:
        db_table = "am_academic_year"
        constraints = [models.CheckConstraint(condition=models.Q(end_date__gte=models.F("start_date")), name="am_year_dates_ordered")]
        ordering = ["-start_date", "id"]

    def clean(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": "End date must be on or after start date."})
        if self.pk and self.start_date and self.end_date and self.terms.exclude(start_date__gte=self.start_date, end_date__lte=self.end_date).exists():
            raise ValidationError({"start_date": "Academic year dates must continue to contain every configured term."})


class Term(CatalogTimestampModel):
    STATES = [("draft", "Draft"), ("active", "Active"), ("archived", "Archived")]
    academic_year = models.ForeignKey(AcademicYear, related_name="terms", on_delete=models.PROTECT)
    term_number = models.PositiveSmallIntegerField(choices=[(1, "Term 1"), (2, "Term 2")])
    start_date = models.DateField()
    end_date = models.DateField()
    setup_revision = models.PositiveIntegerField(default=1)
    assessment_revision = models.PositiveIntegerField(default=1)
    state = models.CharField(max_length=24, choices=STATES, default="draft")

    class Meta:
        db_table = "am_term"
        constraints = [
            models.UniqueConstraint(fields=["academic_year", "term_number"], name="am_unique_year_term_number"),
            models.CheckConstraint(condition=models.Q(term_number__in=[1, 2]), name="am_term_number_1_or_2"),
            models.CheckConstraint(condition=models.Q(end_date__gte=models.F("start_date")), name="am_term_dates_ordered"),
            models.CheckConstraint(condition=models.Q(setup_revision__gte=1), name="am_term_revision_positive"),
            models.CheckConstraint(condition=models.Q(assessment_revision__gte=1), name="am_term_assessment_revision_positive"),
        ]
        ordering = ["academic_year__start_date", "term_number", "id"]

    def clean(self):
        errors = {}
        if self.start_date and self.end_date and self.end_date < self.start_date:
            errors["end_date"] = "End date must be on or after start date."
        if self.academic_year_id and self.start_date and self.end_date:
            year = self.academic_year
            if self.start_date < year.start_date or self.end_date > year.end_date:
                errors["start_date"] = "Term dates must be within the academic year."
        if self.academic_year_id and self.start_date and self.end_date:
            overlap = Term.objects.filter(academic_year_id=self.academic_year_id, start_date__lte=self.end_date, end_date__gte=self.start_date).exclude(pk=self.pk)
            if overlap.exists():
                errors["start_date"] = "Term dates cannot overlap another term in the same academic year."
        if errors:
            raise ValidationError(errors)


class Program(RevisedCatalogModel):
    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=120)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "am_program"
        ordering = ["code", "id"]

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)


class ProgramSemester(RevisedCatalogModel):
    program = models.ForeignKey(Program, related_name="semesters", on_delete=models.PROTECT)
    semester_number = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "am_program_semester"
        constraints = [
            models.UniqueConstraint(fields=["program", "semester_number"], name="am_unique_program_semester"),
            models.CheckConstraint(condition=models.Q(semester_number__gte=1), name="am_semester_positive"),
        ]
        ordering = ["program__code", "semester_number", "id"]

    def clean(self):
        if self.pk and self.semester_number and self.curriculum_mappings.filter(is_active=True).exclude(
            module__semester_number=self.semester_number
        ).exists():
            raise ValidationError({"semester_number": "Active curriculum modules must use this program semester number."})


class Module(RevisedCatalogModel):
    code = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=200)
    semester_number = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "am_module"
        constraints = [models.CheckConstraint(condition=models.Q(semester_number__gte=1), name="am_module_semester_positive")]
        ordering = ["code", "id"]

    def clean(self):
        if self.pk and self.semester_number and self.curriculum_mappings.filter(is_active=True).exclude(
            program_semester__semester_number=self.semester_number
        ).exists():
            raise ValidationError({"semester_number": "Active curriculum mappings must use this module semester number."})

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)


class CurriculumModule(RevisedCatalogModel):
    module = models.ForeignKey(Module, related_name="curriculum_mappings", on_delete=models.PROTECT)
    program_semester = models.ForeignKey(ProgramSemester, related_name="curriculum_mappings", on_delete=models.PROTECT)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "am_curriculum_module"
        constraints = [models.UniqueConstraint(fields=["module", "program_semester"], name="am_unique_module_program_semester")]
        ordering = ["module__code", "program_semester__program__code", "program_semester__semester_number", "id"]

    def clean(self):
        if self.is_active and self.module_id and self.program_semester_id:
            if self.module.semester_number != self.program_semester.semester_number:
                raise ValidationError({"program_semester": "Active curriculum mappings must match the module semester number."})


class TermProgram(RevisedCatalogModel):
    term = models.ForeignKey(Term, related_name="term_programs", on_delete=models.PROTECT)
    program = models.ForeignKey(Program, related_name="term_programs", on_delete=models.PROTECT)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "am_term_program"
        constraints = [models.UniqueConstraint(fields=["term", "program"], name="am_unique_term_program")]
        ordering = ["term_id", "program__code", "id"]


class TermProgramSemester(RevisedCatalogModel):
    term_program = models.ForeignKey(TermProgram, related_name="term_program_semesters", on_delete=models.PROTECT)
    program_semester = models.ForeignKey(ProgramSemester, related_name="term_links", on_delete=models.PROTECT)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "am_term_program_semester"
        constraints = [models.UniqueConstraint(fields=["term_program", "program_semester"], name="am_unique_term_program_semester")]
        ordering = ["term_program__program__code", "program_semester__semester_number", "id"]

    def clean(self):
        if self.term_program_id and self.program_semester_id and self.term_program.program_id != self.program_semester.program_id:
            raise ValidationError({"program_semester": "The program semester must belong to the term program."})


class TermCurriculumModule(RevisedCatalogModel):
    term_program_semester = models.ForeignKey(TermProgramSemester, related_name="term_curriculum_modules", on_delete=models.PROTECT)
    curriculum_module = models.ForeignKey(CurriculumModule, related_name="term_links", on_delete=models.PROTECT)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "am_term_curriculum_module"
        constraints = [models.UniqueConstraint(fields=["term_program_semester", "curriculum_module"], name="am_unique_term_curriculum_module")]
        ordering = ["term_program_semester__term_program__program__code", "curriculum_module__module__code", "id"]

    def clean(self):
        if self.term_program_semester_id and self.curriculum_module_id and self.term_program_semester.program_semester_id != self.curriculum_module.program_semester_id:
            raise ValidationError({"curriculum_module": "The curriculum module must belong to the selected term program semester."})


class TermPlacement(models.Model):
    STATES = [("active", "Active"), ("inactive", "Inactive")]
    student = models.ForeignKey("accounts.StudentProfile", related_name="term_placements", on_delete=models.PROTECT)
    term = models.ForeignKey(Term, related_name="placements", on_delete=models.PROTECT)
    program = models.ForeignKey(Program, related_name="term_placements", on_delete=models.PROTECT)
    semester_number = models.PositiveSmallIntegerField()
    roll_number = models.CharField(max_length=64)
    section_code = models.CharField(max_length=32, blank=True, default="")
    state = models.CharField(max_length=16, choices=STATES, default="active")
    revision = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "am_term_placement"
        constraints = [models.UniqueConstraint(fields=["student", "term"], name="am_unique_student_term_placement"), models.CheckConstraint(condition=models.Q(semester_number__gte=1), name="am_placement_semester_positive"), models.CheckConstraint(condition=models.Q(revision__gte=1), name="am_placement_revision_positive")]
        indexes = [models.Index(fields=["term", "program", "semester_number", "section_code"], name="am_placement_cohort_idx")]


class ModuleOffering(models.Model):
    STATES = [("active", "Active"), ("inactive", "Inactive")]
    term = models.ForeignKey(Term, related_name="module_offerings", on_delete=models.PROTECT)
    curriculum_module = models.ForeignKey(CurriculumModule, related_name="offerings", on_delete=models.PROTECT)
    section_code = models.CharField(max_length=32, blank=True, default="")
    state = models.CharField(max_length=16, choices=STATES, default="active")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "am_module_offering"
        constraints = [models.UniqueConstraint(fields=["term", "curriculum_module", "section_code"], name="am_unique_term_curriculum_section")]
        indexes = [models.Index(fields=["term", "state"], name="am_offering_term_state_idx")]


class ModuleEnrollment(models.Model):
    STATES = [("active", "Active"), ("ended", "Ended")]
    module_offering = models.ForeignKey(ModuleOffering, related_name="enrollments", on_delete=models.PROTECT)
    term_placement = models.ForeignKey(TermPlacement, related_name="module_enrollments", on_delete=models.PROTECT)
    membership_state = models.CharField(max_length=16, choices=STATES, default="active")
    created_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "am_module_enrollment"
        constraints = [models.UniqueConstraint(fields=["module_offering", "term_placement"], name="am_unique_offering_placement")]
        indexes = [models.Index(fields=["module_offering", "membership_state"], name="am_enroll_offer_state_idx"), models.Index(fields=["term_placement", "membership_state"], name="am_enroll_place_state_idx")]


class TeachingAssignment(models.Model):
    RESPONSIBILITIES = [("responsible", "Responsible")]
    module_offering = models.ForeignKey(ModuleOffering, related_name="teaching_assignments", on_delete=models.PROTECT)
    lecturer = models.ForeignKey("accounts.LecturerProfile", related_name="teaching_assignments", on_delete=models.PROTECT)
    active_pair_key = models.CharField(max_length=64, null=True, blank=True, unique=True)
    responsibility_code = models.CharField(max_length=24, choices=RESPONSIBILITIES, default="responsible")
    assigned_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "am_teaching_assignment"
        indexes = [models.Index(fields=["module_offering", "ended_at"], name="am_assignment_offering_end_idx")]

    def save(self, *args, **kwargs):
        self.active_pair_key = f"{self.module_offering_id}:{self.lecturer_id}" if self.ended_at is None else None
        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = set(kwargs["update_fields"]) | {"active_pair_key"}
        super().save(*args, **kwargs)


class AcademicImportBatch(models.Model):
    STATES = [("previewed", "Previewed"), ("confirmed", "Confirmed"), ("expired", "Expired")]
    kind = models.CharField(max_length=32, default="academic_term_setup")
    term = models.ForeignKey(Term, related_name="import_batches", null=True, on_delete=models.PROTECT)
    actor = models.ForeignKey("accounts.UserAccount", related_name="academic_import_batches", on_delete=models.PROTECT)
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
        db_table = "am_academic_import_batch"
        indexes = [models.Index(fields=["term", "state"], name="am_import_term_state_idx")]


class ModuleImportBatch(models.Model):
    STATES = [("previewed", "Previewed"), ("confirmed", "Confirmed"), ("expired", "Expired")]
    actor = models.ForeignKey("accounts.UserAccount", related_name="module_import_batches", on_delete=models.PROTECT)
    state = models.CharField(max_length=24, choices=STATES, default="previewed")
    source_sha256 = models.CharField(max_length=64)
    preview_digest = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    errors = models.JSONField(default=list)
    proposed_counts = models.JSONField(default=dict)
    staged_data = models.JSONField(default=list)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "am_module_import_batch"
        indexes = [models.Index(fields=["state", "created_at"], name="am_mod_import_state_idx")]


class PeopleImportBatch(models.Model):
    KINDS = [("student_roll_call", "Student roll call"), ("lecturer_timetable", "Lecturer timetable")]
    STATES = [("previewed", "Previewed"), ("confirmed", "Confirmed"), ("expired", "Expired")]
    kind = models.CharField(max_length=32, choices=KINDS)
    term = models.ForeignKey(Term, related_name="people_import_batches", null=True, blank=True, on_delete=models.PROTECT)
    actor = models.ForeignKey("accounts.UserAccount", related_name="people_import_batches", on_delete=models.PROTECT)
    state = models.CharField(max_length=24, choices=STATES, default="previewed")
    source_sha256 = models.CharField(max_length=64)
    preview_digest = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    errors = models.JSONField(default=list)
    warnings = models.JSONField(default=list)
    proposed_counts = models.JSONField(default=dict)
    staged_data = models.JSONField(default=list)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "am_people_import_batch"
        indexes = [models.Index(fields=["kind", "state", "created_at"], name="am_people_import_idx")]
