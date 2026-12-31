from django.test import TestCase

from academics.import_api import _read_xlsx, _table
from academics.models import Module, TermCurriculumModule, TermProgram, TermProgramSemester
from assessments.models import AssessmentItem
from marking.models import StudentMark
from marking.tests import Workflow
from results.models import PublicationEntry, ResultSnapshot


class Review(Workflow):
    sheets = "/module-offerings/{offering_id}/result-sheets"
    preview = "/publications/previews"
    publish = "/publications/{publication_id}/publish"

    def setUp(self):
        super().setUp()
        self.affairs = self.make_user("affairs@example.invalid", "student_affairs")
        self.offering.assessment_items.filter(state="draft").delete()
        self.sheet = self.call("post", self.sheets, {}, 201)
        self.ids["sheet_id"] = self.sheet["id"]
        self.scope = {"term_id": str(self.term.pk), "scope_code": "module_offering",
                      "scope_id": str(self.offering.pk), "result_sheet_ids": [self.sheet["id"]]}

    def move(self, action, revision, status=200, **body):
        return self.call("post", "/result-sheets/{sheet_id}/" + action, body, status, revision)

    def grade_both(self):
        self.grade("9")
        self.ids["item_id"] = self.second_task.pk
        self.grade("10")

    def lock(self):
        self.move("submit", 1)
        self.login(self.affairs, "student_affairs")
        self.move("verify", 2)
        self.login(self.admin, "administrator")
        self.move("lock", 3)


class ResultTests(Review, TestCase):
    def test_incomplete_return_recheck_lock_overlap_and_exports(self):
        self.move("submit", 1, 409)
        self.grade(None, "absent")
        self.move("submit", 1, 409)
        self.grade("9", revision=2)
        self.ids["item_id"] = self.second_task.pk
        self.grade("10")
        self.move("submit", 1)
        self.grade("8", status=409, revision=2)
        self.move("verify", 2, 403)
        self.login(self.admin, "administrator")
        self.move("return", 2, 400)
        self.move("return", 2, reason="Check allocation")
        self.login(self.lecturer, "lecturer")
        self.grade("8", revision=2)
        self.move("submit", 3)
        self.login(self.admin, "administrator")
        self.move("verify", 3, 409)
        self.move("verify", 4)
        self.login(self.affairs, "student_affairs")
        self.move("lock", 5)
        self.move("return", 6, 409, reason="Too late")
        self.assertEqual(ResultSnapshot.objects.get().evidence["obtained"], "17.00")
        self.call("post", self.preview, dict(self.scope, scope_code="term", scope_id=str(self.term.pk)), 409)
        one, two = [self.call("post", self.preview, self.scope, 201) for _ in range(2)]
        self.ids["publication_id"] = one["id"]
        self.call("get", "/publications/{publication_id}")
        self.assertEqual(self.call("get", "/publications")["page"]["total"], 2)
        self.login(self.student, "student")
        self.assertFalse(self.call("get", "/me/results")["results"])
        self.call("post", self.publish, {}, 403)
        self.login(self.affairs, "student_affairs")
        for _ in range(2):
            self.call("post", self.publish, {}, key="publish-results-key-0001")
        self.ids["publication_id"] = two["id"]
        self.call("post", self.publish, {}, 409)
        self.assertEqual(PublicationEntry.objects.count(), 1)
        url = "/api/v2/publications/" + one["id"] + "/exports?format="
        pdf = self.client.get(url + "pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF-"), pdf.content[:200])
        Module.objects.update(name="Renamed")
        self.assertEqual(self.client.get(url + "pdf").content, pdf.content)
        book = _read_xlsx(self.client.get(url + "xlsx").content)
        _, rows = _table(book["Results"])
        self.assertEqual(rows[0][1]["module_name"], "Synthetic Assessment Module")
        self.assertEqual(rows[0][1]["obtained"], "17.00")
        self.login(self.lecturer, "lecturer")
        self.grade(status=409, revision=3)
        self.login(self.student, "student")
        own = self.call("get", "/me/results")
        self.assertEqual(own["page"]["total"], 1)
        result = own["results"][0]
        self.assertEqual((result["obtained"], result["allocated"]), ("17.00", "20.00"))
        self.assertEqual(result["module_name"], "Synthetic Assessment Module")
        self.assertEqual(result["publication_id"], one["id"])
        self.assertEqual(len(result["items"]), 2)
        self.call("get", "/publications", status=403)
        self.assertEqual(self.client.get(url + "pdf").status_code, 403)
        self.login(self.other_student, "student")
        self.assertFalse(self.call("get", "/me/results")["results"])

    def test_review_rejects_evidence_change(self):
        self.grade_both()
        self.move("submit", 1)
        StudentMark.objects.filter(item=self.second_task).update(total_mark="9")
        self.login(self.admin, "administrator")
        self.move("verify", 2, 409)
        self.assertFalse(ResultSnapshot.objects.exists())

    def test_seven_items_sum_to_33_of_40(self):
        plan = self.first_task.assessment_plan
        plan.total_mark = "40"
        plan.save()
        plan.categories.update(allocated_marks="40")
        self.offering.assessment_items.all().delete()
        for n, (value, maximum) in enumerate(zip([4, 5, 4, 8, 3, 4, 5], [5, 5, 5, 10, 5, 5, 5], strict=True)):
            item = AssessmentItem.objects.create(assessment_plan=plan, plan_category=plan.categories.get(),
                module_offering=self.offering, item_code=f"T{n}", item_name=f"Task {n}", distributed_mark=maximum,
                mode_code="in_person", state="published")
            self.ids["item_id"] = item.pk
            self.grade(str(value))
        self.lock()
        evidence = ResultSnapshot.objects.get().evidence
        self.assertEqual((evidence["obtained"], evidence["allocated"]), ("33.00", "40.00"))


    def test_complete_program_semester_scope(self):
        link = TermProgram.objects.create(term=self.term, program=self.program)
        mapping = self.offering.curriculum_module
        parent = TermProgramSemester.objects.create(term_program=link, program_semester=mapping.program_semester)
        TermCurriculumModule.objects.create(term_program_semester=parent, curriculum_module=mapping)
        self.grade_both()
        self.lock()
        scope = dict(self.scope, scope_code="program_semester", scope_id=str(mapping.program_semester_id))
        self.call("post", self.preview, scope, 409)
        self.foreign_task.module_offering.state = "inactive"
        self.foreign_task.module_offering.save()
        self.other_student_profile.term_placements.update(state="inactive")
        pub = self.call("post", self.preview, scope, 201)
        self.ids["publication_id"] = pub["id"]
        self.call("post", self.publish, {})
        self.assertEqual(PublicationEntry.objects.count(), 1)
