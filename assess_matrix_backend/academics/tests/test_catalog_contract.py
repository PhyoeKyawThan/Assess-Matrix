from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import RoleAssignment, UserAccount
from accounts.tests.test_account_contract import assert_contract
from academics.models import AcademicYear, CurriculumModule, Module, Program, ProgramSemester, Term


@override_settings(ALLOWED_HOSTS=["testserver", "localhost"])
class CatalogContractTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.admin = UserAccount.objects.create_user("catalog.admin@example.invalid", "Synthetic-Password-482!", display_name="Catalog Administrator")
        RoleAssignment.objects.create(user=self.admin, role="administrator")
        response = self.client.post("/api/v2/auth/login", {"login_id": "catalog.admin@example.invalid", "password": "Synthetic-Password-482!", "client_kind": "native"}, format="json")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['data']['access_token']}")

    def create_year(self, label="2026-2027", start="2026-09-01", end="2027-08-31", key="catalog-year-key-0001"):
        response = self.client.post("/api/v2/academic-years", {"label": label, "start_date": start, "end_date": end}, format="json", HTTP_IDEMPOTENCY_KEY=key)
        assert_contract(self, response, "/academic-years", "post")
        return response

    def test_academic_year_create_list_patch_revision_and_stale_conflict(self):
        created = self.create_year()
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["data"]["revision"], 1)
        listed = self.client.get("/api/v2/academic-years?page=1&page_size=10")
        assert_contract(self, listed, "/academic-years", "get")
        identifier = created.json()["data"]["id"]
        updated = self.client.patch(f"/api/v2/academic-years/{identifier}", {"label": "2026-27"}, format="json", HTTP_IF_MATCH='"1"')
        assert_contract(self, updated, "/academic-years/{resource_id}", "patch")
        self.assertEqual(updated.json()["data"]["revision"], 2)
        stale = self.client.patch(f"/api/v2/academic-years/{identifier}", {"label": "stale"}, format="json", HTTP_IF_MATCH='"1"')
        assert_contract(self, stale, "/academic-years/{resource_id}", "patch")
        self.assertEqual(stale.status_code, 409)

    def test_idempotent_catalog_create_replays_and_rejects_changed_payload(self):
        first = self.create_year()
        replay = self.create_year()
        self.assertEqual(replay.json(), first.json())
        changed = self.create_year(label="different", key="catalog-year-key-0001")
        self.assertEqual(changed.status_code, 409)

    def test_year_dates_and_term_bounds_overlap_and_uniqueness(self):
        year = self.create_year().json()["data"]
        one = self.client.post("/api/v2/terms", {"academic_year_id": year["id"], "term_number": 1, "start_date": "2026-09-01", "end_date": "2027-01-10"}, format="json", HTTP_IDEMPOTENCY_KEY="catalog-term-key-0001")
        assert_contract(self, one, "/terms", "post")
        self.assertEqual(one.status_code, 201)
        two = self.client.post("/api/v2/terms", {"academic_year_id": year["id"], "term_number": 2, "start_date": "2027-01-11", "end_date": "2027-05-30"}, format="json", HTTP_IDEMPOTENCY_KEY="catalog-term-key-0002")
        assert_contract(self, two, "/terms", "post")
        self.assertEqual(two.status_code, 201)
        overlapping = self.client.post("/api/v2/terms", {"academic_year_id": year["id"], "term_number": 2, "start_date": "2027-01-01", "end_date": "2027-06-01"}, format="json", HTTP_IDEMPOTENCY_KEY="catalog-term-key-0003")
        assert_contract(self, overlapping, "/terms", "post")
        self.assertEqual(overlapping.status_code, 400)
        outside = self.client.post("/api/v2/terms", {"academic_year_id": year["id"], "term_number": 2, "start_date": "2027-09-01", "end_date": "2027-10-01"}, format="json", HTTP_IDEMPOTENCY_KEY="catalog-term-key-0004")
        self.assertEqual(outside.status_code, 400)

    def test_term_setup_revision_and_year_edit_preserves_term_bounds(self):
        year = self.create_year().json()["data"]
        term = self.client.post("/api/v2/terms", {"academic_year_id": year["id"], "term_number": 1, "start_date": "2026-09-01", "end_date": "2027-01-10"}, format="json", HTTP_IDEMPOTENCY_KEY="catalog-term-key-0011").json()["data"]
        updated = self.client.patch(f"/api/v2/terms/{term['id']}", {"end_date": "2027-02-01"}, format="json", HTTP_IF_MATCH='"1"')
        assert_contract(self, updated, "/terms/{term_id}", "patch")
        self.assertEqual(updated.json()["data"]["setup_revision"], 2)
        stale = self.client.patch(f"/api/v2/terms/{term['id']}", {"state": "active"}, format="json", HTTP_IF_MATCH='"1"')
        self.assertEqual(stale.status_code, 409)
        year_edit = self.client.patch(f"/api/v2/academic-years/{year['id']}", {"end_date": "2027-01-31"}, format="json", HTTP_IF_MATCH='"1"')
        self.assertEqual(year_edit.status_code, 400)

    def test_bulk_program_semester_creation_skips_existing_rows_and_replays(self):
        program = self.client.post("/api/v2/programs", {"code": "BULK", "name": "Bulk Program"}, format="json", HTTP_IDEMPOTENCY_KEY="bulk-program-key-0001").json()["data"]
        existing = self.client.post("/api/v2/program-semesters", {"program_id": program["id"], "semester_number": 2}, format="json", HTTP_IDEMPOTENCY_KEY="bulk-semester-key-0001")
        self.assertEqual(existing.status_code, 201)
        payload = {"program_id": program["id"], "semester_numbers": [1, 2, 3]}
        created = self.client.post("/api/v2/program-semesters/bulk", payload, format="json", HTTP_IDEMPOTENCY_KEY="bulk-semester-key-0002")
        assert_contract(self, created, "/program-semesters/bulk", "post")
        self.assertEqual(created.status_code, 201)
        self.assertEqual([row["semester_number"] for row in created.json()["data"]["created"]], [1, 3])
        self.assertEqual(created.json()["data"]["skipped_existing"], [2])
        replay = self.client.post("/api/v2/program-semesters/bulk", payload, format="json", HTTP_IDEMPOTENCY_KEY="bulk-semester-key-0002")
        self.assertEqual(replay.status_code, 201)
        self.assertEqual(replay.json(), created.json())
        self.assertEqual(ProgramSemester.objects.filter(program_id=program["id"]).count(), 3)

    def test_bulk_program_semester_rejects_duplicate_numbers_atomically(self):
        program = self.client.post("/api/v2/programs", {"code": "BULKERR", "name": "Bulk Error Program"}, format="json", HTTP_IDEMPOTENCY_KEY="bulk-program-key-0002").json()["data"]
        response = self.client.post("/api/v2/program-semesters/bulk", {"program_id": program["id"], "semester_numbers": [1, 1]}, format="json", HTTP_IDEMPOTENCY_KEY="bulk-semester-key-0003")
        assert_contract(self, response, "/program-semesters/bulk", "post")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(ProgramSemester.objects.filter(program_id=program["id"]).exists())

    def test_configurable_program_semester_module_and_curriculum_mapping(self):
        program = self.client.post("/api/v2/programs", {"code": "cs", "name": "Computer Science"}, format="json", HTTP_IDEMPOTENCY_KEY="catalog-program-key-001")
        assert_contract(self, program, "/programs", "post")
        program_data = program.json()["data"]
        self.assertEqual(program_data["code"], "CS")
        semester = self.client.post("/api/v2/program-semesters", {"program_id": program_data["id"], "semester_number": 10}, format="json", HTTP_IDEMPOTENCY_KEY="catalog-sem-key-0001")
        assert_contract(self, semester, "/program-semesters", "post")
        module = self.client.post("/api/v2/modules", {"code": "cs-201", "name": "Data Structures", "semester_number": 10}, format="json", HTTP_IDEMPOTENCY_KEY="catalog-module-key-01")
        assert_contract(self, module, "/modules", "post")
        mapping = self.client.post("/api/v2/curriculum-modules", {"module_id": module.json()["data"]["id"], "program_semester_id": semester.json()["data"]["id"]}, format="json", HTTP_IDEMPOTENCY_KEY="catalog-map-key-001")
        assert_contract(self, mapping, "/curriculum-modules", "post")
        self.assertEqual(mapping.status_code, 201)
        unsupported = self.client.post("/api/v2/program-semesters", {"program_id": program_data["id"], "semester_number": 0}, format="json", HTTP_IDEMPOTENCY_KEY="catalog-sem-key-0002")
        assert_contract(self, unsupported, "/program-semesters", "post")
        self.assertEqual(unsupported.status_code, 400)
        duplicate_code = self.client.post("/api/v2/programs", {"code": "CS", "name": "Duplicate"}, format="json", HTTP_IDEMPOTENCY_KEY="catalog-program-key-003")
        assert_contract(self, duplicate_code, "/programs", "post")
        self.assertEqual(duplicate_code.status_code, 400)
        for code, number, key in (("CST", 8, "catalog-cst-sem-key-01"), ("CT", 4, "catalog-ct-sem-key-001")):
            extra = self.client.post("/api/v2/programs", {"code": code, "name": code}, format="json", HTTP_IDEMPOTENCY_KEY=f"catalog-program-{code}-01")
            self.assertEqual(extra.status_code, 201)
            extra_sem = self.client.post("/api/v2/program-semesters", {"program_id": extra.json()["data"]["id"], "semester_number": number}, format="json", HTTP_IDEMPOTENCY_KEY=key)
            self.assertEqual(extra_sem.status_code, 201)
            extra_mapping = self.client.post("/api/v2/curriculum-modules", {"module_id": module.json()["data"]["id"], "program_semester_id": extra_sem.json()["data"]["id"]}, format="json", HTTP_IDEMPOTENCY_KEY=f"catalog-map-{code}-key-001")
            assert_contract(self, extra_mapping, "/curriculum-modules", "post")
            self.assertEqual(extra_mapping.status_code, 400)

    def test_role_permissions_filters_and_no_delete_route(self):
        affairs = UserAccount.objects.create_user("catalog.affairs@example.invalid", "Synthetic-Password-482!", display_name="Student Affairs")
        RoleAssignment.objects.create(user=affairs, role="student_affairs")
        login = self.client.post("/api/v2/auth/login", {"login_id": "catalog.affairs@example.invalid", "password": "Synthetic-Password-482!", "client_kind": "native"}, format="json")
        affairs_client = APIClient()
        affairs_client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.json()['data']['access_token']}")
        self.assertEqual(affairs_client.get("/api/v2/programs").status_code, 200)
        denied = affairs_client.post("/api/v2/programs", {"code": "CT", "name": "Computing Technology"}, format="json", HTTP_IDEMPOTENCY_KEY="catalog-program-key-002")
        assert_contract(self, denied, "/programs", "post")
        self.assertEqual(denied.status_code, 403)
        filters = self.client.get("/api/v2/programs?academic_year_id=1")
        assert_contract(self, filters, "/programs", "get")
        self.assertEqual(filters.status_code, 400)
        self.assertEqual(self.client.delete("/api/v2/programs/1").status_code, 405)

    def test_module_semester_is_required_and_active_mappings_must_match(self):
        missing = self.client.post("/api/v2/modules", {"code": "SEM-000", "name": "Missing Semester"}, format="json", HTTP_IDEMPOTENCY_KEY="catalog-module-sem-missing")
        assert_contract(self, missing, "/modules", "post")
        self.assertEqual(missing.status_code, 400)

        program = self.client.post("/api/v2/programs", {"code": "SEM", "name": "Semester Test Program"}, format="json", HTTP_IDEMPOTENCY_KEY="catalog-program-sem-test")
        program_id = program.json()["data"]["id"]
        sem_three = self.client.post("/api/v2/program-semesters", {"program_id": program_id, "semester_number": 3}, format="json", HTTP_IDEMPOTENCY_KEY="catalog-semester-sem-three")
        sem_five = self.client.post("/api/v2/program-semesters", {"program_id": program_id, "semester_number": 5}, format="json", HTTP_IDEMPOTENCY_KEY="catalog-semester-sem-five")
        module = self.client.post("/api/v2/modules", {"code": "SEM-301", "name": "Semester Three Module", "semester_number": 3}, format="json", HTTP_IDEMPOTENCY_KEY="catalog-module-sem-three")
        self.assertEqual(module.status_code, 201, module.content)
        self.assertEqual(module.json()["data"]["semester_number"], 3)

        wrong_mapping = self.client.post("/api/v2/curriculum-modules", {"module_id": module.json()["data"]["id"], "program_semester_id": sem_five.json()["data"]["id"]}, format="json", HTTP_IDEMPOTENCY_KEY="catalog-map-wrong-semester")
        assert_contract(self, wrong_mapping, "/curriculum-modules", "post")
        self.assertEqual(wrong_mapping.status_code, 400)
        mapping = self.client.post("/api/v2/curriculum-modules", {"module_id": module.json()["data"]["id"], "program_semester_id": sem_three.json()["data"]["id"]}, format="json", HTTP_IDEMPOTENCY_KEY="catalog-map-right-semester")
        self.assertEqual(mapping.status_code, 201, mapping.content)

        changed_program_semester = self.client.patch(f"/api/v2/program-semesters/{sem_three.json()['data']['id']}", {"semester_number": 5}, format="json", HTTP_IF_MATCH='"1"')
        assert_contract(self, changed_program_semester, "/program-semesters/{resource_id}", "patch")
        self.assertEqual(changed_program_semester.status_code, 400)

        blocked = self.client.patch(f"/api/v2/modules/{module.json()['data']['id']}", {"semester_number": 5}, format="json", HTTP_IF_MATCH='"1"')
        assert_contract(self, blocked, "/modules/{resource_id}", "patch")
        self.assertEqual(blocked.status_code, 409)

        disabled = self.client.patch(f"/api/v2/curriculum-modules/{mapping.json()['data']['id']}", {"is_active": False}, format="json", HTTP_IF_MATCH='"1"')
        self.assertEqual(disabled.status_code, 200, disabled.content)
        changed = self.client.patch(f"/api/v2/modules/{module.json()['data']['id']}", {"semester_number": 5}, format="json", HTTP_IF_MATCH='"1"')
        assert_contract(self, changed, "/modules/{resource_id}", "patch")
        self.assertEqual(changed.status_code, 200, changed.content)

    def test_all_catalog_list_detail_and_patch_success_shapes_match_contract(self):
        year = self.create_year().json()["data"]
        term_response = self.client.post("/api/v2/terms", {"academic_year_id": year["id"], "term_number": 1, "start_date": "2026-09-01", "end_date": "2027-01-31"}, format="json", HTTP_IDEMPOTENCY_KEY="catalog-term-key-0101")
        term = term_response.json()["data"]
        program = self.client.post("/api/v2/programs", {"code": "CT", "name": "Computing"}, format="json", HTTP_IDEMPOTENCY_KEY="catalog-program-key-011")
        program_data = program.json()["data"]
        semester = self.client.post("/api/v2/program-semesters", {"program_id": program_data["id"], "semester_number": 1}, format="json", HTTP_IDEMPOTENCY_KEY="catalog-sem-key-0101")
        semester_data = semester.json()["data"]
        module = self.client.post("/api/v2/modules", {"code": "CT-101", "name": "Foundations", "semester_number": 1}, format="json", HTTP_IDEMPOTENCY_KEY="catalog-module-key-101")
        module_data = module.json()["data"]
        self.assertEqual(module_data["semester_number"], 1)
        mapping = self.client.post("/api/v2/curriculum-modules", {"module_id": module_data["id"], "program_semester_id": semester_data["id"]}, format="json", HTTP_IDEMPOTENCY_KEY="catalog-map-key-0101")
        mapping_data = mapping.json()["data"]
        definitions = [
            ("academic-years", "academic-years", year["id"], {"label": year["label"]}, 1),
            ("terms", "terms", term["id"], {"term_number": 2}, 1),
            ("programs", "programs", program_data["id"], {"name": "Computing Technology"}, 1),
            ("program-semesters", "program-semesters", semester_data["id"], {"is_active": False}, 1),
            ("modules", "modules", module_data["id"], {"name": "Foundation Module"}, 1),
            ("curriculum-modules", "curriculum-modules", mapping_data["id"], {"is_active": False}, 1),
        ]
        for route, path_key, identifier, update, _ in definitions:
            detail_path = f"/api/v2/{route}/{identifier}"
            detail = self.client.get(detail_path)
            contract_path = "/terms/{term_id}" if route == "terms" else f"/{route}/{{resource_id}}"
            assert_contract(self, detail, contract_path, "get")
            listing = self.client.get(f"/api/v2/{route}?page=1&page_size=5")
            assert_contract(self, listing, f"/{path_key}", "get")
            patched = self.client.patch(detail_path, update, format="json", HTTP_IF_MATCH='"1"')
            assert_contract(self, patched, contract_path, "patch")
            self.assertEqual(patched.status_code, 200)
            if route == "curriculum-modules":
                self.assertFalse(patched.json()["data"]["is_active"])

    def test_catalog_page_query_budget_is_bounded(self):
        self.client.force_authenticate(user=self.admin)
        self.admin.active_role = "administrator"
        with self.assertNumQueries(2):
            response = self.client.get("/api/v2/modules?page=1&page_size=10")
        assert_contract(self, response, "/modules", "get")

