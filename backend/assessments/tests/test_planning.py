import json
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from rest_framework.test import APIClient

from academics.test_catalog import client_for, submit
from accounts.models import User
from teaching.tests.fixtures import assigned_offering

pytestmark = pytest.mark.django_db


def test_allocations_schedule_and_scope() -> None:
    lecturer, offering, _ = assigned_offering()
    base = "/api/v1"
    plan = submit(
        lecturer, "assessment-plans", module_offering_id=offering["id"], allocated_mark="40"
    )
    plan_url = f"{base}/assessment-plans/{plan['id']}/"
    assert lecturer.post(plan_url + "publish/", {}, format="json").status_code == 409
    category = submit(
        lecturer,
        "assessment-categories",
        assessment_plan_id=plan["id"],
        title="Coursework",
        allocated_mark="40",
    )
    payload = {
        "category_id": category["id"],
        "title": "Synthetic task",
        "delivery_mode": "ONLINE",
        "submission_types": ["TEXT"],
        "raw_max_mark": "20",
        "allocated_mark": "40",
        "starts_at": "2027-06-01T03:00:00Z",
        "ends_at": "2027-06-08T03:00:00Z",
    }
    assert (
        lecturer.post(
            f"{base}/assessment-items/", {**payload, "submission_types": []}, format="json"
        ).status_code
        == 400
    )
    item = submit(lecturer, "assessment-items", **payload)
    contract = json.loads(
        (Path(__file__).resolve().parents[3] / "postman/specs/assess-matrix-v1.json").read_text()
    )
    schema = {"components": contract["components"], "$ref": "#/components/schemas/Item"}
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(item)
    item_url = f"{base}/assessment-items/{item['id']}/"
    other = APIClient()
    other.force_authenticate(
        User.objects.create_user(username="other-lecturer", role=User.Role.LECTURER)
    )
    assert other.get(item_url).status_code == 404
    assert other.post(f"{base}/assessment-items/", payload, format="json").status_code == 404
    assert client_for(User.Role.STUDENT).get(item_url).status_code == 403
    assert lecturer.post(plan_url + "publish/", {}, format="json").status_code == 200
    assert lecturer.patch(item_url, {"title": "Changed"}, format="json").status_code == 409
    with patch("assessments.services.timezone.now", return_value=datetime(2027, 5, 30, tzinfo=UTC)):
        assert (
            lecturer.post(item_url + "publish/", {}, format="json").json()["status"] == "SCHEDULED"
        )
        assert lecturer.post(item_url + "close/", {}, format="json").status_code == 409
    with patch("assessments.services.timezone.now", return_value=datetime(2027, 6, 2, tzinfo=UTC)):
        assert lecturer.get(item_url).json()["state"] == "OPEN"
        assert (
            lecturer.post(plan_url + "revise/", {"reason": "Change"}, format="json").status_code
            == 409
        )
        assert lecturer.post(item_url + "close/", {}, format="json").json()["status"] == "CLOSED"
