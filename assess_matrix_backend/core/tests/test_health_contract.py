import json
from pathlib import Path
from unittest.mock import patch

from django.db import DatabaseError
from django.test import SimpleTestCase, override_settings

ROOT = Path(__file__).resolve().parents[2]
OPENAPI = json.loads((ROOT / "contracts" / "openapi.json").read_text())


def resolve_schema(schema):
    if "$ref" not in schema:
        return schema
    current = OPENAPI
    for part in schema["$ref"][2:].split("/"):
        current = current[part]
    return current


def matches(value, schema):
    schema = resolve_schema(schema)
    if "anyOf" in schema:
        return any(matches(value, option) for option in schema["anyOf"])
    expected = schema.get("type")
    expected_types = expected if isinstance(expected, list) else [expected]
    for kind in expected_types:
        if kind == "null" and value is None:
            return True
        if kind == "object" and isinstance(value, dict):
            required = schema.get("required", [])
            properties = schema.get("properties", {})
            if not all(key in value for key in required):
                return False
            if schema.get("additionalProperties") is False and set(value) - set(properties):
                return False
            if all(key not in properties or matches(item, properties[key]) for key, item in value.items()):
                return True
        if kind == "array" and isinstance(value, list):
            if all(matches(item, schema.get("items", {})) for item in value):
                return True
        if kind == "string" and isinstance(value, str):
            return True
        if kind == "integer" and isinstance(value, int) and not isinstance(value, bool):
            return True
        if kind == "number" and isinstance(value, (int, float)) and not isinstance(value, bool):
            return True
        if kind == "boolean" and isinstance(value, bool):
            return True
    return False


def response_schema(path, status_code):
    operation = OPENAPI["paths"][path]["get"]
    return operation["responses"][str(status_code)]["content"]["application/json"]["schema"]


@override_settings(ALLOWED_HOSTS=["testserver", "127.0.0.1", "localhost"])
class HealthContractTests(SimpleTestCase):
    def test_liveness_matches_approved_openapi_response(self):
        response = self.client.get("/api/v2/health/live")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.headers.get("X-Request-ID"))
        self.assertTrue(matches(response.json(), response_schema("/health/live", 200)))

    @override_settings(SECURE_SSL_REDIRECT=True, SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO", "https"))
    def test_trusted_tls_proxy_avoids_a_redirect_loop(self):
        protected = self.client.get("/api/v2/health/live", HTTP_X_FORWARDED_PROTO="https")
        self.assertEqual(protected.status_code, 200)
        insecure = self.client.get("/api/v2/health/live", HTTP_X_FORWARDED_PROTO="http")
        self.assertEqual(insecure.status_code, 301)
        self.assertTrue(insecure.headers["Location"].startswith("https://"))

    def test_unknown_route_uses_approved_error_envelope(self):
        response = self.client.get("/api/v2/unknown-route")
        self.assertEqual(response.status_code, 404)
        self.assertTrue(response.headers.get("X-Request-ID"))
        self.assertTrue(matches(response.json(), OPENAPI["components"]["schemas"]["ErrorEnvelope"]))

    @patch("core.health.check_database", return_value=None)
    def test_readiness_matches_approved_openapi_response(self, _check_database):
        response = self.client.get("/api/v2/health/ready")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(matches(response.json(), response_schema("/health/ready", 200)))

    @patch("core.health.check_database", side_effect=DatabaseError("synthetic failure"))
    def test_readiness_failure_matches_approved_error_envelope(self, _check_database):
        response = self.client.get("/api/v2/health/ready")
        self.assertEqual(response.status_code, 503)
        error_schema = OPENAPI["components"]["schemas"]["ErrorEnvelope"]
        self.assertTrue(matches(response.json(), error_schema))
        self.assertEqual(response.json()["error"]["code"], "service_unavailable")
