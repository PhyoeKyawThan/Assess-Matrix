import unittest
from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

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
    TermPlacement,
)
from accounts.models import LecturerProfile, RoleAssignment, StudentProfile, UserAccount
from accounts.tests.test_account_contract import assert_contract
from assessments.models import AssessmentCategory, AssessmentItem, AssessmentPlan, PlanCategory
from audit.models import AuditEvent
from submissions.models import AssessmentExtension


class SyntheticClassroom(unittest.TestCase):
    password = "Synthetic-Password-482!"

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.admin = self.make_user("tasks.admin@example.invalid", "administrator")
        self.lecturer = self.make_user("tasks.lecturer@example.invalid", "lecturer")
        self.other_lecturer = self.make_user("tasks.other-lecturer@example.invalid", "lecturer")
        self.student = self.make_user("tasks.student@example.invalid", "student")
        self.student_profile = StudentProfile.objects.create(user=self.student)

        self.year = AcademicYear.objects.create(
            label="2026-2027", start_date="2026-09-01", end_date="2027-08-31"
        )
        self.term = Term.objects.create(
            academic_year=self.year,
            term_number=1,
            start_date="2026-09-01",
            end_date="2027-01-31",
        )
        self.program = Program.objects.create(code="CS", name="Synthetic Computer Science")
        semester = ProgramSemester.objects.create(program=self.program, semester_number=3)
        module = Module.objects.create(code="SYN301", name="Synthetic Assessment Module", semester_number=3)
        mapping = CurriculumModule.objects.create(module=module, program_semester=semester)
        self.offering = ModuleOffering.objects.create(term=self.term, curriculum_module=mapping, section_code="A")
        TeachingAssignment.objects.create(
            module_offering=self.offering,
            lecturer=LecturerProfile.objects.create(user=self.lecturer),
        )
        placement = TermPlacement.objects.create(
            student=self.student_profile,
            term=self.term,
            program=self.program,
            semester_number=3,
            roll_number="3CS1",
            section_code="A",
        )
        ModuleEnrollment.objects.create(module_offering=self.offering, term_placement=placement)

        category = AssessmentCategory.objects.create(code="TASKS", name="Tasks")
        plan = AssessmentPlan.objects.create(
            term=self.term,
            curriculum_module=mapping,
            total_mark="20.00",
            state="active",
            created_by=self.admin,
        )
        plan_category = PlanCategory.objects.create(
            assessment_plan=plan,
            assessment_category=category,
            allocated_marks="20.00",
            position=1,
        )
        self.first_task = AssessmentItem.objects.create(
            assessment_plan=plan,
            plan_category=plan_category,
            module_offering=self.offering,
            item_code="TASK-01",
            item_name="Synthetic reading response",
            distributed_mark="10.00",
            mode_code="online",
            state="published",
        )
        self.second_task = AssessmentItem.objects.create(
            assessment_plan=plan,
            plan_category=plan_category,
            module_offering=self.offering,
            item_code="TASK-02",
            item_name="Synthetic lab notes",
            distributed_mark="10.00",
            mode_code="in_person",
            state="published",
        )
        AssessmentItem.objects.create(
            assessment_plan=plan,
            plan_category=plan_category,
            module_offering=self.offering,
            item_code="DRAFT-01",
            item_name="Unpublished synthetic draft",
            distributed_mark="5.00",
            mode_code="online",
            state="draft",
        )
        self.other_student = self.make_user("tasks.other-student@example.invalid", "student")
        self.other_student_profile = StudentProfile.objects.create(user=self.other_student)
        other_offering = ModuleOffering.objects.create(term=self.term, curriculum_module=mapping, section_code="B")
        other_placement = TermPlacement.objects.create(
            student=self.other_student_profile,
            term=self.term,
            program=self.program,
            semester_number=3,
            roll_number="3CS2",
            section_code="B",
        )
        ModuleEnrollment.objects.create(module_offering=other_offering, term_placement=other_placement)
        self.foreign_task = AssessmentItem.objects.create(
            assessment_plan=plan,
            plan_category=plan_category,
            module_offering=other_offering,
            item_code="TASK-03",
            item_name="Other student's synthetic task",
            distributed_mark="10.00",
            mode_code="online",
            state="published",
        )

    def make_user(self, email, role):
        user = UserAccount.objects.create_user(email, self.password, display_name=email.split("@")[0])
        RoleAssignment.objects.create(user=user, role=role)
        return user

    def login(self, user, role):
        response = self.client.post(
            "/api/v2/auth/login",
            {"login_id": user.email, "password": self.password, "client_kind": "native", "role_context": role},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['data']['access_token']}")



@override_settings(ALLOWED_HOSTS=["testserver", "localhost"])
class StudentTasksApiTests(SyntheticClassroom, TestCase):
    def test_student_gets_only_published_tasks_from_active_enrollments(self):
        self.login(self.student, "student")

        response = self.client.get("/api/v2/me/tasks?page=1&page_size=20")

        assert_contract(self, response, "/me/tasks", "get")
        self.assertEqual(response.status_code, 200, response.content)
        payload = response.json()["data"]
        self.assertEqual([row["id"] for row in payload["results"]], [str(self.first_task.pk), str(self.second_task.pk)])
        self.assertEqual(payload["page"]["total"], 2)

    def test_search_and_pagination_match_contract(self):
        self.login(self.student, "student")

        response = self.client.get("/api/v2/me/tasks?search=lab&page=1&page_size=1")

        assert_contract(self, response, "/me/tasks", "get")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual([row["id"] for row in response.json()["data"]["results"]], [str(self.second_task.pk)])
        self.assertEqual(response.json()["data"]["page"]["total"], 1)

    def test_submission_retries_create_one_version_and_next_write_adds_version(self):
        self.login(self.student, "student")
        payload = {"text_payload": "Synthetic answer version one", "attachment_ids": []}

        first = self.client.post(
            f"/api/v2/assessment-items/{self.first_task.pk}/submissions",
            payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY="student-submission-key-0001",
        )
        assert_contract(self, first, "/assessment-items/{item_id}/submissions", "post")
        self.assertEqual(first.status_code, 201, first.content)
        submission_id = first.json()["data"]["id"]
        self.assertEqual([row["version_number"] for row in first.json()["data"]["versions"]], [1])

        replay = self.client.post(
            f"/api/v2/assessment-items/{self.first_task.pk}/submissions",
            payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY="student-submission-key-0001",
        )
        assert_contract(self, replay, "/assessment-items/{item_id}/submissions", "post")
        self.assertEqual(replay.status_code, 201, replay.content)
        self.assertEqual(replay.json(), first.json())

        conflict = self.client.post(
            f"/api/v2/assessment-items/{self.first_task.pk}/submissions",
            {"text_payload": "A different answer", "attachment_ids": []},
            format="json",
            HTTP_IDEMPOTENCY_KEY="student-submission-key-0001",
        )
        assert_contract(self, conflict, "/assessment-items/{item_id}/submissions", "post")
        self.assertEqual(conflict.status_code, 409)

        second = self.client.post(
            f"/api/v2/assessment-items/{self.first_task.pk}/submissions",
            {"text_payload": "Synthetic answer version two", "attachment_ids": []},
            format="json",
            HTTP_IDEMPOTENCY_KEY="student-submission-key-0002",
        )
        assert_contract(self, second, "/assessment-items/{item_id}/submissions", "post")
        self.assertEqual(second.status_code, 201, second.content)
        self.assertEqual([row["version_number"] for row in second.json()["data"]["versions"]], [1, 2])

        history = self.client.get(f"/api/v2/submissions/{submission_id}/versions")
        assert_contract(self, history, "/submissions/{submission_id}/versions", "get")
        self.assertEqual(history.status_code, 200, history.content)
        self.assertEqual([row["version_number"] for row in history.json()["data"]["results"]], [1, 2])
        own = self.client.get("/api/v2/me/submissions")
        assert_contract(self, own, "/me/submissions", "get")
        self.assertEqual(own.status_code, 200)
        self.assertEqual([r["id"] for r in own.json()["data"]["results"]], [submission_id])
        self.assertEqual(len(own.json()["data"]["results"][0]["versions"]), 2)
        self.login(self.other_student, "student")
        self.assertEqual(self.client.get("/api/v2/me/submissions").json()["data"]["results"], [])
        self.login(self.lecturer, "lecturer")
        self.assertEqual(self.client.get("/api/v2/me/submissions").status_code, 403)


    def test_item_submission_directory_is_staff_scoped(self):
        self.login(self.student, "student")
        made = self.client.post(
            f"/api/v2/assessment-items/{self.first_task.pk}/submissions",
            {"text_payload": "Synthetic answer", "attachment_ids": []},
            format="json",
            HTTP_IDEMPOTENCY_KEY="student-submission-key-0003",
        )
        self.assertEqual(made.status_code, 201, made.content)

        forbidden = self.client.get(f"/api/v2/assessment-items/{self.first_task.pk}/submissions")
        assert_contract(self, forbidden, "/assessment-items/{item_id}/submissions", "get")
        self.assertEqual(forbidden.status_code, 403)

        self.login(self.admin, "administrator")
        listing = self.client.get(f"/api/v2/assessment-items/{self.first_task.pk}/submissions")
        assert_contract(self, listing, "/assessment-items/{item_id}/submissions", "get")
        self.assertEqual(listing.status_code, 200, listing.content)
        self.assertEqual(listing.json()["data"]["page"]["total"], 1)

        self.login(self.lecturer, "lecturer")
        lecturer_listing = self.client.get(f"/api/v2/assessment-items/{self.first_task.pk}/submissions")
        assert_contract(self, lecturer_listing, "/assessment-items/{item_id}/submissions", "get")
        self.assertEqual(lecturer_listing.status_code, 200, lecturer_listing.content)

        self.login(self.other_lecturer, "lecturer")
        outside_scope = self.client.get(f"/api/v2/assessment-items/{self.first_task.pk}/submissions")
        assert_contract(self, outside_scope, "/assessment-items/{item_id}/submissions", "get")
        self.assertEqual(outside_scope.status_code, 404)

    def test_foreign_student_cannot_read_submission_versions(self):
        self.login(self.student, "student")
        made = self.client.post(
            f"/api/v2/assessment-items/{self.first_task.pk}/submissions",
            {"url_payload": "https://example.invalid/synthetic-work", "attachment_ids": []},
            format="json",
            HTTP_IDEMPOTENCY_KEY="student-submission-key-0004",
        )
        self.assertEqual(made.status_code, 201, made.content)
        submission_id = made.json()["data"]["id"]

        self.login(self.other_student, "student")
        response = self.client.get(f"/api/v2/submissions/{submission_id}/versions")
        assert_contract(self, response, "/submissions/{submission_id}/versions", "get")
        self.assertEqual(response.status_code, 404)

    def test_empty_submission_is_rejected_by_contract_error(self):
        self.login(self.student, "student")
        response = self.client.post(
            f"/api/v2/assessment-items/{self.first_task.pk}/submissions",
            {"attachment_ids": []},
            format="json",
            HTTP_IDEMPOTENCY_KEY="student-submission-key-0005",
        )
        assert_contract(self, response, "/assessment-items/{item_id}/submissions", "post")
        self.assertEqual(response.status_code, 400)

    def test_not_yet_open_and_expired_items_reject_submission(self):
        self.login(self.student, "student")
        self.first_task.opens_at = timezone.now() + timedelta(minutes=5)
        self.first_task.closes_at = self.first_task.opens_at + timedelta(hours=1)
        self.first_task.save(update_fields=["opens_at", "closes_at"])
        unopened = self.client.post(
            f"/api/v2/assessment-items/{self.first_task.pk}/submissions",
            {"text_payload": "Synthetic early answer", "attachment_ids": []},
            format="json",
            HTTP_IDEMPOTENCY_KEY="student-submission-key-0006",
        )
        assert_contract(self, unopened, "/assessment-items/{item_id}/submissions", "post")
        self.assertEqual(unopened.status_code, 409)

        self.first_task.opens_at = timezone.now() - timedelta(hours=2)
        self.first_task.closes_at = timezone.now() - timedelta(seconds=1)
        self.first_task.save(update_fields=["opens_at", "closes_at"])
        expired = self.client.post(
            f"/api/v2/assessment-items/{self.first_task.pk}/submissions",
            {"text_payload": "Synthetic late answer", "attachment_ids": []},
            format="json",
            HTTP_IDEMPOTENCY_KEY="student-submission-key-0007",
        )
        assert_contract(self, expired, "/assessment-items/{item_id}/submissions", "post")
        self.assertEqual(expired.status_code, 409)

    def test_lecturer_extension_allows_one_student_and_task_shows_effective_deadline(self):
        original_close = timezone.now() - timedelta(hours=2)
        revised_deadline = timezone.now() + timedelta(days=2)
        self.first_task.opens_at = original_close - timedelta(days=1)
        self.first_task.closes_at = original_close
        self.first_task.save(update_fields=["opens_at", "closes_at"])
        payload = {
            "student_id": str(self.student_profile.pk),
            "revised_deadline": revised_deadline.isoformat(),
            "reason": "Synthetic late-work request",
        }
        self.login(self.lecturer, "lecturer")

        granted = self.client.post(
            f"/api/v2/assessment-items/{self.first_task.pk}/extensions",
            payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY="late-extension-key-0001",
        )
        assert_contract(self, granted, "/assessment-items/{item_id}/extensions", "post")
        self.assertEqual(granted.status_code, 200, granted.content)
        extension_id = granted.json()["data"]["id"]
        url = f"/api/v2/assessment-items/{self.first_task.pk}/extensions"
        rows = self.client.get(url)
        assert_contract(self, rows, "/assessment-items/{item_id}/extensions", "get")
        self.assertEqual(rows.status_code, 200)
        self.assertEqual(rows.json()["data"]["results"][0]["id"], extension_id)
        self.login(self.other_lecturer, "lecturer")
        self.assertEqual(self.client.get(url).status_code, 404)
        self.login(self.student, "student")
        self.assertEqual(self.client.get(url).status_code, 403)
        self.login(self.lecturer, "lecturer")


        replay = self.client.post(
            f"/api/v2/assessment-items/{self.first_task.pk}/extensions",
            payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY="late-extension-key-0001",
        )
        assert_contract(self, replay, "/assessment-items/{item_id}/extensions", "post")
        self.assertEqual(replay.status_code, 200, replay.content)
        self.assertEqual(replay.json(), granted.json())
        self.assertEqual(AssessmentExtension.objects.count(), 1)
        self.assertTrue(AuditEvent.objects.filter(action_code="submission.extension_granted").exists())

        duplicate = self.client.post(
            f"/api/v2/assessment-items/{self.first_task.pk}/extensions",
            payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY="late-extension-key-0006",
        )
        assert_contract(self, duplicate, "/assessment-items/{item_id}/extensions", "post")
        self.assertEqual(duplicate.status_code, 409)

        self.login(self.student, "student")
        tasks = self.client.get("/api/v2/me/tasks")
        assert_contract(self, tasks, "/me/tasks", "get")
        self.assertEqual(tasks.status_code, 200, tasks.content)
        task = next(row for row in tasks.json()["data"]["results"] if row["id"] == str(self.first_task.pk))
        self.assertEqual(task["closes_at"], revised_deadline.isoformat())

        submitted = self.client.post(
            f"/api/v2/assessment-items/{self.first_task.pk}/submissions",
            {"text_payload": "Synthetic late answer", "attachment_ids": []},
            format="json",
            HTTP_IDEMPOTENCY_KEY="late-submission-key-0001",
        )
        assert_contract(self, submitted, "/assessment-items/{item_id}/submissions", "post")
        self.assertEqual(submitted.status_code, 201, submitted.content)
        self.assertTrue(extension_id)

    def test_extension_requires_assigned_lecturer_and_current_enrollment(self):
        self.first_task.opens_at = timezone.now() - timedelta(days=1)
        self.first_task.closes_at = timezone.now() - timedelta(hours=1)
        self.first_task.save(update_fields=["opens_at", "closes_at"])
        payload = {
            "student_id": str(self.student_profile.pk),
            "revised_deadline": (timezone.now() + timedelta(days=1)).isoformat(),
            "reason": "Synthetic reason",
        }

        self.login(self.other_lecturer, "lecturer")
        outside_scope = self.client.post(
            f"/api/v2/assessment-items/{self.first_task.pk}/extensions",
            payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY="late-extension-key-0002",
        )
        assert_contract(self, outside_scope, "/assessment-items/{item_id}/extensions", "post")
        self.assertEqual(outside_scope.status_code, 404)

        self.login(self.lecturer, "lecturer")
        payload["student_id"] = str(self.other_student_profile.pk)
        not_enrolled = self.client.post(
            f"/api/v2/assessment-items/{self.first_task.pk}/extensions",
            payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY="late-extension-key-0003",
        )
        assert_contract(self, not_enrolled, "/assessment-items/{item_id}/extensions", "post")
        self.assertEqual(not_enrolled.status_code, 404)

        self.login(self.student, "student")
        denied = self.client.post(
            f"/api/v2/assessment-items/{self.first_task.pk}/extensions",
            payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY="late-extension-key-0007",
        )
        assert_contract(self, denied, "/assessment-items/{item_id}/extensions", "post")
        self.assertEqual(denied.status_code, 403)

    def test_extension_update_checks_revision_and_keeps_student_scope(self):
        self.first_task.opens_at = timezone.now() - timedelta(days=1)
        self.first_task.closes_at = timezone.now() - timedelta(hours=1)
        self.first_task.save(update_fields=["opens_at", "closes_at"])
        first_deadline = timezone.now() + timedelta(days=1)
        payload = {
            "student_id": str(self.student_profile.pk),
            "revised_deadline": first_deadline.isoformat(),
            "reason": "Synthetic initial extension",
        }
        self.login(self.lecturer, "lecturer")
        granted = self.client.post(
            f"/api/v2/assessment-items/{self.first_task.pk}/extensions",
            payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY="late-extension-key-0004",
        )
        self.assertEqual(granted.status_code, 200, granted.content)
        extension_id = granted.json()["data"]["id"]

        changed = {
            "student_id": str(self.student_profile.pk),
            "revised_deadline": (timezone.now() + timedelta(days=3)).isoformat(),
            "reason": "Synthetic updated extension",
        }
        updated = self.client.patch(
            f"/api/v2/assessment-extensions/{extension_id}",
            changed,
            format="json",
            HTTP_IF_MATCH='"1"',
        )
        assert_contract(self, updated, "/assessment-extensions/{extension_id}", "patch")
        self.assertEqual(updated.status_code, 200, updated.content)
        self.assertEqual(updated.json()["data"]["revision"], 2)
        self.assertEqual(updated.json()["data"]["reason"], "Synthetic updated extension")

        stale = self.client.patch(
            f"/api/v2/assessment-extensions/{extension_id}",
            changed,
            format="json",
            HTTP_IF_MATCH='"1"',
        )
        assert_contract(self, stale, "/assessment-extensions/{extension_id}", "patch")
        self.assertEqual(stale.status_code, 409)

        changed["student_id"] = str(self.other_student_profile.pk)
        changed_scope = self.client.patch(
            f"/api/v2/assessment-extensions/{extension_id}",
            changed,
            format="json",
            HTTP_IF_MATCH='"2"',
        )
        assert_contract(self, changed_scope, "/assessment-extensions/{extension_id}", "patch")
        self.assertEqual(changed_scope.status_code, 400)

    def test_extension_rejects_deadline_not_after_original_close(self):
        self.first_task.opens_at = timezone.now()
        self.first_task.closes_at = timezone.now() + timedelta(days=2)
        self.first_task.save(update_fields=["opens_at", "closes_at"])
        self.login(self.lecturer, "lecturer")
        response = self.client.post(
            f"/api/v2/assessment-items/{self.first_task.pk}/extensions",
            {
                "student_id": str(self.student_profile.pk),
                "revised_deadline": (timezone.now() + timedelta(days=1)).isoformat(),
                "reason": "Synthetic invalid deadline",
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY="late-extension-key-0005",
        )
        assert_contract(self, response, "/assessment-items/{item_id}/extensions", "post")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(AssessmentExtension.objects.count(), 0)

    def test_only_student_role_can_read_tasks(self):
        self.login(self.admin, "administrator")

        response = self.client.get("/api/v2/me/tasks")

        assert_contract(self, response, "/me/tasks", "get")
        self.assertEqual(response.status_code, 403)

    def test_unauthenticated_request_matches_contract(self):
        response = APIClient().get("/api/v2/me/tasks")

        assert_contract(self, response, "/me/tasks", "get")
        self.assertEqual(response.status_code, 401)



    def test_hybrid_exact_deadline_and_closed_boundary(self):
        from unittest.mock import patch

        now = timezone.now()
        self.first_task.mode_code = "hybrid"
        self.first_task.opens_at = now - timedelta(hours=1)
        self.first_task.closes_at = now
        self.first_task.save()
        self.login(self.student, "student")
        for index, instant in enumerate([now, now + timedelta(microseconds=1)]):
            with patch("submissions.api.timezone.now", return_value=instant):
                response = self.client.post(f"/api/v2/assessment-items/{self.first_task.pk}/submissions",
                    {"text_payload": "Synthetic", "attachment_ids": []}, format="json",
                    HTTP_IDEMPOTENCY_KEY=f"phase9-at-boundary-{index}")
                self.assertEqual(response.status_code, [201, 409][index])
                assert_contract(self, response, "/assessment-items/{item_id}/submissions", "post")

    def test_in_person_and_policy_gated_files(self):
        self.login(self.student, "student")
        response = self.client.post(f"/api/v2/assessment-items/{self.second_task.pk}/submissions",
            {"text_payload": "Synthetic", "attachment_ids": []}, format="json",
            HTTP_IDEMPOTENCY_KEY="phase9-in-person-test")
        self.assertEqual(response.status_code, 409, response.content)
        for method, path in [("post", "/submission-versions/{version_id}/attachments"),
                             ("get", "/attachments/{attachment_id}/download")]:
            response = getattr(self.client, method)("/api/v2" + path.format(version_id=1, attachment_id=1))
            self.assertEqual(response.status_code, 503, response.content)
            assert_contract(self, response, path, method)
