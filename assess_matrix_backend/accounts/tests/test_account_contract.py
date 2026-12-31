import json
from datetime import timedelta
from pathlib import Path

from django.test import TestCase, override_settings
from django.core.cache import cache
from django.db import IntegrityError, transaction
from rest_framework.test import APIClient

from accounts.models import LecturerProfile, RoleAssignment, StudentProfile, UserAccount
from audit.models import AuditEvent
from rest_framework_simplejwt.tokens import RefreshToken

ROOT = Path(__file__).resolve().parents[2]
OPENAPI = json.loads((ROOT / "contracts" / "openapi.json").read_text())


def resolve(schema):
    while "$ref" in schema:
        value = OPENAPI
        for part in schema["$ref"][2:].split("/"):
            value = value[part]
        schema = value
    return schema


def matches(value, schema):
    schema = resolve(schema)
    if "anyOf" in schema:
        return any(matches(value, s) for s in schema["anyOf"])
    if "oneOf" in schema:
        return sum(matches(value, s) for s in schema["oneOf"]) == 1
    kinds = schema.get("type", [])
    kinds = kinds if isinstance(kinds, list) else [kinds]
    for kind in kinds:
        if kind == "null" and value is None: return True
        if kind == "object" and isinstance(value, dict):
            props = schema.get("properties", {})
            return set(schema.get("required", [])).issubset(value) and (schema.get("additionalProperties") is not False or set(value) <= set(props)) and all(k not in props or matches(v, props[k]) for k, v in value.items())
        if kind == "array" and isinstance(value, list): return all(matches(v, schema.get("items", {})) for v in value)
        if kind == "string" and isinstance(value, str): return True
        if kind == "integer" and isinstance(value, int) and not isinstance(value, bool): return True
        if kind == "boolean" and isinstance(value, bool): return True
    return False


def assert_contract(test, response, path, method, code=None):
    operation = OPENAPI["paths"][path][method.lower()]
    code = str(response.status_code if code is None else code)
    test.assertIn(code, operation["responses"], f"{method} {path} returned undocumented {code}: {response.content!r}")
    body = response.json() if response.content else None
    media = operation["responses"][code].get("content", {}).get("application/json")
    if media:
        test.assertTrue(matches(body, media["schema"]), f"{method} {path} response violates OpenAPI: {body!r}")


@override_settings(ALLOWED_HOSTS=["testserver", "localhost"])
class AccountContractTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = UserAccount.objects.create_user("admin.one@example.invalid", "Synthetic-Password-482!", display_name="Synthetic Admin", email="admin.one@example.invalid")
        RoleAssignment.objects.create(user=self.user, role="administrator")

    def login_bearer(self):
        response = self.client.post("/api/v2/auth/login", {"login_id": "admin.one@example.invalid", "password": "Synthetic-Password-482!", "client_kind": "native"}, format="json")
        assert_contract(self, response, "/auth/login", "post")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['data']['access_token']}")
        return response

    def test_login_me_and_admin_list_match_contract(self):
        self.login_bearer()
        me_response = self.client.get("/api/v2/me")
        assert_contract(self, me_response, "/me", "get")
        self.assertEqual(me_response.json()["data"]["revision"], 1)
        listing = self.client.get("/api/v2/users")
        assert_contract(self, listing, "/users", "get")

    def test_preference_revision_and_stale_conflict(self):
        self.login_bearer()
        ok = self.client.patch("/api/v2/me/preferences", {"locale": "my"}, format="json", HTTP_IF_MATCH='"1"')
        assert_contract(self, ok, "/me/preferences", "patch")
        stale = self.client.patch("/api/v2/me/preferences", {"locale": "en"}, format="json", HTTP_IF_MATCH='"1"')
        assert_contract(self, stale, "/me/preferences", "patch")
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(stale.json()["error"]["code"], "revision_conflict")

    def test_admin_user_patch_and_lifecycle_match_contract(self):
        self.login_bearer()
        target = UserAccount.objects.create_user("student.one@example.invalid", "Synthetic-Password-482!", display_name="Synthetic Student")
        RoleAssignment.objects.create(user=target, role="student")
        updated = self.client.patch(f"/api/v2/users/{target.pk}", {"display_name": "Student One"}, format="json", HTTP_IF_MATCH='"1"')
        assert_contract(self, updated, "/users/{user_id}", "patch")
        changed = self.client.post(f"/api/v2/users/{target.pk}/deactivate", {"reason": "Synthetic test"}, format="json", HTTP_IF_MATCH='"2"', HTTP_IDEMPOTENCY_KEY="synthetic-action-key-01")
        assert_contract(self, changed, "/users/{user_id}/deactivate", "post")
        replay = self.client.post(f"/api/v2/users/{target.pk}/deactivate", {"reason": "Synthetic test"}, format="json", HTTP_IF_MATCH='"2"', HTTP_IDEMPOTENCY_KEY="synthetic-action-key-01")
        assert_contract(self, replay, "/users/{user_id}/deactivate", "post")
        self.assertEqual(replay.json(), changed.json())
        conflict = self.client.post(f"/api/v2/users/{target.pk}/deactivate", {"reason": "Different request"}, format="json", HTTP_IF_MATCH='"2"', HTTP_IDEMPOTENCY_KEY="synthetic-action-key-01")
        assert_contract(self, conflict, "/users/{user_id}/deactivate", "post")
        self.assertEqual(conflict.status_code, 409)

    def test_admin_can_create_email_account_and_recovery_remains_gated(self):
        self.login_bearer()
        create = self.client.post("/api/v2/users", {"email": "new.student@example.invalid", "login_id": " NEW.STUDENT@EXAMPLE.INVALID ", "password": "Another-Synthetic-482!", "display_name": "Synthetic Student", "role": "student"}, format="json", HTTP_IDEMPOTENCY_KEY="synthetic-key-01")
        assert_contract(self, create, "/users", "post")
        self.assertEqual(create.status_code, 201, create.content)
        self.assertEqual(create.json()["data"]["email"], "new.student@example.invalid")
        self.assertTrue(StudentProfile.objects.filter(user__email="new.student@example.invalid").exists())
        recovery = self.client.post("/api/v2/auth/password-reset-requests", {"login_id": "admin.one@example.invalid"}, format="json")
        assert_contract(self, recovery, "/auth/password-reset-requests", "post")
        self.assertEqual(recovery.status_code, 503)
        self.assertEqual(recovery.json()["error"]["code"], "policy_gate_pending")

    def test_imported_account_is_gated_until_password_change(self):
        imported = UserAccount.objects.create_user("first.login@example.invalid", "first.login@example.invalid", display_name="Synthetic Import", password_change_required=True)
        RoleAssignment.objects.create(user=imported, role="student")
        StudentProfile.objects.create(user=imported)
        login = self.client.post("/api/v2/auth/login", {"login_id": " FIRST.LOGIN@EXAMPLE.INVALID ", "password": "first.login@example.invalid", "client_kind": "native"}, format="json")
        assert_contract(self, login, "/auth/login", "post")
        self.assertTrue(login.json()["data"]["password_change_required"])
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.json()['data']['access_token']}")
        blocked = self.client.get("/api/v2/me")
        assert_contract(self, blocked, "/me", "get")
        self.assertEqual(blocked.status_code, 403)
        self.assertEqual(blocked.json()["error"]["code"], "password_change_required")
        changed = self.client.post("/api/v2/me/password", {"current_password": "first.login@example.invalid", "new_password": "Changed-Synthetic-Password-482!"}, format="json")
        assert_contract(self, changed, "/me/password", "post")
        self.assertEqual(changed.status_code, 200, changed.content)
        imported.refresh_from_db()
        self.assertFalse(imported.password_change_required)
        self.assertTrue(imported.check_password("Changed-Synthetic-Password-482!"))
        self.assertEqual(self.client.get("/api/v2/me").status_code, 200)

    def test_role_context_restricts_administrator_route(self):
        RoleAssignment.objects.filter(user=self.user, role="administrator").update(active=False)
        RoleAssignment.objects.create(user=self.user, role="lecturer")
        response = self.client.post("/api/v2/auth/login", {"login_id": "admin.one@example.invalid", "password": "Synthetic-Password-482!", "client_kind": "native"}, format="json")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['data']['access_token']}")
        denied = self.client.get("/api/v2/users")
        assert_contract(self, denied, "/users", "get")
        self.assertEqual(denied.status_code, 403)

    def test_anonymous_protected_read_is_contract_401(self):
        response = self.client.get("/api/v2/me")
        assert_contract(self, response, "/me", "get")
        self.assertEqual(response.status_code, 401)

    def test_csrf_and_browser_login_refresh_logout_contract(self):
        csrf = self.client.get("/api/v2/auth/csrf-token")
        assert_contract(self, csrf, "/auth/csrf-token", "get")
        browser = self.client.post("/api/v2/auth/login", {"login_id": "admin.one@example.invalid", "password": "Synthetic-Password-482!", "client_kind": "browser"}, format="json")
        assert_contract(self, browser, "/auth/login", "post")
        refreshed = self.client.post("/api/v2/auth/refresh", {}, format="json")
        assert_contract(self, refreshed, "/auth/refresh", "post")
        logged_out = self.client.post("/api/v2/auth/logout")
        assert_contract(self, logged_out, "/auth/logout", "post")

    def test_invalid_login_refresh_replay_and_revoked_access_contract(self):
        invalid = self.client.post("/api/v2/auth/login", {"login_id": "admin.one@example.invalid", "password": "wrong", "client_kind": "native"}, format="json")
        assert_contract(self, invalid, "/auth/login", "post")
        self.assertEqual(invalid.status_code, 401)
        logged_in = self.client.post("/api/v2/auth/login", {"login_id": "admin.one@example.invalid", "password": "Synthetic-Password-482!", "client_kind": "native"}, format="json")
        tokens = logged_in.json()["data"]
        rotated = self.client.post("/api/v2/auth/refresh", {"refresh_token": tokens["refresh_token"]}, format="json")
        assert_contract(self, rotated, "/auth/refresh", "post")
        replay = self.client.post("/api/v2/auth/refresh", {"refresh_token": tokens["refresh_token"]}, format="json")
        assert_contract(self, replay, "/auth/refresh", "post")
        self.assertEqual(replay.status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access_token']}")
        revoked = self.client.get("/api/v2/me")
        assert_contract(self, revoked, "/me", "get")
        self.assertEqual(revoked.status_code, 401)

    def test_login_throttle_matches_contract(self):
        response = None
        for _ in range(11):
            response = self.client.post("/api/v2/auth/login", {"login_id": "missing@example.invalid", "password": "synthetic", "client_kind": "native"}, format="json")
        assert_contract(self, response, "/auth/login", "post")
        self.assertEqual(response.status_code, 429)

    def test_student_and_lecturer_profiles_enforce_unique_identity(self):
        student = UserAccount.objects.create_user("student.profile@example.invalid", "Synthetic-Password-482!", display_name="Synthetic Student")
        lecturer = UserAccount.objects.create_user("lecturer.profile@example.invalid", "Synthetic-Password-482!", display_name="Synthetic Lecturer")
        StudentProfile.objects.create(user=student)
        LecturerProfile.objects.create(user=lecturer)
        other = UserAccount.objects.create_user("student.other@example.invalid", "Synthetic-Password-482!", display_name="Another Student")
        StudentProfile.objects.create(user=other)
        with self.assertRaises(IntegrityError), transaction.atomic():
            StudentProfile.objects.create(user=student)

    def test_expired_token_and_inactive_account_are_rejected(self):
        expired = RefreshToken.for_user(self.user).access_token
        expired["sid"] = "00000000-0000-0000-0000-000000000001"
        expired["role"] = "administrator"
        expired.set_exp(lifetime=timedelta(seconds=-1))
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {expired}")
        rejected = self.client.get("/api/v2/me")
        assert_contract(self, rejected, "/me", "get")
        self.assertEqual(rejected.status_code, 401)
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])
        self.client.credentials()
        rejected_login = self.client.post("/api/v2/auth/login", {"login_id": "admin.one@example.invalid", "password": "Synthetic-Password-482!", "client_kind": "native"}, format="json")
        assert_contract(self, rejected_login, "/auth/login", "post")
        self.assertEqual(rejected_login.status_code, 401)

    def test_audit_list_matches_contract_and_excludes_private_account_data(self):
        AuditEvent.objects.create(actor=self.user, action_code="synthetic_check", target_type="user_account", target_id=str(self.user.pk))
        logged_in = self.login_bearer()
        response = self.client.get("/api/v2/audit-events")
        assert_contract(self, response, "/audit-events", "get")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("password", response.content.decode().lower())
        self.assertNotIn("refresh_token", response.content.decode().lower())
