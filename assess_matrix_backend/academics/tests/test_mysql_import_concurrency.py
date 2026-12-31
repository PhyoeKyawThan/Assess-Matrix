"""Transaction regressions for workbook confirmation on disposable MySQL."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import close_old_connections, connection
from django.test import TransactionTestCase, override_settings
from rest_framework.test import APIClient

from academics.models import (
    AcademicImportBatch,
    AcademicYear,
    CurriculumModule,
    Module,
    ModuleEnrollment,
    ModuleOffering,
    Program,
    ProgramSemester,
    Term,
    TermPlacement,
)
from academics.tests.test_import_api import populated_workbook
from accounts.models import IdempotencyRecord, RoleAssignment, UserAccount
from audit.models import AuditEvent


@skipUnless(connection.vendor == "mysql", "Requires disposable MySQL row locks.")
@override_settings(ALLOWED_HOSTS=["testserver", "localhost"])
class MySQLImportConcurrencyTests(TransactionTestCase):
    password = "Synthetic-Password-482!"

    def setUp(self):
        cache.clear()
        self.admins = []
        for key in ("a", "b"):
            user = UserAccount.objects.create_user(
                f"mysql.import.{key}@example.invalid", self.password, display_name=f"Synthetic Admin {key}"
            )
            RoleAssignment.objects.create(user=user, role="administrator")
            self.admins.append(user)
        year = AcademicYear.objects.create(label="2026-2027", start_date="2026-09-01", end_date="2027-08-31")
        self.term = Term.objects.create(
            academic_year=year, term_number=1, start_date="2026-09-01", end_date="2027-01-31"
        )
        program = Program.objects.create(code="CS", name="Synthetic Code")
        semester = ProgramSemester.objects.create(program=program, semester_number=3)
        module = Module.objects.create(code="CS301", name="Synthetic Module", semester_number=3)
        CurriculumModule.objects.create(module=module, program_semester=semester)

    def client_for(self, user):
        client = APIClient()
        auth = client.post(
            "/api/v2/auth/login",
            {"login_id": user.email, "password": self.password, "client_kind": "native", "role_context": "administrator"},
            format="json",
        )
        self.assertEqual(auth.status_code, 200, auth.content)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {auth.json()['data']['access_token']}")
        return client

    def preview(self, client, key, section):
        workbook = populated_workbook(
            self.term,
            [[f"mysql.import.student.{key}@example.invalid", f"Synthetic Student {key}", "CS", 3, f"R-{key}", section]],
            [["CS", 3, "CS301", "Synthetic Module", section, f"mysql.import.lecturer.{key}@example.invalid", f"Synthetic Lecturer {key}"]],
        )
        response = client.post(
            "/api/v2/academic-imports/previews",
            {"term_id": str(self.term.pk), "file": SimpleUploadedFile("term.xlsx", workbook)},
            format="multipart",
            HTTP_IDEMPOTENCY_KEY=f"mysql-import-preview-{key}",
        )
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()["data"]
        self.assertEqual(data["errors"], [])
        return data

    def race(self, clients, batches, keys):
        barrier = Barrier(2)

        def confirm(index):
            close_old_connections()
            try:
                batch = batches[index]
                barrier.wait(timeout=10)
                response = clients[index].post(
                    f"/api/v2/academic-imports/{batch['id']}/confirm",
                    {"preview_digest": batch["preview_digest"], "base_revision": batch["base_revision"]},
                    format="json",
                    HTTP_IF_MATCH=f'"{batch["base_revision"]}"',
                    HTTP_IDEMPOTENCY_KEY=keys[index],
                )
                return response.status_code, response.json()
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as pool:
            return list(pool.map(confirm, range(2)))

    def assert_one_confirmation(self):
        self.assertEqual(AcademicImportBatch.objects.filter(state="confirmed").count(), 1)
        self.assertEqual(TermPlacement.objects.count(), 1)
        self.assertEqual(ModuleOffering.objects.count(), 1)
        self.assertEqual(ModuleEnrollment.objects.count(), 1)
        self.assertEqual(AuditEvent.objects.filter(action_code="academic_import_confirmed").count(), 1)
        self.assertEqual(IdempotencyRecord.objects.filter(endpoint__endswith="/confirm").count(), 1)
        self.assertEqual(UserAccount.objects.count(), 4)

    def test_simultaneous_identical_confirmation_replays_one_receipt(self):
        clients = [self.client_for(self.admins[0]) for _ in range(2)]
        batch = self.preview(clients[0], "same", "A")
        key = "mysql-import-confirm-same"
        results = self.race(clients, [batch, batch], [key, key])
        self.assertEqual([status for status, _ in results], [200, 200], results)
        self.assertEqual(results[0][1], results[1][1])
        self.assert_one_confirmation()

    def test_concurrent_distinct_previews_stale_confirmation_has_no_partial_writes(self):
        clients = [self.client_for(user) for user in self.admins]
        batches = [self.preview(clients[0], "a", "A"), self.preview(clients[1], "b", "")]
        self.assertEqual(batches[0]["base_revision"], batches[1]["base_revision"])
        results = self.race(clients, batches, ["mysql-import-confirm-a", "mysql-import-confirm-b"])
        self.assertEqual(sorted(status for status, _ in results), [200, 409], results)
        self.assert_one_confirmation()
        losing_key = "a" if results[0][0] == 409 else "b"
        self.assertFalse(UserAccount.objects.filter(email=f"mysql.import.student.{losing_key}@example.invalid").exists())
        self.assertFalse(UserAccount.objects.filter(email=f"mysql.import.lecturer.{losing_key}@example.invalid").exists())
