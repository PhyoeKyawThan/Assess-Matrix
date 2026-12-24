import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, cast

import pytest
from django.utils import timezone
from jsonschema import Draft202012Validator, FormatChecker  # type: ignore[import-untyped]
from rest_framework.test import APIClient

from accounts.models import User
from curriculum.models import Module

from .models import AcademicPeriod, AcademicYear

pytestmark = pytest.mark.django_db


def client_for(role: User.Role) -> APIClient:
    client = APIClient()
    user, _ = User.objects.get_or_create(username=role, defaults={"role": role})
    client.force_authenticate(user)
    return client


def submit(client: APIClient, resource: str, **payload: Any) -> dict[str, Any]:
    if resource == "modules":
        semester = int(payload.get("semester", 1))
        payload.setdefault("program_codes", ["CST"] if semester <= 2 else ["CS", "CT"])
    response = client.post(f"/api/v1/{resource}/", payload, format="json")
    assert response.status_code in (200, 201), response.data
    return cast(dict[str, Any], response.json())


def validate_response(path: str, payload: Any, method: str = "get", status: str = "200") -> None:
    spec_path = Path(__file__).resolve().parents[2] / "postman/specs/assess-matrix-v1.json"
    spec = json.loads(spec_path.read_text())
    response = spec["paths"][path][method]["responses"][status]
    if status == "204":
        assert "content" not in response and payload is None
        return
    contract = response["content"]["application/json"]["schema"]
    Draft202012Validator(
        {"components": spec["components"], **contract}, format_checker=FormatChecker()
    ).validate(payload)


def make_period(*, starts_at: datetime, ends_at: datetime, year_name: str) -> AcademicPeriod:
    local_start = starts_at.astimezone(timezone.get_current_timezone()).date()
    local_end = (
        (ends_at - timedelta(microseconds=1)).astimezone(timezone.get_current_timezone()).date()
    )
    year = AcademicYear.objects.create(name=year_name, starts_on=local_start, ends_on=local_end)
    return AcademicPeriod.objects.create(
        academic_year=year, term=1, starts_at=starts_at, ends_at=ends_at
    )


def test_direct_module_contract_roles_and_semester_rules() -> None:
    admin = client_for(User.Role.ADMIN)
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    payload = {"code": "SYN-101", "title": "Synthetic module", "semester": 1, "program_codes": ["CST"]}

    response = affairs.post("/api/v1/modules/", payload, format="json")
    assert response.status_code == 201, response.data
    validate_response("/modules/", response.json(), "post", "201")
    assert response.json() == {"id": response.json()["id"], **payload}
    assert admin.get("/api/v1/modules/").status_code == 200

    # Program mapping is part of the module definition and is validated against semester.
    changed = admin.patch(
        f"/api/v1/modules/{response.json()['id']}/",
        {"semester": 3, "program_codes": ["CS", "CT"]},
        format="json",
    )
    assert changed.status_code == 200
    for invalid in ({**payload, "code": "SYN-104", "semester": 11}, {**payload, "code": "SYN-105", "semester": 3}):
        assert admin.post("/api/v1/modules/", invalid, format="json").status_code == 400

    for role in (User.Role.LECTURER, User.Role.STUDENT):
        client = client_for(role)
        assert client.get("/api/v1/modules/").status_code == 403
        assert client.post("/api/v1/modules/", payload, format="json").status_code == 403
    assert APIClient().get("/api/v1/modules/").status_code == 401

    for path in ("curricula", "curriculum-semesters", "curriculum-semester-modules", "sections"):
        assert admin.get(f"/api/v1/{path}/").status_code == 404
    assert admin.post("/api/v1/semester-modules/", payload, format="json").status_code == 404


def test_module_mapping_automatically_populates_current_students(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin = client_for(User.Role.ADMIN)
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    now = timezone.now()
    current = make_period(
        starts_at=now - timedelta(days=3), ends_at=now + timedelta(days=10), year_name="Current"
    )
    previous = make_period(
        starts_at=now - timedelta(days=40), ends_at=now - timedelta(days=20), year_name="Previous"
    )
    monkeypatch.setattr("teaching.services.timezone.now", lambda: now)

    initial = submit(
        admin,
        "modules",
        code="SYN-CST-01",
        title="First common module",
        semester=1,
        program_codes=["CST"],
    )
    students = [
        User.objects.create_user(username=f"current-{n}", role=User.Role.STUDENT) for n in range(2)
    ]
    for n, student in enumerate(students):
        submit(
            affairs,
            "semester-enrollments",
            student_id=str(student.pk),
            academic_period_id=str(current.pk),
            program_code="CST",
            semester=1,
            roll_number=f"C-{n}",
        )
    old_student = User.objects.create_user(username="past-student", role=User.Role.STUDENT)
    submit(
        affairs,
        "semester-enrollments",
        student_id=str(old_student.pk),
        academic_period_id=str(previous.pk),
        program_code="CST",
        semester=1,
        roll_number="P-01",
    )

    new_module = {
        "code": "SYN-CST-02",
        "title": "Second common module",
        "semester": 1,
        "program_codes": ["CST"],
    }
    response = admin.post("/api/v1/modules/", new_module, format="json")
    assert response.status_code == 201, response.data
    validate_response("/modules/", response.json(), "post", "201")
    assert response.json()["program_codes"] == ["CST"]
    offering = Module.objects.get(pk=response.json()["id"]).moduleoffering_set.get(
        academic_period=current
    )
    assert offering.roster.count() == 2
    assert set(offering.roster.values_list("semester_enrollment__student_id", flat=True)) == {
        student.pk for student in students
    }
    assert (
        not Module.objects.get(pk=response.json()["id"])
        .moduleoffering_set.filter(academic_period=previous)
        .exists()
    )
    assert initial["id"] != response.json()["id"]


def test_mapping_changes_sync_current_roster_and_protect_assessment_work(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin = client_for(User.Role.ADMIN)
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    now = timezone.now()
    period = make_period(
        starts_at=now - timedelta(days=1), ends_at=now + timedelta(days=2), year_name="Mapping"
    )
    monkeypatch.setattr("teaching.services.timezone.now", lambda: now)
    module = submit(
        admin,
        "modules",
        code="SYN-MAP-01",
        title="Shared mapping module",
        semester=3,
        program_codes=["CS", "CT"],
    )
    students = {}
    for code in ("CS", "CT"):
        student = User.objects.create_user(username=f"mapping-{code}", role=User.Role.STUDENT)
        students[code] = student
        submit(
            affairs,
            "semester-enrollments",
            student_id=str(student.pk),
            academic_period_id=str(period.pk),
            program_code=code,
            semester=3,
            roll_number=f"{code}-001",
        )
    item = Module.objects.get(pk=module["id"])
    assert item.moduleoffering_set.count() == 2
    assert item.moduleoffering_set.filter(roster__semester_enrollment__program_code="CT").exists()

    changed = admin.patch(
        f"/api/v1/modules/{item.pk}/", {"program_codes": ["CS"]}, format="json"
    )
    assert changed.status_code == 200, changed.data
    assert not item.moduleoffering_set.filter(program_code="CT").exists()
    assert not item.moduleoffering_set.filter(roster__semester_enrollment__student=students["CT"]).exists()
    assert item.moduleoffering_set.filter(program_code="CS", roster__semester_enrollment__student=students["CS"]).exists()

    from assessments.models import AssessmentPlan

    offering = item.moduleoffering_set.get(program_code="CS")
    AssessmentPlan.objects.create(module_offering=offering, allocated_mark=10)
    rejected = admin.patch(
        f"/api/v1/modules/{item.pk}/", {"program_codes": ["CT"]}, format="json"
    )
    assert rejected.status_code == 409


def test_module_sync_rejects_ambiguous_current_period() -> None:
    admin = client_for(User.Role.ADMIN)
    now = timezone.now()
    make_period(
        starts_at=now - timedelta(days=1), ends_at=now + timedelta(days=1), year_name="Overlap A"
    )
    make_period(
        starts_at=now - timedelta(days=1), ends_at=now + timedelta(days=1), year_name="Overlap B"
    )
    response = admin.post(
        "/api/v1/modules/",
        {"code": "SYN-OVERLAP", "title": "Synthetic", "semester": 1, "program_codes": ["CST"]},
        format="json",
    )
    assert response.status_code == 409
    assert not Module.objects.filter(code="SYN-OVERLAP").exists()
