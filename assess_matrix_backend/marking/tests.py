from uuid import uuid4

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from academics.import_api import _read_xlsx, _table
from academics.import_template import workbook_bytes
from accounts.tests.test_account_contract import assert_contract
from marking.imports import HEADERS
from marking.models import MarkRevision, StudentMark
from submissions.tests.test_tasks_api import SyntheticClassroom


class Workflow(SyntheticClassroom):
    def setUp(self):
        super().setUp()
        self.login(self.lecturer, "lecturer")
        self.ids = {"item_id": self.first_task.pk, "offering_id": self.offering.pk}
        self.student_id = str(self.student_profile.pk)

    def call(self, method, path, payload=None, status=200, revision=1, key=None, multipart=False, query=""):
        url = "/api/v2" + path.format(**self.ids) + query
        response = getattr(self.client, method)(
            url, payload, format="multipart" if multipart else "json",
            HTTP_IDEMPOTENCY_KEY=key or uuid4().hex, HTTP_IF_MATCH=f'"{revision}"',
        )
        self.assertEqual(response.status_code, status, response.content[:700])
        if status != 204:
            assert_contract(self, response, path, method)
            return response.json().get("data")

    def grade(self, mark="8.50", state="graded", **kwargs):
        row = {"student_id": self.student_id, "total_mark": mark, "grading_state": state, "feedback": "Synthetic"}
        return self.call("put", "/assessment-items/{item_id}/marks", {"marks": [row]}, **kwargs)


class MarkTests(Workflow, TestCase):
    def test_precision_atomicity_and_visibility(self):
        for invalid in ["-1", "0.123", "10.01", "01", 3, None]:
            self.grade(invalid, status=400)
        first = {"student_id": self.student_id, "total_mark": "0", "grading_state": "graded"}
        for other in [first, dict(first, student_id=str(self.other_student_profile.pk))]:
            self.call("put", "/assessment-items/{item_id}/marks", {"marks": [first, other]}, 400)
        self.assertFalse(StudentMark.objects.exists())
        self.grade(None, "missing")
        self.grade("0", revision=2)
        self.grade("10", revision=3, key="repeat-key-1234567890")
        self.grade("10", revision=3, key="repeat-key-1234567890")
        self.grade("9", revision=3, status=409)
        self.assertEqual(MarkRevision.objects.count(), 3)
        self.assertEqual(self.call("get", "/assessment-items/{item_id}/markbook")["page"]["total"], 1)
        self.login(self.student, "student")
        self.assertEqual(self.call("get", "/me/marks")["results"], [])
        self.login(self.lecturer, "lecturer")
        self.call("post", "/assessment-items/{item_id}/marks/release", {}, revision=4)
        self.login(self.student, "student")
        self.assertEqual(self.call("get", "/me/marks")["results"][0]["total_mark"], "10.00")
        self.login(self.other_student, "student")
        self.assertFalse(self.call("get", "/me/marks")["results"])
        self.login(self.other_lecturer, "lecturer")
        self.grade(status=404)

    def test_workbook_preview_confirm(self):
        url = f"/api/v2/module-offerings/{self.offering.pk}/markbook-template"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        headers, rows = _table(_read_xlsx(response.content)["Markbook"])
        self.assertEqual(headers, HEADERS)
        self.assertEqual(len(rows), 2)
        row = [self.student.email, "3CS1", "TASK-01", "8.50", "graded", "Test"]
        for entries in [[row, row], [row]]:
            file = SimpleUploadedFile("test.xlsx", workbook_bytes([("Markbook", [HEADERS] + entries)]))
            batch = self.call("post", "/mark-import-previews", {"offering_id": str(self.offering.pk),
                "assessment_item_id": str(self.first_task.pk), "file": file}, 201, multipart=True)
            self.assertEqual(bool(batch["errors"]), len(entries) == 2)
            self.ids["batch_id"] = batch["id"]
            self.assertFalse(StudentMark.objects.exists())
            self.call("post", "/mark-import-previews/{batch_id}/confirm",
                      {k: batch[k] for k in ("base_revision", "preview_digest")}, 409 if batch["errors"] else 200)
        self.assertEqual(str(StudentMark.objects.get().total_mark), "8.50")


    def test_mark_preview_rejects_untrusted_xml_and_stale_item(self):
        from io import BytesIO
        from zipfile import ZipFile

        rows = [HEADERS, [self.student.email, "3CS1", "TASK-01", "8.00", "graded", ""]]
        raw = workbook_bytes([("Markbook", rows)])
        bad = BytesIO()
        with ZipFile(BytesIO(raw)) as source, ZipFile(bad, "w") as dest:
            for name in source.namelist():
                value = source.read(name)
                if name == "xl/worksheets/sheet1.xml":
                    value = value.replace(b"<worksheet ", b'<!DOCTYPE worksheet [<!ENTITY example "test">]><worksheet ')
                dest.writestr(name, value)
        for content, expected in [(bad.getvalue(), 400), (raw, 201)]:
            batch = self.call("post", "/mark-import-previews", {"file": SimpleUploadedFile("book.xlsx", content),
                              "offering_id": str(self.offering.pk), "assessment_item_id": str(self.first_task.pk)},
                              expected, multipart=True)
        self.ids["batch_id"] = batch["id"]
        self.grade("0")
        self.call("post", "/mark-import-previews/{batch_id}/confirm",
                  {k: batch[k] for k in ("base_revision", "preview_digest")}, 409)
        self.assertEqual(StudentMark.objects.get().total_mark, 0)
