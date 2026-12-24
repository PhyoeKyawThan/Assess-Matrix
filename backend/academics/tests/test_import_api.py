from typing import Any
from unittest.mock import patch

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError
from rest_framework.test import APIClient

from academics.models import AcademicImport, AcademicPeriod, AcademicYear
from academics.test_catalog import client_for, validate_response
from academics.workbooks.schema import MAX_BYTES, TEMPLATE
from academics.workbooks.views import MIME
from accounts.models import User
from curriculum.models import Module
from enrollments.models import SemesterEnrollment
from teaching.models import ModuleEnrollment, TeachingAssignment

from .test_workbook import fixture_file, sample

pytestmark = pytest.mark.django_db
BASE = "/api/v1/academic-imports/"


def upload(
    client: APIClient,
    content: bytes,
    term: int = 1,
    token: str | None = None,
    status: int = 200,
    filename: str = "academic.xlsx",
) -> dict[str, Any]:
    action = "preview" if token is None else "commit"
    payload: dict[str, Any] = {"term": term, "file": SimpleUploadedFile(filename, content, MIME)}
    if token is not None:
        payload["preview_token"] = token
    response = client.post(f"{BASE}{action}/", payload, format="multipart")
    assert response.status_code == status, response.data
    result = response.json()
    validate_response(f"/academic-imports/{action}/", result, "post", str(status))
    return result


@pytest.mark.parametrize("role", [User.Role.STUDENT, User.Role.LECTURER, User.Role.STUDENT_AFFAIRS])
def test_admin_only(role: User.Role) -> None:
    client = client_for(role)
    for suffix in ["", "template/"]:
        response = client.get(BASE + suffix)
        assert response.status_code == 403
        validate_response("/academic-imports/" + suffix, response.json(), status="403")
    upload(client, b"x", status=403)
    upload(client, b"x", token="bogus", status=403)


def test_template_and_input_guards() -> None:
    assert APIClient().get(BASE).status_code == 401
    client = client_for(User.Role.ADMIN)
    response = client.get(BASE + "template/", HTTP_ACCEPT=MIME)
    assert response.status_code == 200 and response["Content-Type"] == MIME
    assert b"".join(response.streaming_content) == TEMPLATE.read_bytes()
    upload(client, b"invalid", status=400)
    upload(client, b"invalid", filename="bad.xls", status=400)
    upload(client, b"x" * (MAX_BYTES + 1), status=413)
    upload(client, TEMPLATE.read_bytes(), term=3, status=400)
    invalid = upload(client, TEMPLATE.read_bytes())
    assert invalid["issues"] and invalid["preview_token"] is None
    assert client.post(BASE + "preview/", {}, format="json").status_code == 415


def test_atomic_confirm_receipt_history_and_replay() -> None:
    admin = client_for(User.Role.ADMIN)
    content = fixture_file(sample())
    result = upload(admin, content)
    assert result["preview_token"] and not result["issues"]
    assert not AcademicYear.objects.exists() and not AcademicImport.objects.exists()
    receipt = upload(admin, content, token=result["preview_token"])
    assert receipt["summary"] == result["summary"]
    assert receipt["actor"] == "ADMIN"
    assert upload(admin, content, token=result["preview_token"]) == receipt
    assert AcademicImport.objects.count() == 1 and AcademicPeriod.objects.count() == 1
    assert not User.objects.get(username="S001").has_usable_password()
    assert ModuleEnrollment.objects.get().semester_enrollment.roll_number == "001"
    assert TeachingAssignment.objects.get().lecturer.username == "L001"
    history = admin.get(BASE)
    validate_response("/academic-imports/", history.json())
    assert history.json() == [receipt]
    assert "no-store" in history["Cache-Control"]
    repeated = upload(admin, content)
    assert all(row["created"] == row["updated"] == 0 for row in repeated["summary"])


def test_wrong_file_actor_term_signature_and_expired_preview() -> None:
    admin = client_for(User.Role.ADMIN)
    content = fixture_file(sample())
    token = upload(admin, content)["preview_token"]
    other = APIClient()
    other.force_authenticate(User.objects.create(username="another", role=User.Role.ADMIN))
    upload(other, content, token=token, status=409)
    upload(admin, content, term=2, token=token, status=409)
    upload(admin, content + b"x", token=token, status=409)
    upload(admin, content, token=token + "!", status=409)
    with patch("academics.workbooks.service.PREVIEW_SECONDS", -1):
        upload(admin, content, token=token, status=409)
    assert not AcademicImport.objects.exists() and not AcademicYear.objects.exists()


def test_stale_database_or_late_integrity_error_rolls_back() -> None:
    admin = client_for(User.Role.ADMIN)
    content = fixture_file(sample())
    token = upload(admin, content)["preview_token"]
    with patch.object(AcademicImport.objects, "create", side_effect=IntegrityError("late failure")):
        upload(admin, content, token=token, status=409)
    assert not AcademicYear.objects.exists() and not Module.objects.exists()
    assert User.objects.count() == 1 and not SemesterEnrollment.objects.exists()
    Module.objects.create(code="CS-1", title="First module", semester=1, program_codes=["CST"])
    upload(admin, content, token=token, status=409)
    assert not AcademicYear.objects.exists() and not AcademicImport.objects.exists()
