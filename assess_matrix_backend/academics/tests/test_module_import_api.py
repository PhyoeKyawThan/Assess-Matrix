from pathlib import Path

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import RoleAssignment, UserAccount
from academics.models import Module
from accounts.tests.test_account_contract import assert_contract


@override_settings(ALLOWED_HOSTS=["testserver", "localhost"])
class ModuleImportApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.admin = UserAccount.objects.create_user("module.admin@example.invalid", "Synthetic-Password-482!", display_name="Synthetic Administrator")
        RoleAssignment.objects.create(user=self.admin, role="administrator")
        self.student_affairs = UserAccount.objects.create_user("module.affairs@example.invalid", "Synthetic-Password-482!", display_name="Synthetic Affairs")
        RoleAssignment.objects.create(user=self.student_affairs, role="student_affairs")

    def login(self, user, role):
        response = self.client.post("/api/v2/auth/login", {"login_id": user.email, "password": "Synthetic-Password-482!", "client_kind": "native", "role_context": role}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['data']['access_token']}")

    def test_admin_previews_and_confirms_catalog_workbook(self):
        self.login(self.admin, "administrator")
        raw = (Path(__file__).resolve().parents[2] / "contracts/fixtures/module-catalog-synthetic.xlsx").read_bytes()
        upload = SimpleUploadedFile("modules.xlsx", raw, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        preview = self.client.post("/api/v2/module-import-previews", {"file": upload}, format="multipart", HTTP_IDEMPOTENCY_KEY="module-preview-key-0001")
        assert_contract(self, preview, "/module-import-previews", "post")
        self.assertEqual(preview.status_code, 201, preview.content)
        data = preview.json()["data"]
        self.assertEqual(data["errors"], [])
        self.assertEqual(data["proposed_counts"]["modules_created"], 2)
        self.assertEqual([row["code"] for row in data["rows"]], ["SYN-CS301", "SYN-CS302"])
        self.assertEqual([row["action"] for row in data["rows"]], ["create", "create"])
        self.assertEqual(Module.objects.count(), 0)
        result = self.client.post(f"/api/v2/module-import-previews/{data['id']}/confirm", {"preview_digest": data["preview_digest"]}, format="json", HTTP_IDEMPOTENCY_KEY="module-confirm-key-0001")
        assert_contract(self, result, "/module-import-previews/{batch_id}/confirm", "post")
        self.assertEqual(result.status_code, 200, result.content)
        self.assertEqual(Module.objects.count(), 2)
        self.assertEqual(Module.objects.get(code="SYN-CS301").semester_number, 3)

    def test_student_affairs_cannot_import_modules(self):
        self.login(self.student_affairs, "student_affairs")
        response = self.client.get("/api/v2/module-import-previews")
        self.assertEqual(response.status_code, 403)
