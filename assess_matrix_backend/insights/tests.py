from django.test import TestCase

from academics.models import ModuleEnrollment
from marking.tests import Workflow


class AnalyticsTests(Workflow, TestCase):
    def test_progress_class_sample_and_privacy(self):
        plan = self.first_task.assessment_plan
        plan.total_mark = "40"
        plan.save()
        plan.categories.update(allocated_marks="40")
        self.grade("9")
        self.login(self.student, "student")
        before = self.call("get", "/me/progress")["offerings"][0]
        self.assertIsNone(before["current_percent"])
        self.assertEqual(before["earned"], "0.00")
        self.assertEqual(before["module_code"], self.offering.curriculum_module.module.code)
        self.assertEqual(before["roll_number"], ModuleEnrollment.objects.get(module_offering=self.offering).term_placement.roll_number)
        self.call("get", "/module-offerings/{offering_id}/analytics", status=403)
        self.login(self.lecturer, "lecturer")
        self.call("post", "/assessment-items/{item_id}/marks/release", {}, revision=2)
        result = self.call("get", "/module-offerings/{offering_id}/analytics")["results"][0]
        self.assertEqual((result["sample_size"], result["comparable_mean_percent"]), (1, "90.00"))
        self.login(self.student, "student")
        after = self.call("get", "/me/progress", query=f"?offering_id={self.offering.pk}")["offerings"][0]
        self.assertEqual(after["current_percent"], "90.00")
        self.assertEqual(after["progress_percent"], "22.50")
        self.assertEqual(after["categories"][0]["progress_percent"], "22.50")
        self.assertEqual(self.call("get", "/me/history")["page"]["total"], 1)
        ModuleEnrollment.objects.filter(module_offering=self.offering).update(membership_state="ended")
        self.assertFalse(self.call("get", "/me/progress")["offerings"])

    def test_personal_target_is_private_and_revisioned(self):
        self.login(self.student, "student")
        body = {"scope": "Personal goal", "target_value": "82.50"}
        row = self.call("post", "/me/targets", body, 201)
        self.ids["target_id"] = row["id"]
        self.call("patch", "/me/targets/{target_id}", body)
        self.call("patch", "/me/targets/{target_id}", body, 409)
        self.login(self.other_student, "student")
        self.assertFalse(self.call("get", "/me/targets")["results"])
        self.call("patch", "/me/targets/{target_id}", body, 404)
