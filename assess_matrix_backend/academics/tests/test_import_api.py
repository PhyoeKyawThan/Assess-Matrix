from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from academics.import_template import _sheet, build_workbook
from academics.models import (
    AcademicYear,
    CurriculumModule,
    Module,
    ModuleEnrollment,
    Program,
    ProgramSemester,
    TeachingAssignment,
    Term,
    TermCurriculumModule,
    TermPlacement,
    TermProgram,
    TermProgramSemester,
)
from accounts.models import RoleAssignment, StudentProfile, UserAccount
from accounts.tests.test_account_contract import assert_contract


def populated_workbook(term, placements, assignments):
    source = build_workbook(term.academic_year, term.term_number, term)
    with ZipFile(BytesIO(source)) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    placement_rows = [["student_email", "display_name", "program_code", "semester_number", "roll_number", "section_code"], *placements]
    assignment_rows = [["program_code", "semester_number", "module_code", "module_name", "section_code", "lecturer_email", "lecturer_name"], *assignments]
    files["xl/worksheets/sheet2.xml"] = _sheet(placement_rows).encode()
    files["xl/worksheets/sheet3.xml"] = _sheet(assignment_rows).encode()
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return output.getvalue()


@override_settings(ALLOWED_HOSTS=["testserver", "localhost"])
class AcademicImportApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.admin = UserAccount.objects.create_user("import.admin@example.invalid", "Synthetic-Password-482!", display_name="Synthetic Administrator")
        RoleAssignment.objects.create(user=self.admin, role="administrator")
        self.affairs = UserAccount.objects.create_user("import.affairs@example.invalid", "Synthetic-Password-482!", display_name="Synthetic Affairs")
        RoleAssignment.objects.create(user=self.affairs, role="student_affairs")
        self.year = AcademicYear.objects.create(label="2026-2027", start_date="2026-09-01", end_date="2027-08-31")
        self.term = Term.objects.create(academic_year=self.year, term_number=1, start_date="2026-09-01", end_date="2027-01-31")
        self.program = Program.objects.create(code="CS", name="Computer Science")
        semester = ProgramSemester.objects.create(program=self.program, semester_number=3)
        self.module = Module.objects.create(code="CS301", name="Synthetic Module", semester_number=3)
        self.mapping = CurriculumModule.objects.create(module=self.module, program_semester=semester)

    def login(self, user, role):
        result = self.client.post("/api/v2/auth/login", {"login_id": user.email, "password": "Synthetic-Password-482!", "client_kind": "native", "role_context": role}, format="json")
        self.assertEqual(result.status_code, 200, result.content)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {result.json()['data']['access_token']}")

    def preview(self, user, role, raw, key="import-preview-key-0001"):
        self.login(user, role)
        upload = SimpleUploadedFile("term.xlsx", raw, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        return self.client.post("/api/v2/academic-imports/previews", {"term_id": str(self.term.pk), "file": upload}, format="multipart", HTTP_IDEMPOTENCY_KEY=key)

    def test_preview_confirm_creates_email_accounts_profiles_placements_and_multiple_assignments(self):
        raw = populated_workbook(self.term,
            [["student.one@example.invalid", "Synthetic Student", "CS", 3, "00120", "A"]],
            [["CS", 3, "CS301", "Synthetic Module", "A", "lecturer.one@example.invalid", "Synthetic Lecturer One"],
             ["CS", 3, "CS301", "Synthetic Module", "A", "lecturer.two@example.invalid", "Synthetic Lecturer Two"]])
        preview = self.preview(self.admin, "administrator", raw)
        assert_contract(self, preview, "/academic-imports/previews", "post")
        self.assertEqual(preview.status_code, 201, preview.content)
        data = preview.json()["data"]
        self.assertEqual(data["errors"], [])
        self.assertEqual(len([w for w in data["warnings"] if w["code"] == "multiple_lecturers"]), 2)
        self.assertEqual(data["proposed_counts"]["accounts_created"], 3)
        self.assertEqual(data["proposed_counts"]["term_programs_created"], 1)
        self.assertEqual(data["proposed_counts"]["term_program_semesters_created"], 1)
        self.assertEqual(data["proposed_counts"]["term_curriculum_modules_created"], 1)
        self.assertEqual(UserAccount.objects.count(), 2)
        batch_id = data["id"]
        confirmed = self.client.post(f"/api/v2/academic-imports/{batch_id}/confirm", {"preview_digest": data["preview_digest"], "base_revision": data["base_revision"]}, format="json", HTTP_IF_MATCH='"1"', HTTP_IDEMPOTENCY_KEY="import-confirm-key-0001")
        assert_contract(self, confirmed, "/academic-imports/{batch_id}/confirm", "post")
        self.assertEqual(confirmed.status_code, 200, confirmed.content)
        self.assertEqual(confirmed.json()["data"]["state"], "confirmed")
        student = UserAccount.objects.get(email="student.one@example.invalid")
        self.assertTrue(student.check_password(student.email))
        self.assertTrue(student.password_change_required)
        self.assertTrue(StudentProfile.objects.filter(user=student).exists())
        self.assertEqual(RoleAssignment.objects.filter(user=student, role="student", active=True).count(), 1)
        self.assertEqual(TermPlacement.objects.get(student__user=student, term=self.term).roll_number, "00120")
        self.assertEqual(ModuleEnrollment.objects.count(), 1)
        self.assertTrue(TermProgram.objects.filter(term=self.term, program=self.program, is_active=True).exists())
        self.assertTrue(TermProgramSemester.objects.filter(term_program__term=self.term, program_semester=self.mapping.program_semester, is_active=True).exists())
        self.assertTrue(TermCurriculumModule.objects.filter(term_program_semester__term_program__term=self.term, curriculum_module=self.mapping, is_active=True).exists())
        self.assertEqual(TeachingAssignment.objects.filter(ended_at__isnull=True).count(), 2)
        self.term.refresh_from_db()
        self.assertEqual(self.term.setup_revision, 2)
        replay = self.client.post(f"/api/v2/academic-imports/{batch_id}/confirm", {"preview_digest": data["preview_digest"], "base_revision": data["base_revision"]}, format="json", HTTP_IF_MATCH='"1"', HTTP_IDEMPOTENCY_KEY="import-confirm-key-0001")
        self.assertEqual(replay.json(), confirmed.json())
        history = self.client.get(f"/api/v2/terms/{self.term.pk}/import-history")
        assert_contract(self, history, "/terms/{term_id}/import-history", "get")
        self.assertEqual(history.json()["data"]["page"]["total"], 1)

    def test_later_term_import_reuses_account_profile_and_password(self):
        student = UserAccount.objects.create_user("student.stable@example.invalid", "Synthetic-Original-Password-481!", display_name="Original Student Name")
        RoleAssignment.objects.create(user=student, role="student")
        profile = StudentProfile.objects.create(user=student)
        year_two = AcademicYear.objects.create(label="2027-2028", start_date="2027-09-01", end_date="2028-08-31")
        term_two = Term.objects.create(academic_year=year_two, term_number=1, start_date="2027-09-01", end_date="2028-01-31")
        raw = populated_workbook(term_two,
            [[" STUDENT.STABLE@EXAMPLE.INVALID ", "Changed Workbook Name", "CS", 3, "00240", "B"]], [])
        self.login(self.admin, "administrator")
        upload = SimpleUploadedFile("term-two.xlsx", raw, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        preview = self.client.post("/api/v2/academic-imports/previews", {"term_id": str(term_two.pk), "file": upload}, format="multipart", HTTP_IDEMPOTENCY_KEY="import-preview-key-0003")
        self.assertEqual(preview.status_code, 201, preview.content)
        confirmed = self.client.post(f"/api/v2/academic-imports/{preview.json()['data']['id']}/confirm", {"preview_digest": preview.json()["data"]["preview_digest"], "base_revision": preview.json()["data"]["base_revision"]}, format="json", HTTP_IF_MATCH='"1"', HTTP_IDEMPOTENCY_KEY="import-confirm-key-0002")
        self.assertEqual(confirmed.status_code, 200, confirmed.content)
        student.refresh_from_db()
        self.assertEqual(StudentProfile.objects.get(user=student).pk, profile.pk)
        self.assertEqual(student.display_name, "Original Student Name")
        self.assertTrue(student.check_password("Synthetic-Original-Password-481!"))
        self.assertEqual(TermPlacement.objects.get(student=profile, term=term_two).section_code, "B")

    def test_import_without_explicit_module_assignment_does_not_derive_roster_modules(self):
        raw = populated_workbook(self.term,
            [["student.no.modules@example.invalid", "Synthetic Student", "CS", 3, "00320", "A"]], [])
        preview = self.preview(self.admin, "administrator", raw, "import-preview-key-0005")
        self.assertEqual(preview.status_code, 201, preview.content)
        self.assertEqual(preview.json()["data"]["proposed_counts"]["term_curriculum_modules_created"], 0)
        self.assertEqual(preview.json()["data"]["proposed_counts"]["enrollments_created"], 0)
        batch = preview.json()["data"]
        confirmed = self.client.post(f"/api/v2/academic-imports/{batch['id']}/confirm", {"preview_digest": batch["preview_digest"], "base_revision": batch["base_revision"]}, format="json", HTTP_IF_MATCH='"1"', HTTP_IDEMPOTENCY_KEY="import-confirm-key-0005")
        self.assertEqual(confirmed.status_code, 200, confirmed.content)
        self.assertFalse(ModuleEnrollment.objects.exists())
        repeat = self.preview(self.admin, "administrator", raw, "import-preview-key-0006").json()["data"]["proposed_counts"]
        self.assertEqual(repeat["term_programs_created"], 0)
        self.assertEqual(repeat["term_programs_existing"], 1)
        self.assertEqual(repeat["term_program_semesters_created"], 0)
        self.assertEqual(repeat["term_program_semesters_existing"], 1)

    def test_student_affairs_can_preview_and_errors_block_confirmation(self):
        raw = populated_workbook(self.term,
            [["student.one@example.invalid", "", "CS", 3, "001", "A"]], [])
        preview = self.preview(self.affairs, "student_affairs", raw, "import-preview-key-0002")
        assert_contract(self, preview, "/academic-imports/previews", "post")
        self.assertEqual(preview.status_code, 201, preview.content)
        batch = preview.json()["data"]
        self.assertTrue(any(error["code"] == "display_name_required" for error in batch["errors"]))
        blocked = self.client.post(f"/api/v2/academic-imports/{batch['id']}/confirm", {"preview_digest": batch["preview_digest"], "base_revision": batch["base_revision"]}, format="json", HTTP_IF_MATCH='"1"', HTTP_IDEMPOTENCY_KEY="import-confirm-key-0002")
        assert_contract(self, blocked, "/academic-imports/{batch_id}/confirm", "post")
        self.assertEqual(blocked.status_code, 409)
        self.assertEqual(UserAccount.objects.count(), 2)

