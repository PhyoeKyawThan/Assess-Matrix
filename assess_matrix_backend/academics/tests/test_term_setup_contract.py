from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import RoleAssignment, UserAccount
from accounts.tests.test_account_contract import assert_contract
from academics.models import AcademicYear, CurriculumModule, Module, Program, ProgramSemester, Term


@override_settings(ALLOWED_HOSTS=["testserver", "localhost"])
class TermSetupContractTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.admin = UserAccount.objects.create_user("termsetup.admin@example.invalid", "Synthetic-Password-482!", display_name="Synthetic Administrator")
        RoleAssignment.objects.create(user=self.admin, role="administrator")
        self.affairs = UserAccount.objects.create_user("termsetup.affairs@example.invalid", "Synthetic-Password-482!", display_name="Synthetic Affairs")
        RoleAssignment.objects.create(user=self.affairs, role="student_affairs")
        self.year = AcademicYear.objects.create(label="2026-2027", start_date="2026-09-01", end_date="2027-08-31")
        self.term = Term.objects.create(academic_year=self.year, term_number=1, start_date="2026-09-01", end_date="2027-01-31")
        self.program = Program.objects.create(code="CS", name="Computer Science")
        self.semester = ProgramSemester.objects.create(program=self.program, semester_number=1)
        self.module = Module.objects.create(code="CS101", name="Synthetic Foundations", semester_number=1)
        self.mapping = CurriculumModule.objects.create(module=self.module, program_semester=self.semester)
        self.login(self.admin, "administrator")

    def login(self, user, role):
        response = self.client.post("/api/v2/auth/login", {"login_id": user.email, "password": "Synthetic-Password-482!", "client_kind": "native", "role_context": role}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['data']['access_token']}")

    def test_hierarchy_create_read_bulk_skip_and_archive_status(self):
        program_response = self.client.post("/api/v2/term-programs", {"term_id": str(self.term.pk), "program_id": str(self.program.pk)}, format="json", HTTP_IDEMPOTENCY_KEY="termprogram-key-0001")
        assert_contract(self, program_response, "/term-programs", "post")
        self.assertEqual(program_response.status_code, 201, program_response.content)
        term_program = program_response.json()["data"]

        semester_response = self.client.post("/api/v2/term-program-semesters", {"term_program_id": term_program["id"], "program_semester_id": str(self.semester.pk)}, format="json", HTTP_IDEMPOTENCY_KEY="termsemester-key-0001")
        assert_contract(self, semester_response, "/term-program-semesters", "post")
        self.assertEqual(semester_response.status_code, 201, semester_response.content)
        term_semester = semester_response.json()["data"]
        self.assertEqual(term_semester["semester_number"], 1)

        payload = {"term_program_semester_id": term_semester["id"], "curriculum_module_ids": [str(self.mapping.pk)]}
        bulk = self.client.post("/api/v2/term-curriculum-modules/bulk", payload, format="json", HTTP_IDEMPOTENCY_KEY="termmodules-key-0001")
        assert_contract(self, bulk, "/term-curriculum-modules/bulk", "post")
        self.assertEqual(bulk.status_code, 201, bulk.content)
        self.assertEqual(len(bulk.json()["data"]["created"]), 1)
        link = bulk.json()["data"]["created"][0]

        skipped = self.client.post("/api/v2/term-curriculum-modules/bulk", payload, format="json", HTTP_IDEMPOTENCY_KEY="termmodules-key-0002")
        self.assertEqual(skipped.status_code, 201, skipped.content)
        self.assertEqual(skipped.json()["data"]["created"], [])
        self.assertEqual(skipped.json()["data"]["skipped_existing"], [str(self.mapping.pk)])
        listed = self.client.get(f"/api/v2/term-curriculum-modules?term_program_semester_id={term_semester['id']}")
        assert_contract(self, listed, "/term-curriculum-modules", "get")
        self.assertEqual(listed.json()["data"]["page"]["total"], 1)

        archived = self.client.patch(f"/api/v2/term-curriculum-modules/{link['id']}", {"is_active": False}, format="json", HTTP_IF_MATCH='"1"')
        assert_contract(self, archived, "/term-curriculum-modules/{resource_id}", "patch")
        self.assertEqual(archived.status_code, 200, archived.content)
        self.assertFalse(archived.json()["data"]["is_active"])
        restored = self.client.patch(f"/api/v2/term-curriculum-modules/{link['id']}", {"is_active": True}, format="json", HTTP_IF_MATCH='"2"')
        self.assertEqual(restored.status_code, 200, restored.content)

    def test_mismatched_semester_and_archived_term_are_rejected(self):
        other = Program.objects.create(code="CT", name="Computing Technology")
        wrong_semester = ProgramSemester.objects.create(program=other, semester_number=1)
        response = self.client.post("/api/v2/term-programs", {"term_id": str(self.term.pk), "program_id": str(self.program.pk)}, format="json", HTTP_IDEMPOTENCY_KEY="termprogram-key-0002")
        self.assertEqual(response.status_code, 201, response.content)
        term_program = response.json()["data"]
        mismatch = self.client.post("/api/v2/term-program-semesters", {"term_program_id": term_program["id"], "program_semester_id": str(wrong_semester.pk)}, format="json", HTTP_IDEMPOTENCY_KEY="termsemester-key-0002")
        assert_contract(self, mismatch, "/term-program-semesters", "post")
        self.assertEqual(mismatch.status_code, 400)
        self.term.state = "archived"
        self.term.save(update_fields=["state"])
        archived = self.client.post("/api/v2/term-programs", {"term_id": str(self.term.pk), "program_id": str(other.pk)}, format="json", HTTP_IDEMPOTENCY_KEY="termprogram-key-0003")
        self.assertEqual(archived.status_code, 409, archived.content)

    def test_malformed_parent_filter_returns_validation_error(self):
        response = self.client.get("/api/v2/term-programs", {"term_id": f"{self.term.pk}?page=1", "page_size": 100})
        assert_contract(self, response, "/term-programs", "get")
        self.assertEqual(response.status_code, 400, response.content)

    def test_student_affairs_can_read_but_cannot_change_term_setup(self):
        self.login(self.affairs, "student_affairs")
        listing = self.client.get(f"/api/v2/term-programs?term_id={self.term.pk}")
        assert_contract(self, listing, "/term-programs", "get")
        self.assertEqual(listing.status_code, 200)
        denied = self.client.post("/api/v2/term-programs", {"term_id": str(self.term.pk), "program_id": str(self.program.pk)}, format="json", HTTP_IDEMPOTENCY_KEY="termprogram-key-0004")
        assert_contract(self, denied, "/term-programs", "post")
        self.assertEqual(denied.status_code, 403)
