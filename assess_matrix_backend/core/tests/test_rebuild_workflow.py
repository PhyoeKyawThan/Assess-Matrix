"""Synthetic two-term rehearsal through Django routing, authentication and DRF."""
import re
from uuid import uuid4

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase
from django.urls import resolve
from rest_framework.test import APIClient

from academics.models import ModuleOffering, Term
from academics.tests.test_import_api import populated_workbook
from accounts.models import UserAccount
from accounts.tests.test_account_contract import OPENAPI, assert_contract
from marking.tests import Workflow
from results.models import ResultSnapshot


class RouteMatrix(SimpleTestCase):
    def test_every_frozen_method_resolves(self):
        for path, methods in OPENAPI["paths"].items():
            view = resolve("/api/v2" + re.sub(r"{[^}]+}", "1", path)).func
            with self.subTest(path=path):
                self.assertEqual(set(methods), set(view.cls.http_method_names) - {"options", "head"})


class RebuildLifecycle(Workflow, TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.ids = {}
        self.admin = self.make_user("synthetic.admin@example.invalid", "administrator")
        self.affairs = self.make_user("synthetic.affairs@example.invalid", "student_affairs")
        self.login(self.admin, "administrator")
        self.year = self.create("/academic-years", label="2026-27", start_date="2026-09-01", end_date="2027-08-31")
        self.mappings = {}
        for code in ["CS", "CT"]:
            program = self.create("/programs", code=code, name="Synthetic " + code)
            sem = self.create("/program-semesters", program_id=program["id"], semester_number=3)
            module = self.create("/modules", code=code+"301", name="Module "+code, semester_number=3)
            mapping = self.create("/curriculum-modules", module_id=module["id"], program_semester_id=sem["id"])
            self.mappings[code] = mapping["id"]
        self.term = self.make_term(1, "2026-09-01", "2027-01-31")

    def create(self, path, **values):
        return self.call("post", path, values, 201)

    def make_term(self, n, start, end):
        row = self.create("/terms", academic_year_id=self.year["id"], term_number=n, start_date=start, end_date=end)
        return Term.objects.get(pk=row["id"])

    def import_class(self, count=12, repeat=False):
        sections = [("CS", "A"), ("CS", "B"), ("CT", "")]
        placements = []
        for i in range(count):
            program, section = sections[(i + int(repeat)) % 3]
            placements.append([f"student{i}@example.invalid", f"Student {i}", program,
                               3, f"T{self.term.term_number}-{i:04}", section])
        assignments = [[code, 3, code + "301", "Module " + code, section,
                        "teacher@example.invalid", "Synthetic Lecturer"] for code, section in sections]
        book = populated_workbook(self.term, placements, assignments)
        batch = self.call("post", "/academic-imports/previews", {"file": SimpleUploadedFile("term.xlsx", book),
                          "term_id": str(self.term.pk)}, 201, multipart=True)
        self.assertEqual(batch["errors"], [])
        self.ids["batch_id"] = batch["id"]
        key = uuid4().hex
        for _ in range(2):
            self.call("post", "/academic-imports/{batch_id}/confirm",
                      {k: batch[k] for k in ["base_revision", "preview_digest"]}, key=key)
        self.assertEqual(self.term.placements.count(), count)
        self.assertEqual(self.term.module_offerings.count(), 3)

    def activate(self, email, role):
        user = UserAccount.objects.get(email=email)
        self.client.credentials()
        auth = self.call("post", "/auth/login", {"login_id": email, "password": email,
                         "client_kind": "native", "role_context": role})
        self.assertTrue(auth["password_change_required"])
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + auth["access_token"])
        self.call("post", "/me/password", {"current_password": email, "new_password": self.password})
        self.login(user, role)
        return user

    def test_two_term_lifecycle(self):
        self.import_class()
        category = self.create("/assessment-categories", code="LAB", name="Synthetic labs")
        allocations = {}
        for program, mapping_id in self.mappings.items():
            plan = self.create("/assessment-plans", term_id=str(self.term.pk), curriculum_module_id=mapping_id,
                               total_mark="10.00")
            self.ids["plan_id"] = plan["id"]
            self.call("put", "/assessment-plans/{plan_id}/categories", {"categories": [
                {"assessment_category_id": category["id"], "allocated_marks": "10.00", "position": 1}]})
            active = self.call("post", "/assessment-plans/{plan_id}/activate", {}, revision=2)
            allocations[program] = active["categories"][0]["id"]
        teacher = self.activate("teacher@example.invalid", "lecturer")
        offers = self.call("get", "/me/offerings")["results"]
        self.assertEqual(len(offers), 3)
        sheets = []
        for offer in offers:
            self.ids["offering_id"] = offer["id"]
            item = self.create("/module-offerings/{offering_id}/assessment-items",
                               plan_category_id=allocations[offer["module_code"][:2]], item_code="LAB-1",
                               item_name="Lab 1", distributed_mark="10.00", mode_code="hybrid")
            self.ids["item_id"] = item["id"]
            self.call("post", "/assessment-items/{item_id}/publish", {})
            if offer["section_code"] == "A":
                student = self.activate("student0@example.invalid", "student")
                self.call("post", "/assessment-items/{item_id}/submissions", {
                    "text_payload": "Synthetic submission", "attachment_ids": []}, 201)
                self.login(teacher, "lecturer")
            enrolled = ModuleOffering.objects.get(pk=offer["id"]).enrollments.all()
            marks = [{"student_id": str(pk), "total_mark": "9.00", "grading_state": "graded"}
                     for pk in enrolled.values_list("term_placement__student_id", flat=True)]
            self.assertEqual(len(marks), 4)
            self.call("put", "/assessment-items/{item_id}/marks", {"marks": marks}, revision=2)
            self.call("post", "/assessment-items/{item_id}/marks/release", {}, revision=3)
            sheet = self.create("/module-offerings/{offering_id}/result-sheets")
            self.ids["sheet_id"] = sheet["id"]
            sheets.append(sheet["id"])
            self.call("post", "/result-sheets/{sheet_id}/submit", {})
            self.login(self.affairs, "student_affairs")
            self.call("post", "/result-sheets/{sheet_id}/verify", {}, revision=2)
            self.call("post", "/result-sheets/{sheet_id}/lock", {}, revision=3)
            self.login(teacher, "lecturer")
        self.login(self.admin, "administrator")
        publication = self.create("/publications/previews", term_id=str(self.term.pk), scope_code="term",
                                  result_sheet_ids=sheets)
        self.ids["publication_id"] = publication["id"]
        self.call("post", "/publications/{publication_id}/publish", {})
        url = "/api/v2/publications/" + publication["id"] + "/exports?format=pdf"
        before = self.client.get(url).content
        self.assertTrue(before.startswith(b"%PDF-"))
        self.assertEqual(ResultSnapshot.objects.count(), 12)
        self.term = self.make_term(2, "2027-02-01", "2027-07-31")
        self.import_class(repeat=True)
        self.assertEqual(self.client.get(url).content, before)
        self.login(student, "student")
        self.assertEqual(self.call("get", "/me/history")["page"]["total"], 2)
        self.assertEqual(self.call("get", "/me/results")["page"]["total"], 1)
        progress = self.call("get", "/me/progress")["offerings"]
        self.assertEqual([item["earned"] for item in progress], ["9.00", "0.00"])


class PermissionMatrix(Workflow, TestCase):
    def test_denied_roles_across_frozen_operations(self):
        affairs = self.make_user("role.affairs@example.invalid", "student_affairs")
        outcomes = []
        for user, role in [(self.admin, "administrator"), (affairs, "student_affairs"),
                           (self.lecturer, "lecturer"), (self.student, "student")]:
            self.login(user, role)
            for path, methods in OPENAPI["paths"].items():
                for method, operation in methods.items():
                    if not operation["security"] or role in operation["x-allowed-roles"]:
                        continue
                    url = "/api/v2" + re.sub(r"{[^}]+}", "1", path)
                    response = getattr(self.client, method)(url)
                    if response.status_code not in {403, 404}:
                        outcomes.append((role, method, path, response.status_code))
                    else:
                        assert_contract(self, response, path, method)
        self.assertEqual(outcomes, [])
