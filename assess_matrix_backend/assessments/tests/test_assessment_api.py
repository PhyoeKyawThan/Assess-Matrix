import json
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from academics.import_template import _sheet
from academics.models import (
    AcademicYear,
    CurriculumModule,
    Module,
    ModuleEnrollment,
    ModuleOffering,
    Program,
    ProgramSemester,
    TeachingAssignment,
    Term,
    TermCurriculumModule,
    TermPlacement,
    TermProgram,
    TermProgramSemester,
)
from accounts.models import LecturerProfile, RoleAssignment, StudentProfile, UserAccount
from accounts.tests.test_account_contract import assert_contract
from assessments.models import AssessmentCategory, AssessmentItem, AssessmentPlan, PlanCategory


def assessment_xlsx(plans, categories, items):
    sheets = [
        ("AssessmentPlans", [["program_code", "semester_number", "module_code", "total_mark", "scheduled_start_at", "scheduled_end_at"], *plans]),
        ("PlanCategories", [["program_code", "semester_number", "module_code", "category_code", "allocated_marks", "position"], *categories]),
        ("AssessmentItems", [["program_code", "semester_number", "module_code", "section_code", "item_code", "item_name", "category_code", "distributed_mark", "mode_code", "opens_at", "closes_at"], *items]),
    ]
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>' + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(1, 4)) + "</Types>")
        archive.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        archive.writestr("xl/workbook.xml", '<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>' + "".join(f'<sheet name="{name}" sheetId="{index}" r:id="rId{index}"/>' for index, (name, _) in enumerate(sheets, 1)) + "</sheets></workbook>")
        archive.writestr("xl/_rels/workbook.xml.rels", '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + "".join(f'<Relationship Id="rId{index}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{index}.xml"/>' for index in range(1, 4)) + "</Relationships>")
        for index, (_, rows) in enumerate(sheets, 1):
            archive.writestr(f"xl/worksheets/sheet{index}.xml", _sheet(rows))
    return output.getvalue()


@override_settings(ALLOWED_HOSTS=["testserver", "localhost"])
class AssessmentApiTests(TestCase):
    password = "Synthetic-Password-482!"

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.admin = self.make_user("assessment.admin@example.invalid", "administrator")
        self.affairs = self.make_user("assessment.affairs@example.invalid", "student_affairs")
        self.lecturer_a = self.make_user("lecturer.a@example.invalid", "lecturer")
        self.lecturer_b = self.make_user("lecturer.b@example.invalid", "lecturer")
        self.student = self.make_user("student.a@example.invalid", "student")
        self.student_profile = StudentProfile.objects.create(user=self.student)
        year = AcademicYear.objects.create(label="2026-2027", start_date="2026-09-01", end_date="2027-08-31")
        self.term = Term.objects.create(academic_year=year, term_number=1, start_date="2026-09-01", end_date="2027-01-31")
        program = Program.objects.create(code="CS", name="Synthetic Computer Science")
        semester = ProgramSemester.objects.create(program=program, semester_number=3)
        module = Module.objects.create(code="SYN301", name="Synthetic Assessment Module", semester_number=3)
        self.mapping = CurriculumModule.objects.create(module=module, program_semester=semester)
        term_program = TermProgram.objects.create(term=self.term, program=program)
        term_semester = TermProgramSemester.objects.create(term_program=term_program, program_semester=semester)
        TermCurriculumModule.objects.create(term_program_semester=term_semester, curriculum_module=self.mapping)
        self.offering_a = ModuleOffering.objects.create(term=self.term, curriculum_module=self.mapping, section_code="A")
        self.offering_b = ModuleOffering.objects.create(term=self.term, curriculum_module=self.mapping, section_code="B")
        TeachingAssignment.objects.create(module_offering=self.offering_a, lecturer=LecturerProfile.objects.create(user=self.lecturer_a))
        TeachingAssignment.objects.create(module_offering=self.offering_b, lecturer=LecturerProfile.objects.create(user=self.lecturer_b))
        placement = TermPlacement.objects.create(student=self.student_profile, term=self.term, program=program, semester_number=3, roll_number="3CS1", section_code="A")
        ModuleEnrollment.objects.create(module_offering=self.offering_a, term_placement=placement)
        self.quiz = AssessmentCategory.objects.create(code="QUIZ", name="Quiz")
        self.assignment = AssessmentCategory.objects.create(code="ASSIGNMENT", name="Assignment")

    def make_user(self, email, role):
        user = UserAccount.objects.create_user(email, self.password, display_name=email.split("@")[0])
        RoleAssignment.objects.create(user=user, role=role)
        return user

    def login(self, user, role):
        result = self.client.post("/api/v2/auth/login", {"login_id": user.email, "password": self.password, "client_kind": "native", "role_context": role}, format="json")
        self.assertEqual(result.status_code, 200, result.content)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {result.json()['data']['access_token']}")

    def fixture_rows(self, total="40.00", item_name_b="Synthetic quiz"):
        return assessment_xlsx(
            [["CS", 3, "SYN301", total, 46397.375, 46497.7083333333]],
            [["CS", 3, "SYN301", "QUIZ", "20.00", 1], ["CS", 3, "SYN301", "ASSIGNMENT", "20.00", 2]],
            [["CS", 3, "SYN301", "A", "QUIZ-01", "Synthetic quiz", "QUIZ", "5.00", "online", 46419.375, 46419.4166666667], ["CS", 3, "SYN301", "B", "QUIZ-01", item_name_b, "QUIZ", "5.00", "in_person", 46420.375, 46420.4166666667]],
        )

    def test_plan_revision_category_activation_and_lecturer_scope(self):
        self.login(self.admin, "administrator")
        created = self.client.post("/api/v2/assessment-plans", {"term_id": str(self.term.pk), "curriculum_module_id": str(self.mapping.pk), "total_mark": "40.00"}, format="json", HTTP_IDEMPOTENCY_KEY="assessment-plan-create-key-01")
        assert_contract(self, created, "/assessment-plans", "post")
        self.assertEqual(created.status_code, 201, created.content)
        plan = created.json()["data"]
        self.login(self.lecturer_a, "lecturer")
        plan_update = self.client.patch(f"/api/v2/assessment-plans/{plan['id']}", {"term_id": str(self.term.pk), "curriculum_module_id": str(self.mapping.pk), "total_mark": "40.00"}, format="json", HTTP_IF_MATCH='"1"')
        assert_contract(self, plan_update, "/assessment-plans/{plan_id}", "patch")
        self.assertEqual(plan_update.status_code, 200, plan_update.content)
        lecturer_plan = self.client.get(f"/api/v2/assessment-plans?term_id={self.term.pk}")
        assert_contract(self, lecturer_plan, "/assessment-plans", "get")
        self.assertEqual(lecturer_plan.status_code, 200, lecturer_plan.content)
        self.assertEqual(lecturer_plan.json()["data"]["page"]["total"], 1)
        allocations = self.client.put(f"/api/v2/assessment-plans/{plan['id']}/categories", {"categories": [{"assessment_category_id": str(self.quiz.pk), "allocated_marks": "20.00", "position": 1}, {"assessment_category_id": str(self.assignment.pk), "allocated_marks": "20.00", "position": 2}]}, format="json", HTTP_IF_MATCH='"2"')
        assert_contract(self, allocations, "/assessment-plans/{plan_id}/categories", "put")
        self.assertEqual(allocations.status_code, 200, allocations.content)
        self.login(self.lecturer_b, "lecturer")
        reordered = self.client.put(f"/api/v2/assessment-plans/{plan['id']}/categories", {"categories": [{"assessment_category_id": str(self.quiz.pk), "allocated_marks": "20.00", "position": 2}, {"assessment_category_id": str(self.assignment.pk), "allocated_marks": "20.00", "position": 1}]}, format="json", HTTP_IF_MATCH='"2"')
        self.assertEqual(reordered.status_code, 409, reordered.content)
        reordered = self.client.put(f"/api/v2/assessment-plans/{plan['id']}/categories", {"categories": [{"assessment_category_id": str(self.quiz.pk), "allocated_marks": "20.00", "position": 2}, {"assessment_category_id": str(self.assignment.pk), "allocated_marks": "20.00", "position": 1}]}, format="json", HTTP_IF_MATCH='"3"')
        assert_contract(self, reordered, "/assessment-plans/{plan_id}/categories", "put")
        self.assertEqual(reordered.status_code, 200, reordered.content)
        forbidden_activate = self.client.post(f"/api/v2/assessment-plans/{plan['id']}/activate", {}, format="json", HTTP_IF_MATCH='"4"', HTTP_IDEMPOTENCY_KEY="assessment-plan-lecturer-activate-01")
        assert_contract(self, forbidden_activate, "/assessment-plans/{plan_id}/activate", "post")
        self.assertEqual(forbidden_activate.status_code, 403)
        self.login(self.admin, "administrator")
        active = self.client.post(f"/api/v2/assessment-plans/{plan['id']}/activate", {}, format="json", HTTP_IF_MATCH='"4"', HTTP_IDEMPOTENCY_KEY="assessment-plan-activate-key-01")
        assert_contract(self, active, "/assessment-plans/{plan_id}/activate", "post")
        self.assertEqual(active.status_code, 200, active.content)
        stale = self.client.patch(f"/api/v2/assessment-plans/{plan['id']}", {"term_id": str(self.term.pk), "curriculum_module_id": str(self.mapping.pk), "total_mark": "42.00"}, format="json", HTTP_IF_MATCH='"1"')
        assert_contract(self, stale, "/assessment-plans/{plan_id}", "patch")
        self.assertEqual(stale.status_code, 409)
        category_id = active.json()["data"]["categories"][0]["id"]
        item = {"plan_category_id": category_id, "item_code": "QUIZ-01", "item_name": "Synthetic quiz", "distributed_mark": "5.00", "mode_code": "online"}
        self.login(self.lecturer_a, "lecturer")
        made = self.client.post(f"/api/v2/module-offerings/{self.offering_a.pk}/assessment-items", item, format="json", HTTP_IDEMPOTENCY_KEY="assessment-item-create-a-01")
        assert_contract(self, made, "/module-offerings/{offering_id}/assessment-items", "post")
        self.assertEqual(made.status_code, 201, made.content)
        outside = self.client.post(f"/api/v2/module-offerings/{self.offering_b.pk}/assessment-items", item, format="json", HTTP_IDEMPOTENCY_KEY="assessment-item-create-b-01")
        assert_contract(self, outside, "/module-offerings/{offering_id}/assessment-items", "post")
        self.assertEqual(outside.status_code, 404)
        self.login(self.admin, "administrator")
        other_section = self.client.post(f"/api/v2/module-offerings/{self.offering_b.pk}/assessment-items", {**item, "mode_code": "in_person", "opens_at": "2027-02-02T09:00:00+06:30", "closes_at": "2027-02-02T10:00:00+06:30"}, format="json", HTTP_IDEMPOTENCY_KEY="assessment-item-admin-b-01")
        self.assertEqual(other_section.status_code, 201, other_section.content)
        self.login(self.lecturer_a, "lecturer")
        related_item_read = self.client.get(f"/api/v2/assessment-items/{other_section.json()['data']['id']}")
        assert_contract(self, related_item_read, "/assessment-items/{item_id}", "get")
        self.assertEqual(related_item_read.status_code, 200, related_item_read.content)

    def test_template_import_preview_confirm_and_preview_is_read_only(self):
        self.login(self.admin, "administrator")
        template = self.client.get(f"/api/v2/terms/{self.term.pk}/assessment-import-template")
        openapi = json.loads((Path(__file__).resolve().parents[2] / "contracts/openapi.json").read_text())
        self.assertIn("200", openapi["paths"]["/terms/{term_id}/assessment-import-template"]["get"]["responses"])
        self.assertEqual(template.status_code, 200, template.content)
        workbook = SimpleUploadedFile("assessment.xlsx", self.fixture_rows(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        preview = self.client.post("/api/v2/assessment-import-previews", {"term_id": str(self.term.pk), "file": workbook}, format="multipart", HTTP_IDEMPOTENCY_KEY="assessment-import-preview-01")
        assert_contract(self, preview, "/assessment-import-previews", "post")
        self.assertEqual(preview.status_code, 201, preview.content)
        batch = preview.json()["data"]
        self.assertEqual(batch["errors"], [])
        self.assertEqual(batch["proposed_counts"]["plans_created"], 1)
        self.assertEqual(batch["proposed_counts"]["items_created"], 2)
        self.assertEqual(AssessmentPlan.objects.count(), 0)
        confirmed = self.client.post(f"/api/v2/assessment-import-previews/{batch['id']}/confirm", {"preview_digest": batch["preview_digest"], "base_revision": batch["base_revision"]}, format="json", HTTP_IDEMPOTENCY_KEY="assessment-import-confirm-01")
        assert_contract(self, confirmed, "/assessment-import-previews/{batch_id}/confirm", "post")
        self.assertEqual(confirmed.status_code, 200, confirmed.content)
        self.assertEqual((AssessmentPlan.objects.count(), PlanCategory.objects.count(), AssessmentItem.objects.count()), (1, 2, 2))
        self.assertEqual(AssessmentPlan.objects.get().state, "draft")
        replay = self.client.post(f"/api/v2/assessment-import-previews/{batch['id']}/confirm", {"preview_digest": batch["preview_digest"], "base_revision": batch["base_revision"]}, format="json", HTTP_IDEMPOTENCY_KEY="assessment-import-confirm-01")
        self.assertEqual(replay.json(), confirmed.json())

        unchanged_upload = SimpleUploadedFile("assessment.xlsx", self.fixture_rows(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        unchanged = self.client.post("/api/v2/assessment-import-previews", {"term_id": str(self.term.pk), "file": unchanged_upload}, format="multipart", HTTP_IDEMPOTENCY_KEY="assessment-import-preview-02")
        self.assertEqual(unchanged.status_code, 201, unchanged.content)
        self.assertEqual(unchanged.json()["data"]["errors"], [])
        self.assertEqual(unchanged.json()["data"]["proposed_counts"]["plans_unchanged"], 1)
        self.assertEqual(unchanged.json()["data"]["proposed_counts"]["items_unchanged"], 2)
        self.term.refresh_from_db()
        revision_before = self.term.assessment_revision
        unchanged_batch = unchanged.json()["data"]
        unchanged_confirm = self.client.post(f"/api/v2/assessment-import-previews/{unchanged_batch['id']}/confirm", {"preview_digest": unchanged_batch["preview_digest"], "base_revision": unchanged_batch["base_revision"]}, format="json", HTTP_IDEMPOTENCY_KEY="assessment-import-confirm-02")
        self.assertEqual(unchanged_confirm.status_code, 200, unchanged_confirm.content)
        self.term.refresh_from_db()
        self.assertEqual(self.term.assessment_revision, revision_before)

    def test_student_affairs_can_confirm_and_stale_term_revision_blocks_import(self):
        raw = self.fixture_rows()
        self.login(self.affairs, "student_affairs")
        upload = SimpleUploadedFile("assessment.xlsx", raw, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        preview = self.client.post("/api/v2/assessment-import-previews", {"term_id": str(self.term.pk), "file": upload}, format="multipart", HTTP_IDEMPOTENCY_KEY="assessment-affairs-preview-01")
        assert_contract(self, preview, "/assessment-import-previews", "post")
        self.assertEqual(preview.status_code, 201, preview.content)
        batch = preview.json()["data"]
        self.login(self.admin, "administrator")
        intervening = self.client.post("/api/v2/assessment-plans", {"term_id": str(self.term.pk), "curriculum_module_id": str(self.mapping.pk), "total_mark": "40.00"}, format="json", HTTP_IDEMPOTENCY_KEY="assessment-stale-plan-01")
        self.assertEqual(intervening.status_code, 201, intervening.content)
        self.login(self.affairs, "student_affairs")
        confirm = self.client.post(f"/api/v2/assessment-import-previews/{batch['id']}/confirm", {"preview_digest": batch["preview_digest"], "base_revision": batch["base_revision"]}, format="json", HTTP_IDEMPOTENCY_KEY="assessment-affairs-confirm-01")
        assert_contract(self, confirm, "/assessment-import-previews/{batch_id}/confirm", "post")
        self.assertEqual(confirm.status_code, 409, confirm.content)
        self.assertEqual(AssessmentPlan.objects.count(), 1)
        self.assertEqual(AssessmentItem.objects.count(), 0)

    def test_category_directory_plan_reads_and_item_lifecycle_match_contract(self):
        self.login(self.admin, "administrator")
        new_category = self.client.post("/api/v2/assessment-categories", {"code": "PRACTICAL", "name": "Practical work"}, format="json", HTTP_IDEMPOTENCY_KEY="assessment-category-create-01")
        assert_contract(self, new_category, "/assessment-categories", "post")
        self.assertEqual(new_category.status_code, 201, new_category.content)
        category_page = self.client.get("/api/v2/assessment-categories?page=1&page_size=20")
        assert_contract(self, category_page, "/assessment-categories", "get")
        self.assertEqual(category_page.status_code, 200, category_page.content)
        category_status = self.client.patch(f"/api/v2/assessment-categories/{new_category.json()['data']['id']}", {"is_active": False}, format="json", HTTP_IF_MATCH='"1"')
        assert_contract(self, category_status, "/assessment-categories/{category_id}", "patch")
        self.assertEqual(category_status.status_code, 200, category_status.content)

        plan_response = self.client.post("/api/v2/assessment-plans", {"term_id": str(self.term.pk), "curriculum_module_id": str(self.mapping.pk), "total_mark": "40.00"}, format="json", HTTP_IDEMPOTENCY_KEY="assessment-lifecycle-plan-01")
        plan = plan_response.json()["data"]
        plan_read = self.client.get(f"/api/v2/assessment-plans/{plan['id']}")
        assert_contract(self, plan_read, "/assessment-plans/{plan_id}", "get")
        self.assertEqual(plan_read.status_code, 200, plan_read.content)
        plan_page = self.client.get(f"/api/v2/assessment-plans?term_id={self.term.pk}&curriculum_module_id={self.mapping.pk}")
        assert_contract(self, plan_page, "/assessment-plans", "get")
        self.assertEqual(plan_page.status_code, 200, plan_page.content)
        updated = self.client.patch(f"/api/v2/assessment-plans/{plan['id']}", {"term_id": str(self.term.pk), "curriculum_module_id": str(self.mapping.pk), "total_mark": "40.00", "scheduled_start_at": None, "scheduled_end_at": None}, format="json", HTTP_IF_MATCH='"1"')
        assert_contract(self, updated, "/assessment-plans/{plan_id}", "patch")
        self.assertEqual(updated.status_code, 200, updated.content)
        allocated = self.client.put(f"/api/v2/assessment-plans/{plan['id']}/categories", {"categories": [{"assessment_category_id": str(self.quiz.pk), "allocated_marks": "20.00", "position": 1}, {"assessment_category_id": str(self.assignment.pk), "allocated_marks": "20.00", "position": 2}]}, format="json", HTTP_IF_MATCH='"2"')
        assert_contract(self, allocated, "/assessment-plans/{plan_id}/categories", "put")
        category_allocations = self.client.get(f"/api/v2/assessment-plans/{plan['id']}/categories")
        assert_contract(self, category_allocations, "/assessment-plans/{plan_id}/categories", "get")
        active = self.client.post(f"/api/v2/assessment-plans/{plan['id']}/activate", {}, format="json", HTTP_IF_MATCH='"3"', HTTP_IDEMPOTENCY_KEY="assessment-lifecycle-activate-01")
        assert_contract(self, active, "/assessment-plans/{plan_id}/activate", "post")
        category_id = active.json()["data"]["categories"][0]["id"]

        empty = self.client.get(f"/api/v2/module-offerings/{self.offering_a.pk}/assessment-items")
        assert_contract(self, empty, "/module-offerings/{offering_id}/assessment-items", "get")
        item = self.client.post(f"/api/v2/module-offerings/{self.offering_a.pk}/assessment-items", {"plan_category_id": category_id, "item_code": "TUTORIAL-01", "item_name": "Synthetic tutorial", "distributed_mark": "5.00", "mode_code": "online"}, format="json", HTTP_IDEMPOTENCY_KEY="assessment-lifecycle-item-01")
        assert_contract(self, item, "/module-offerings/{offering_id}/assessment-items", "post")
        item_id = item.json()["data"]["id"]
        item_read = self.client.get(f"/api/v2/assessment-items/{item_id}")
        assert_contract(self, item_read, "/assessment-items/{item_id}", "get")
        item_update = self.client.patch(f"/api/v2/assessment-items/{item_id}", {"plan_category_id": category_id, "item_code": "TUTORIAL-01", "item_name": "Updated synthetic tutorial", "distributed_mark": "6.50", "mode_code": "hybrid"}, format="json", HTTP_IF_MATCH='"1"')
        assert_contract(self, item_update, "/assessment-items/{item_id}", "patch")
        self.assertEqual(item_update.status_code, 200, item_update.content)
        published = self.client.post(f"/api/v2/assessment-items/{item_id}/publish", {}, format="json", HTTP_IF_MATCH='"2"', HTTP_IDEMPOTENCY_KEY="assessment-lifecycle-publish-01")
        assert_contract(self, published, "/assessment-items/{item_id}/publish", "post")
        self.assertEqual(published.status_code, 200, published.content)

        self.login(self.student, "student")
        visible = self.client.get(f"/api/v2/module-offerings/{self.offering_a.pk}/assessment-items")
        self.assertEqual(visible.status_code, 200, visible.content)
        self.assertEqual([entry["id"] for entry in visible.json()["data"]["results"]], [item_id])
        outside = self.client.get(f"/api/v2/module-offerings/{self.offering_b.pk}/assessment-items")
        self.assertEqual(outside.status_code, 404)

        self.login(self.admin, "administrator")
        cancelled = self.client.post(f"/api/v2/assessment-items/{item_id}/cancel", {"reason": "Synthetic test cancellation"}, format="json", HTTP_IF_MATCH='"3"', HTTP_IDEMPOTENCY_KEY="assessment-lifecycle-cancel-01")
        assert_contract(self, cancelled, "/assessment-items/{item_id}/cancel", "post")
        self.assertEqual(cancelled.status_code, 200, cancelled.content)

    def test_preview_rejects_excess_precision_and_cross_section_item_mismatch(self):
        self.login(self.admin, "administrator")
        precision_raw = assessment_xlsx(
            [["CS", 3, "SYN301", "40.001", "", ""]],
            [["CS", 3, "SYN301", "QUIZ", "20.00", 1]],
            [],
        )
        upload = SimpleUploadedFile("assessment-precision.xlsx", precision_raw, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        precision = self.client.post("/api/v2/assessment-import-previews", {"term_id": str(self.term.pk), "file": upload}, format="multipart", HTTP_IDEMPOTENCY_KEY="assessment-import-invalid-01")
        assert_contract(self, precision, "/assessment-import-previews", "post")
        self.assertEqual(precision.status_code, 201, precision.content)
        self.assertIn("invalid_plan", {issue["code"] for issue in precision.json()["data"]["errors"]})
        mismatch = SimpleUploadedFile("assessment-mismatch.xlsx", self.fixture_rows(item_name_b="Different name"), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        response = self.client.post("/api/v2/assessment-import-previews", {"term_id": str(self.term.pk), "file": mismatch}, format="multipart", HTTP_IDEMPOTENCY_KEY="assessment-import-mismatch-01")
        assert_contract(self, response, "/assessment-import-previews", "post")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertIn("section_mismatch", {issue["code"] for issue in response.json()["data"]["errors"]})
        self.assertEqual(AssessmentPlan.objects.count(), 0)
