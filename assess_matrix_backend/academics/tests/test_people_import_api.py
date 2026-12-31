from io import BytesIO
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from academics.import_template import _sheet
from academics.models import (
    AcademicYear,
    PeopleImportBatch,
    Program,
    ProgramSemester,
    Term,
    TermPlacement,
    TermProgram,
    TermProgramSemester,
)
from accounts.models import LecturerProfile, RoleAssignment, StudentProfile, UserAccount
from accounts.tests.test_account_contract import assert_contract


def people_xlsx(sheets):
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>' + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(1, len(sheets) + 1)) + "</Types>")
        archive.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        archive.writestr("xl/workbook.xml", '<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>' + "".join(f'<sheet name="{name}" sheetId="{index}" r:id="rId{index}"/>' for index, (name, _) in enumerate(sheets, start=1)) + "</sheets></workbook>")
        archive.writestr("xl/_rels/workbook.xml.rels", '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + "".join(f'<Relationship Id="rId{index}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{index}.xml"/>' for index in range(1, len(sheets) + 1)) + "</Relationships>")
        for index, (_, rows) in enumerate(sheets, start=1):
            archive.writestr(f"xl/worksheets/sheet{index}.xml", _sheet(rows))
    return output.getvalue()


def roll_call_rows(name="Synthetic Student"):
    return [[], [], [], [], ["Third Year (CS) Section (A)"], ["", "Roll Prefix", "Seat", "Student name"], [], ["", "3CS", 1, name]]


@override_settings(ALLOWED_HOSTS=["testserver", "localhost"])
class PeopleImportApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.admin = UserAccount.objects.create_user("people.admin@example.invalid", "Synthetic-Password-482!", display_name="Synthetic Administrator")
        RoleAssignment.objects.create(user=self.admin, role="administrator")
        self.student_affairs = UserAccount.objects.create_user("people.affairs@example.invalid", "Synthetic-Password-482!", display_name="Synthetic Affairs")
        RoleAssignment.objects.create(user=self.student_affairs, role="student_affairs")
        year = AcademicYear.objects.create(label="2026-2027", start_date="2026-09-01", end_date="2027-08-31")
        self.term = Term.objects.create(academic_year=year, term_number=1, start_date="2026-09-01", end_date="2027-01-31")
        self.program = Program.objects.create(code="CS", name="Synthetic Computer Science")
        semester = ProgramSemester.objects.create(program=self.program, semester_number=3)
        term_program = TermProgram.objects.create(term=self.term, program=self.program)
        TermProgramSemester.objects.create(term_program=term_program, program_semester=semester)

    def login(self, user, role):
        result = self.client.post("/api/v2/auth/login", {"login_id": user.email, "password": "Synthetic-Password-482!", "client_kind": "native", "role_context": role}, format="json")
        self.assertEqual(result.status_code, 200, result.content)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {result.json()['data']['access_token']}")

    def test_student_roll_call_preview_is_read_only_and_confirmation_creates_account_and_placement(self):
        raw = people_xlsx([("3CS (A)", roll_call_rows())])
        self.login(self.admin, "administrator")
        first = SimpleUploadedFile("roll-call-a.xlsx", raw, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        duplicate = SimpleUploadedFile("roll-call-copy.xlsx", raw, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        preview = self.client.post("/api/v2/people-import-previews", {"kind": "student_roll_call", "term_id": str(self.term.pk), "files": [first, duplicate]}, format="multipart", HTTP_IDEMPOTENCY_KEY="people-preview-key-0001")
        assert_contract(self, preview, "/people-import-previews", "post")
        self.assertEqual(preview.status_code, 201, preview.content)
        data = preview.json()["data"]
        self.assertEqual(data["errors"], [])
        self.assertEqual(len(data["rows"]), 1)
        self.assertEqual(data["rows"][0]["email"], "student1@gmail.com")
        self.assertEqual(data["rows"][0]["roll_number"], "3CS1")
        self.assertEqual(data["proposed_counts"]["source_rows_deduplicated"], 1)
        self.assertEqual(UserAccount.objects.count(), 2)
        batch = PeopleImportBatch.objects.get(pk=data["id"])
        self.assertEqual(batch.state, "previewed")
        detail = self.client.get(f"/api/v2/people-import-previews/{data['id']}")
        assert_contract(self, detail, "/people-import-previews/{batch_id}", "get")
        self.assertEqual(detail.json()["data"]["id"], data["id"])
        history = self.client.get("/api/v2/people-import-previews?kind=student_roll_call")
        assert_contract(self, history, "/people-import-previews", "get")
        self.assertEqual(history.json()["data"]["page"]["total"], 1)
        confirmed = self.client.post(f"/api/v2/people-import-previews/{data['id']}/confirm", {"preview_digest": data["preview_digest"]}, format="json", HTTP_IDEMPOTENCY_KEY="people-confirm-key-0001")
        assert_contract(self, confirmed, "/people-import-previews/{batch_id}/confirm", "post")
        self.assertEqual(confirmed.status_code, 200, confirmed.content)
        student = UserAccount.objects.get(email="student1@gmail.com")
        self.assertTrue(student.check_password(student.email))
        self.assertTrue(student.password_change_required)
        self.assertTrue(StudentProfile.objects.filter(user=student).exists())
        self.assertEqual(RoleAssignment.objects.filter(user=student, role="student", active=True).count(), 1)
        self.assertEqual(TermPlacement.objects.get(student__user=student, term=self.term).roll_number, "3CS1")
        replay = self.client.post(f"/api/v2/people-import-previews/{data['id']}/confirm", {"preview_digest": data["preview_digest"]}, format="json", HTTP_IDEMPOTENCY_KEY="people-confirm-key-0001")
        self.assertEqual(replay.json(), confirmed.json())

    def test_exact_roll_then_explicit_reconciliation(self):
        from django.core.management import call_command

        from academics.models import CurriculumModule, Module, ModuleEnrollment, TermCurriculumModule
        parent = TermProgramSemester.objects.get(term_program__term=self.term)
        mapping = CurriculumModule.objects.create(program_semester=parent.program_semester,
            module=Module.objects.create(code="CS303", name="Synthetic", semester_number=3))
        TermCurriculumModule.objects.create(term_program_semester=parent, curriculum_module=mapping)
        rows = roll_call_rows()
        rows[-1][2] = "007"
        emails = [["program_code", "semester_number", "section_code", "roll_number", "email"],
                  ["CS", 3, "A", "3CS007", "test.student@example.invalid"]]
        raw = people_xlsx([("3CS (A)", rows), ("StudentEmails", emails)])
        self.login(self.admin, "administrator")
        preview = self.client.post("/api/v2/people-import-previews", {"kind": "student_roll_call",
            "term_id": str(self.term.pk), "files": [SimpleUploadedFile("roll.xlsx", raw)]},
            format="multipart", HTTP_IDEMPOTENCY_KEY="exact-roll-preview-001")
        self.assertEqual(preview.status_code, 201, preview.content)
        batch = preview.json()["data"]
        self.assertEqual(batch["errors"], [])
        confirm = self.client.post(f"/api/v2/people-import-previews/{batch['id']}/confirm",
            {"preview_digest": batch["preview_digest"]}, format="json", HTTP_IDEMPOTENCY_KEY="exact-roll-confirm-001")
        self.assertEqual(confirm.status_code, 200, confirm.content)
        self.assertFalse(ModuleEnrollment.objects.exists())
        call_command("reconcile_rosters", term_id=self.term.pk, apply=True)
        enrollment = ModuleEnrollment.objects.get()
        self.assertEqual(enrollment.term_placement.roll_number, "3CS007")
        self.assertEqual(enrollment.module_offering.section_code, "A")
        self.assertEqual(enrollment.term_placement.student.user.email, "test.student@example.invalid")

    def test_later_student_roll_call_maps_stable_email_and_preserves_account(self):
        student = UserAccount.objects.create_user("stable.student@example.invalid", "Synthetic-Original-Password-481!", display_name="Original Synthetic Name")
        RoleAssignment.objects.create(user=student, role="student")
        StudentProfile.objects.create(user=student)
        PeopleImportBatch.objects.create(kind="student_roll_call", term=self.term, actor=self.admin, source_sha256="a" * 64, preview_digest="b" * 64, expires_at=timezone.now(), state="confirmed")
        year = AcademicYear.objects.create(label="2027-2028", start_date="2027-09-01", end_date="2028-08-31")
        next_term = Term.objects.create(academic_year=year, term_number=1, start_date="2027-09-01", end_date="2028-01-31")
        semester = ProgramSemester.objects.get(program=self.program, semester_number=3)
        term_program = TermProgram.objects.create(term=next_term, program=self.program)
        TermProgramSemester.objects.create(term_program=term_program, program_semester=semester)
        email_rows = [["program_code", "semester_number", "section_code", "roll_number", "email"], ["CS", 3, "A", "3CS1", " STABLE.STUDENT@EXAMPLE.INVALID "]]
        raw = people_xlsx([("3CS (A)", roll_call_rows("Changed Workbook Name")), ("StudentEmails", email_rows)])
        self.login(self.admin, "administrator")
        upload = SimpleUploadedFile("roll-call-next-term.xlsx", raw, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        preview = self.client.post("/api/v2/people-import-previews", {"kind": "student_roll_call", "term_id": str(next_term.pk), "files": [upload]}, format="multipart", HTTP_IDEMPOTENCY_KEY="people-preview-key-0004")
        assert_contract(self, preview, "/people-import-previews", "post")
        self.assertEqual(preview.status_code, 201, preview.content)
        data = preview.json()["data"]
        self.assertEqual(data["errors"], [])
        self.assertEqual(data["rows"][0]["email"], student.email)
        self.assertEqual(data["rows"][0]["profile_action"], "reuse")
        self.assertEqual(data["proposed_counts"]["accounts_created"], 0)
        confirmed = self.client.post(f"/api/v2/people-import-previews/{data['id']}/confirm", {"preview_digest": data["preview_digest"]}, format="json", HTTP_IDEMPOTENCY_KEY="people-confirm-key-0003")
        self.assertEqual(confirmed.status_code, 200, confirmed.content)
        student.refresh_from_db()
        self.assertEqual(student.display_name, "Original Synthetic Name")
        self.assertTrue(student.check_password("Synthetic-Original-Password-481!"))
        self.assertEqual(TermPlacement.objects.get(student__user=student, term=next_term).roll_number, "3CS1")

    def test_later_student_import_requires_email_mapping_and_admin_only_permission(self):
        PeopleImportBatch.objects.create(kind="student_roll_call", actor=self.admin, source_sha256="a" * 64, preview_digest="b" * 64, expires_at=timezone.now(), state="confirmed")
        raw = people_xlsx([("3CS (A)", roll_call_rows())])
        self.login(self.admin, "administrator")
        upload = SimpleUploadedFile("roll-call.xlsx", raw, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        preview = self.client.post("/api/v2/people-import-previews", {"kind": "student_roll_call", "term_id": str(self.term.pk), "files": [upload]}, format="multipart", HTTP_IDEMPOTENCY_KEY="people-preview-key-0002")
        self.assertEqual(preview.status_code, 201, preview.content)
        assert_contract(self, preview, "/people-import-previews", "post")
        self.assertTrue(any(issue["code"] == "missing_email_mapping" for issue in preview.json()["data"]["errors"]))
        self.assertIsNone(preview.json()["data"]["rows"][0]["email"])
        self.client.credentials()
        self.login(self.student_affairs, "student_affairs")
        denied = self.client.get("/api/v2/people-import-previews")
        self.assertEqual(denied.status_code, 403)

    def test_lecturer_timetable_preview_and_confirmation_reuse_synthetic_names(self):
        self.login(self.admin, "administrator")
        timetable_rows = [
            ["SYN-CS301", "Synthetic Module", "", "", "", "Synthetic Lecturer One၊ Synthetic Lecturer Two"],
            ["SYN-CS302", "Another Synthetic Module", "", "", "", "Synthetic Lecturer Two"],
        ]
        uploaded = SimpleUploadedFile("synthetic-timetable.xls", b"synthetic only", content_type="application/vnd.ms-excel")
        with patch("academics.people_import_api._workbook", return_value={"Schedule": timetable_rows}):
            preview = self.client.post("/api/v2/people-import-previews", {"kind": "lecturer_timetable", "files": [uploaded]}, format="multipart", HTTP_IDEMPOTENCY_KEY="people-preview-key-0003")
        assert_contract(self, preview, "/people-import-previews", "post")
        self.assertEqual(preview.status_code, 201, preview.content)
        data = preview.json()["data"]
        self.assertEqual(len(data["rows"]), 2)
        self.assertEqual(data["proposed_counts"]["accounts_created"], 2)
        self.assertIsNone(data["term_id"])
        confirmed = self.client.post(f"/api/v2/people-import-previews/{data['id']}/confirm", {"preview_digest": data["preview_digest"]}, format="json", HTTP_IDEMPOTENCY_KEY="people-confirm-key-0002")
        assert_contract(self, confirmed, "/people-import-previews/{batch_id}/confirm", "post")
        self.assertEqual(confirmed.status_code, 200, confirmed.content)
        self.assertEqual(LecturerProfile.objects.count(), 2)
        self.assertEqual(UserAccount.objects.filter(email__startswith="lecturer").count(), 2)
        mapping_rows = [["lecturer_name", "email"], ["Synthetic Lecturer One", "lecturer1@gmail.com"], ["Synthetic Lecturer Two", "lecturer2@gmail.com"]]
        second_upload = SimpleUploadedFile("synthetic-timetable-reimport.xls", b"synthetic mapped workbook", content_type="application/vnd.ms-excel")
        with patch("academics.people_import_api._workbook", return_value={"Schedule": timetable_rows, "LecturerEmails": mapping_rows}):
            remap_preview = self.client.post("/api/v2/people-import-previews", {"kind": "lecturer_timetable", "files": [second_upload]}, format="multipart", HTTP_IDEMPOTENCY_KEY="people-preview-key-0005")
        assert_contract(self, remap_preview, "/people-import-previews", "post")
        self.assertEqual(remap_preview.status_code, 201, remap_preview.content)
        self.assertEqual(remap_preview.json()["data"]["errors"], [])
        self.assertEqual(remap_preview.json()["data"]["proposed_counts"]["accounts_created"], 0)
        self.assertTrue(all(row["profile_action"] == "reuse" for row in remap_preview.json()["data"]["rows"]))
