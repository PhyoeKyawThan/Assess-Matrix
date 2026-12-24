from __future__ import annotations

import json
from datetime import timedelta
from io import BytesIO
from pathlib import Path
from typing import Any, cast

import pytest
import xlsxwriter
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from jsonschema import Draft202012Validator, FormatChecker  # type: ignore[import-untyped]
from rest_framework.test import APIClient

from academics.models import AcademicPeriod, AcademicYear
from accounts.models import User
from curriculum.models import Module
from enrollments.models import SemesterEnrollment

pytestmark = pytest.mark.django_db


def workbook(rows: list[list[Any]], headers: list[str] | None = None) -> SimpleUploadedFile:
    buffer = BytesIO()
    book = xlsxwriter.Workbook(buffer, {"in_memory": True})
    sheet = book.add_worksheet("Placements")
    column_names = headers or ["username", "program_code", "semester", "roll_number"]
    for column, value in enumerate(column_names):
        sheet.write(0, column, value)
    for row_index, values in enumerate(rows, start=1):
        for column, value in enumerate(values):
            sheet.write(row_index, column, value)
    book.close()
    return SimpleUploadedFile(
        "placements.xlsx",
        buffer.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


def make_period() -> AcademicPeriod:
    now = timezone.now()
    start = now - timedelta(days=1)
    end = now + timedelta(days=30)
    year = AcademicYear.objects.create(
        name="Synthetic 2026",
        starts_on=start.date(),
        ends_on=end.date(),
    )
    return AcademicPeriod.objects.create(
        academic_year=year,
        term=1,
        starts_at=start,
        ends_at=end,
    )


def client_for(role: User.Role) -> APIClient:
    client = APIClient()
    if role:
        user = User.objects.create_user(username=role.value.lower(), role=role)
        client.force_authenticate(user)
    return client


def validate_response(payload: Any) -> None:
    spec_path = Path(__file__).resolve().parents[3] / "postman/specs/assess-matrix-v1.json"
    spec = json.loads(spec_path.read_text())
    schema = spec["paths"]["/semester-enrollments/import/"]["post"]["responses"]["201"]["content"][
        "application/json"
    ]["schema"]
    Draft202012Validator(
        {"components": spec["components"], **schema}, format_checker=FormatChecker()
    ).validate(payload)


def validate_error_response(payload: Any, status: str) -> None:
    spec_path = Path(__file__).resolve().parents[3] / "postman/specs/assess-matrix-v1.json"
    spec = json.loads(spec_path.read_text())
    schema = spec["paths"]["/semester-enrollments/import/"]["post"]["responses"][status]["content"][
        "application/json"
    ]["schema"]
    Draft202012Validator({"components": spec["components"], **schema}).validate(payload)


def post_import(client: APIClient, period: AcademicPeriod, upload: SimpleUploadedFile):
    return client.post(
        "/api/v1/semester-enrollments/import/",
        {"academic_period_id": str(period.pk), "file": upload},
        format="multipart",
    )


def test_import_resolves_student_username_and_matches_openapi_response() -> None:
    client = client_for(User.Role.STUDENT_AFFAIRS)
    period = make_period()
    first = User.objects.create_user(username="student-one", role=User.Role.STUDENT)
    second = User.objects.create_user(username="student-two", role=User.Role.STUDENT)
    Module.objects.create(code="SYN-101", title="Synthetic semester one", semester=1, program_codes=["CST"])
    Module.objects.create(code="SYN-201", title="Synthetic semester two", semester=2, program_codes=["CST"])

    response = post_import(
        client,
        period,
        workbook([["student-one", "CST", 1, "SYN-01"], ["student-two", "CST", 2, "SYN-02"]]),
    )

    assert response.status_code == 201, response.data
    payload = cast(dict[str, Any], response.json())
    validate_response(payload)
    assert payload["count"] == 2
    assert {row["student_id"] for row in payload["results"]} == {str(first.pk), str(second.pk)}
    assert SemesterEnrollment.objects.filter(academic_period=period).count() == 2


def test_invalid_row_prevents_every_placement_from_being_saved() -> None:
    client = client_for(User.Role.ADMIN)
    period = make_period()
    User.objects.create_user(username="valid-student", role=User.Role.STUDENT)
    User.objects.create_user(username="invalid-student", role=User.Role.STUDENT)

    response = post_import(
        client,
        period,
        workbook([["valid-student", "CST", 1, "SYN-01"], ["invalid-student", "CST", 3, "SYN-02"]]),
    )

    assert response.status_code == 400
    validate_error_response(response.json(), "400")
    assert "rows" in response.data["fields"], response.data
    assert "3" in response.data["fields"]["rows"]
    assert SemesterEnrollment.objects.filter(academic_period=period).count() == 0


def test_import_rejects_unknown_username_missing_columns_and_wrong_roles() -> None:
    period = make_period()
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    unknown = post_import(affairs, period, workbook([["missing", "CST", 1, "SYN-01"]]))
    assert unknown.status_code == 400
    validate_error_response(unknown.json(), "400")
    assert "2" in unknown.data["fields"]["rows"]

    missing_header = post_import(
        affairs,
        period,
        workbook([["student", "CST", 1]], headers=["username", "program_code", "semester"]),
    )
    assert missing_header.status_code == 400
    assert "roll_number" in str(missing_header.data)

    student = client_for(User.Role.STUDENT)
    denied = post_import(student, period, workbook([["missing", "CST", 1, "SYN-01"]]))
    assert denied.status_code == 403
    validate_error_response(denied.json(), "403")
    assert (
        APIClient()
        .post(
            "/api/v1/semester-enrollments/import/",
            {
                "academic_period_id": str(period.pk),
                "file": workbook([["missing", "CST", 1, "SYN-01"]]),
            },
            format="multipart",
        )
        .status_code
        == 401
    )


def test_import_rejects_duplicate_users_and_csv_extensions() -> None:
    client = client_for(User.Role.ADMIN)
    period = make_period()
    User.objects.create_user(username="duplicate", role=User.Role.STUDENT)
    duplicate = post_import(
        client,
        period,
        workbook([["duplicate", "CST", 1, "SYN-01"], ["duplicate", "CST", 1, "SYN-02"]]),
    )
    assert duplicate.status_code == 400
    assert SemesterEnrollment.objects.filter(academic_period=period).count() == 0

    csv_upload = SimpleUploadedFile(
        "placements.csv", b"username,program_code", content_type="text/csv"
    )
    unsupported = client.post(
        "/api/v1/semester-enrollments/import/",
        {"academic_period_id": str(period.pk), "file": csv_upload},
        format="multipart",
    )
    assert unsupported.status_code == 415


def test_single_sheet_section_column_splits_rosters_and_filters_before_paging() -> None:
    client = client_for(User.Role.STUDENT_AFFAIRS)
    period = make_period()
    from teaching.models import ModuleOffering

    module = Module.objects.create(code="CS-X", title="Module", semester=3, program_codes=["CS", "CT"])
    for section in ("A", "B"):
        ModuleOffering.objects.create(
            academic_period=period, module=module, program_code="CS", section=section
        )
    for login in ("one", "two"):
        User.objects.create_user(username=login, role=User.Role.STUDENT)
    response = post_import(
        client,
        period,
        workbook(
            [["one", "CS", 3, "001", " a "], ["two", "CS", 3, "002", "B"]],
            headers=["username", "program_code", "semester", "roll_number", "section"],
        ),
    )
    assert response.status_code == 201
    validate_response(response.json())
    filtered = client.get("/api/v1/semester-enrollments/", {"section": "a", "page_size": 1}).json()
    assert filtered["count"] == 1 and filtered["results"][0]["section"] == "A"
    assert client.get("/api/v1/semester-enrollments/", {"section": ""}).json()["count"] == 0
    assert [
        p.moduleenrollment_set.get().module_offering.section
        for p in SemesterEnrollment.objects.order_by("section")
    ] == ["A", "B"]
