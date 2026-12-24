from io import BytesIO
from zipfile import ZipFile

from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import RoleAssignment, UserAccount
from academics.models import AcademicYear, CurriculumModule, Module, Program, ProgramSemester, Term


@override_settings(ALLOWED_HOSTS=["testserver", "localhost"])
class AcademicImportTemplateTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.admin = UserAccount.objects.create_user("template.admin@example.invalid", "Synthetic-Password-482!", display_name="Synthetic Administrator")
        RoleAssignment.objects.create(user=self.admin, role="administrator")
        login = self.client.post("/api/v2/auth/login", {"login_id": self.admin.login_id, "password": "Synthetic-Password-482!", "client_kind": "native"}, format="json")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.json()['data']['access_token']}")
        year = AcademicYear.objects.create(label="2026-2027", start_date="2026-09-01", end_date="2027-08-31")
        self.term = Term.objects.create(academic_year=year, term_number=1, start_date="2026-09-01", end_date="2027-01-31")
        program = Program.objects.create(code="CS", name="Computer Science")
        semester = ProgramSemester.objects.create(program=program, semester_number=1)
        module = Module.objects.create(code="CS101", name="Foundations", semester_number=1)
        self.mapping = CurriculumModule.objects.create(module=module, program_semester=semester)

    def test_download_matches_approved_binary_contract_and_carries_stable_mapping_ids(self):
        response = self.client.get(f"/api/v2/academic-imports/template?academic_year_id={self.term.academic_year_id}&term_number=1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        self.assertIn("v1.1.xlsx", response["Content-Disposition"])
        with ZipFile(BytesIO(response.content)) as workbook:
            self.assertTrue(workbook.testzip() is None)
            names = workbook.read("xl/workbook.xml").decode()
            self.assertIn('name="Instructions"', names)
            self.assertIn('name="Placements"', names)
            self.assertIn('name="ModuleAssignments"', names)
            assignment_sheet = workbook.read("xl/worksheets/sheet3.xml").decode()
            self.assertIn("program_code", assignment_sheet)
            self.assertIn("CS101", assignment_sheet)
            self.assertIn("lecturer_email", assignment_sheet)
            placements_sheet = workbook.read("xl/worksheets/sheet2.xml").decode()
            self.assertIn("student_email", placements_sheet)

    def test_template_supports_unconfigured_term_and_student_role_is_forbidden(self):
        not_yet_configured = self.client.get(f"/api/v2/academic-imports/template?academic_year_id={self.term.academic_year_id}&term_number=2")
        self.assertEqual(not_yet_configured.status_code, 200)
        with ZipFile(BytesIO(not_yet_configured.content)) as workbook:
            metadata = workbook.read("xl/worksheets/sheet1.xml").decode()
            self.assertIn('term_id', metadata)
            self.assertIn('inlineStr', metadata)

        missing_year = self.client.get("/api/v2/academic-imports/template?academic_year_id=99999&term_number=2")
        self.assertEqual(missing_year.status_code, 404)

        student = UserAccount.objects.create_user("template.student@example.invalid", "Synthetic-Password-482!", display_name="Synthetic Student")
        RoleAssignment.objects.create(user=student, role="student")
        login = self.client.post("/api/v2/auth/login", {"login_id": student.login_id, "password": "Synthetic-Password-482!", "client_kind": "native"}, format="json")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.json()['data']['access_token']}")
        denied = self.client.get(f"/api/v2/academic-imports/template?academic_year_id={self.term.academic_year_id}&term_number=1")
        self.assertEqual(denied.status_code, 403)
