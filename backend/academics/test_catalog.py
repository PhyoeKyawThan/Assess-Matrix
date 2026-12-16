import json
from pathlib import Path
from typing import Any, cast

import pytest
from jsonschema import Draft202012Validator, FormatChecker  # type: ignore[import-untyped]
from rest_framework.test import APIClient

from accounts.models import User
from curriculum.models import Module

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin() -> APIClient:
    return client_for(User.Role.ADMIN)


def client_for(role: User.Role) -> APIClient:
    client = APIClient()
    client.force_authenticate(User.objects.create_user(username=role, role=role))
    return client


def submit(admin: APIClient, resource: str, **payload: Any) -> dict[str, Any]:
    response = admin.post(f"/api/v1/{resource}/", payload, format="json")
    assert response.status_code == 201, response.data
    return cast(dict[str, Any], response.json())


def curriculum_graph(admin: APIClient) -> tuple[str, str, str, str]:
    program = submit(admin, "programs", code="SYN", name="Synthetic program")
    version = submit(admin, "curricula", program_id=program["id"], version="2027")
    stage = submit(admin, "curriculum-semesters", curriculum_id=version["id"], study_year=1, term=1)
    module = submit(admin, "modules", code="SYN-101", title="Synthetic module")
    mapping = submit(
        admin,
        "curriculum-semester-modules",
        curriculum_semester_id=stage["id"],
        module_id=module["id"],
    )
    return version["id"], stage["id"], module["id"], mapping["id"]


def validate_response(path: str, payload: Any, method: str = "get", status: str = "200") -> None:
    spec_path = Path(__file__).resolve().parents[2] / "postman/specs/assess-matrix-v1.json"
    spec = json.loads(spec_path.read_text())
    operation = spec["paths"][path][method]
    response = operation["responses"][status]
    if status == "204":
        assert "content" not in response
        assert payload is None
        return
    contract = response["content"]["application/json"]["schema"]
    schema = {"components": spec["components"], **contract}
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(payload)


def test_catalog_role_matrix_and_contract(admin: APIClient) -> None:
    program = submit(admin, "programs", code="SYN", name="Synthetic program")
    detail = f"/api/v1/programs/{program['id']}/"
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    assert affairs.patch(detail, {"name": "Updated"}, format="json").status_code == 403
    response = affairs.get(detail)
    assert response.status_code == 200
    validate_response("/programs/{id}/", response.json())
    for role in (User.Role.LECTURER, User.Role.STUDENT):
        client = client_for(role)
        assert client.get("/api/v1/programs/").status_code == 403
        assert client.get(detail).status_code == 403
    assert APIClient().get(detail).status_code == 401
    assert admin.get("/api/v1/programs/?page_size=101").status_code == 400
    assert admin.patch(detail, {"code": "OTHER"}, format="json").status_code == 400


def test_enrollment_student_options_scope_search_and_contract(admin: APIClient) -> None:
    path = "/semester-enrollments/student-options/"
    url = f"/api/v1{path}"
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    student = User.objects.create_user(
        username="pilot_student",
        role=User.Role.STUDENT,
        first_name="Synthetic",
        last_name="Learner",
    )
    other_student = User.objects.create_user(username="pilot_student_2", role=User.Role.STUDENT)
    User.objects.create_user(username="pilot_inactive", role=User.Role.STUDENT, is_active=False)
    User.objects.create_user(username="pilot_lecturer", role=User.Role.LECTURER)

    assert APIClient().get(url, {"search": "pilot"}).status_code == 401
    assert admin.get(url, {"search": "pilot"}).status_code == 403
    for role in (User.Role.LECTURER, User.Role.STUDENT):
        assert client_for(role).get(url, {"search": "pilot"}).status_code == 403

    response = affairs.get(url, {"search": " SYNTHETIC LEARNER "})
    assert response.status_code == 200
    assert "no-store" in response["Cache-Control"]
    validate_response(path, response.json())
    assert response.json()["results"] == [
        {"id": str(student.pk), "username": "pilot_student", "name": "Synthetic Learner"}
    ]
    first = affairs.get(url, {"search": "PILOT", "page_size": "1"}).json()
    assert first["count"] == 2
    assert first["next"]
    assert first["results"][0]["id"] == str(student.pk)
    second = affairs.get(url, {"search": "PILOT", "page_size": "1", "page": "2"}).json()
    assert second["results"] == [
        {"id": str(other_student.pk), "username": "pilot_student_2", "name": ""}
    ]
    for search in ("", "  ", "x" * 302):
        invalid = affairs.get(url, {"search": search})
        assert invalid.status_code == 400
        validate_response(path, invalid.json(), status="400")
    assert affairs.get(url).status_code == 400
    assert affairs.get(url, {"search": "missing"}).json()["results"] == []


def test_standalone_modules_contract_and_roles(admin: APIClient) -> None:
    path = "/api/v1/semester-modules/"
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    legacy = submit(admin, "modules", code="SYN-LEGACY", title="Synthetic legacy module")
    previous = Module.objects.create(code="SYN-200", title="Older standalone module", semester=2)
    payload = {
        "code": "SYN-101",
        "title": "Synthetic introduction",
        "semester": 1,
        "program_name": "CST",
    }
    first = submit(affairs, "semester-modules", **payload)
    middle = submit(
        admin,
        "semester-modules",
        code="SYN-306",
        title="Synthetic systems",
        semester=6,
        program_name="CS",
    )
    last = submit(
        admin,
        "semester-modules",
        code="SYN-510",
        title="Synthetic project",
        semester=10,
        program_name="CT",
    )
    validate_response("/semester-modules/", first, "post", "201")
    validate_response("/semester-modules/", last, "post", "201")
    assert first == {"id": first["id"], **payload}
    assert affairs.post(path, payload, format="json").status_code == 409
    assert affairs.post(path, {**payload, "code": legacy["code"]}, format="json").status_code == 409
    for invalid in (
        {"code": "SYN-102", "title": "Missing program", "semester": 1},
        {**payload, "program_name": "OTHER"},
        {**payload, "program_name": None},
        {**payload, "program_name": "CS"},
        {**payload, "semester": 2, "program_name": "CT"},
        {**payload, "semester": 3, "program_name": "CST"},
        {**payload, "semester": 0},
        {**payload, "semester": 11},
        {**payload, "curriculum_id": legacy["id"]},
        {**payload, "academic_year_id": legacy["id"]},
    ):
        assert affairs.post(path, invalid, format="json").status_code == 400
    assert affairs.post("/api/v1/modules/", {"code": "OTHER", "title": "Other"}).status_code == 403
    for caller in (admin, affairs):
        response = caller.get(path)
        assert response.status_code == 200
        validate_response("/semester-modules/", response.json())
        assert response.json()["results"] == [
            first,
            {
                "id": str(previous.pk),
                "code": previous.code,
                "title": previous.title,
                "semester": 2,
                "program_name": None,
            },
            middle,
            last,
        ]
    for caller, expected in (
        (APIClient(), 401),
        (client_for(User.Role.LECTURER), 403),
        (client_for(User.Role.STUDENT), 403),
    ):
        assert caller.get(path).status_code == expected
        assert caller.post(path, payload, format="json").status_code == expected
        assert (
            caller.patch(f"{path}{first['id']}/", {"title": "Changed"}, format="json").status_code
            == expected
        )


def test_delete_standalone_module_roles_and_protected_references(admin: APIClient) -> None:
    path = "/api/v1/semester-modules/"
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    for caller, code in ((admin, "SYN-DEL-01"), (affairs, "SYN-DEL-03")):
        module = submit(
            admin, "semester-modules", code=code, title="Unused module",
            semester=1, program_name="CST",
        )
        url = f"{path}{module['id']}/"
        deleted = caller.delete(url)
        assert deleted.status_code == 204
        validate_response("/semester-modules/{id}/", deleted.data, "delete", "204")
        assert caller.delete(url).status_code == 404

    protected = submit(
        admin, "semester-modules", code="SYN-DEL-02", title="Mapped module",
        semester=1, program_name="CST",
    )
    _, stage_id, _, _ = curriculum_graph(admin)
    mapping = submit(
        admin, "curriculum-semester-modules",
        curriculum_semester_id=stage_id, module_id=protected["id"],
    )
    conflict_url = f"{path}{protected['id']}/"
    conflict = affairs.delete(conflict_url)
    assert conflict.status_code == 409
    validate_response("/semester-modules/{id}/", conflict.json(), "delete", "409")
    assert Module.objects.filter(pk=protected["id"]).exists()
    assert admin.delete(f"/api/v1/curriculum-semester-modules/{mapping['id']}/").status_code == 405
    assert admin.delete(conflict_url).status_code == 409

    legacy = submit(admin, "modules", code="SYN-DEL-LEGACY", title="Legacy module")
    assert admin.delete(f"{path}{legacy['id']}/").status_code == 404
    for caller, expected, suffix in (
        (APIClient(), 401, "A"),
        (client_for(User.Role.LECTURER), 403, "L"),
        (client_for(User.Role.STUDENT), 403, "S"),
    ):
        denied_module = submit(
            admin, "semester-modules", code=f"SYN-D-{expected}-{suffix}",
            title="Role check", semester=2, program_name="CST",
        )
        assert caller.delete(f"{path}{denied_module['id']}/").status_code == expected
        assert Module.objects.filter(pk=denied_module["id"]).exists()

def test_edit_standalone_module_validates_final_classification(admin: APIClient) -> None:
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    module = Module.objects.create(code="SYN-020", title="Older module", semester=2)
    url = f"/api/v1/semester-modules/{module.pk}/"
    edited = affairs.patch(url, {"title": "Common core"}, format="json")
    assert edited.status_code == 200
    assert edited.json()["program_name"] is None
    assert affairs.patch(url, {"code": "OTHER"}, format="json").status_code == 400
    assert affairs.patch(url, {"program_name": "CS"}, format="json").status_code == 400
    moved = admin.patch(url, {"semester": 3, "program_name": "CS"}, format="json")
    assert moved.status_code == 200
    validate_response("/semester-modules/{id}/", moved.json(), "patch")
    assert moved.json() == {
        "id": str(module.pk),
        "code": module.code,
        "title": "Common core",
        "semester": 3,
        "program_name": "CS",
    }
    assert admin.patch(url, {"semester": 2}, format="json").status_code == 400
    assert admin.patch(url, {}, format="json").status_code == 400
    module.refresh_from_db()
    assert (module.semester, module.program_name) == (3, "CS")


def test_edit_standalone_module_preserves_frozen_curriculum(admin: APIClient) -> None:
    version_id, stage_id, legacy_id, _ = curriculum_graph(admin)
    module = submit(
        admin, "semester-modules", code="SYN-011", title="Original", semester=1, program_name="CST"
    )
    submit(
        admin,
        "curriculum-semester-modules",
        curriculum_semester_id=stage_id,
        module_id=module["id"],
    )
    url = f"/api/v1/semester-modules/{module['id']}/"
    assert admin.patch(url, {"semester": 2}, format="json").status_code == 409
    version = admin.patch(f"/api/v1/curricula/{version_id}/", {"is_frozen": True}, format="json")
    assert version.status_code == 200
    assert admin.patch(url, {"title": "Changed"}, format="json").status_code == 409
    assert (
        admin.patch(
            f"/api/v1/semester-modules/{legacy_id}/", {"title": "Changed"}, format="json"
        ).status_code
        == 404
    )


@pytest.mark.parametrize(("semester", "program"), [(2, "CST"), (3, "CS"), (3, "CT")])
def test_standalone_module_program_transition(
    admin: APIClient, semester: int, program: str
) -> None:
    module = submit(
        admin,
        "semester-modules",
        code="SYN-200",
        title="Synthetic module",
        semester=semester,
        program_name=program,
    )
    assert module["program_name"] == program
    assert module["semester"] == semester


@pytest.mark.parametrize("duration", [4, 5])
def test_curriculum_editor_generates_semesters_and_adds_modules(
    admin: APIClient, duration: int
) -> None:
    program = submit(
        admin, "programs", code="SYN", name="Synthetic program", duration_years=duration
    )
    validate_response("/programs/{id}/", program)
    version = submit(admin, "curricula", program_id=program["id"], version="2027")
    detail = f"/api/v1/curricula/{version['id']}/"
    editor = f"{detail}editor/"
    response = admin.get(editor)
    assert response.status_code == 200
    validate_response("/curricula/{id}/editor/", response.json())
    semesters = response.json()["semesters"]
    assert [(entry["study_year"], entry["term"]) for entry in semesters] == [
        (year, term) for year in range(1, duration + 1) for term in (1, 2)
    ]
    assert all(not entry["modules"] for entry in semesters)
    assert (
        admin.post(
            "/api/v1/curriculum-semesters/",
            {"curriculum_id": version["id"], "study_year": duration + 1, "term": 1},
            format="json",
        ).status_code
        == 409
    )
    resource = "curriculum-semester-modules"
    path = f"/api/v1/{resource}/"
    semester_id = semesters[-1]["id"]
    module = {"code": "SYN-401", "title": "Synthetic capstone"}
    payload = {"curriculum_semester_id": semester_id, "new_module": module}
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    assert affairs.get(editor).status_code == 200
    assert affairs.post(path, payload, format="json").status_code == 403
    assert client_for(User.Role.STUDENT).get(editor).status_code == 403
    assert APIClient().get(editor).status_code == 401
    mapping = submit(admin, resource, **payload)
    module_id = mapping["module_id"]
    assert admin.post(path, payload, format="json").status_code == 409
    assert admin.post(path, {**payload, "module_id": module_id}, format="json").status_code == 400
    assert (
        admin.post(path, {"curriculum_semester_id": semester_id}, format="json").status_code == 400
    )
    assert Module.objects.count() == 1
    submit(admin, resource, curriculum_semester_id=semesters[0]["id"], module_id=module_id)
    updated = admin.get(editor).json()
    validate_response("/curricula/{id}/editor/", updated)
    for entry in (updated["semesters"][0], updated["semesters"][-1]):
        assert entry["modules"] == [{"id": module_id, **module}]
    assert all(not entry["modules"] for entry in updated["semesters"][1:-1])
    assert admin.patch(detail, {"is_frozen": True}, format="json").status_code == 409
    for semester in semesters[1:-1]:
        submit(admin, resource, curriculum_semester_id=semester["id"], module_id=module_id)
    assert admin.patch(detail, {"is_frozen": True}, format="json").status_code == 200
    payload["new_module"] = {"code": "SYN-402", "title": "Synthetic elective"}
    assert admin.post(path, payload, format="json").status_code == 409
    assert Module.objects.count() == 1


def test_assign_duration_to_existing_program_preserves_frozen_history(admin: APIClient) -> None:
    frozen_id, frozen_semester_id, module_id, _ = curriculum_graph(admin)
    program_id = admin.get(f"/api/v1/curricula/{frozen_id}/").json()["program_id"]
    assert (
        admin.patch(
            f"/api/v1/curricula/{frozen_id}/", {"is_frozen": True}, format="json"
        ).status_code
        == 200
    )
    draft = submit(admin, "curricula", program_id=program_id, version="2028")
    semester = submit(
        admin, "curriculum-semesters", curriculum_id=draft["id"], study_year=2, term=2
    )
    submit(
        admin,
        "curriculum-semester-modules",
        curriculum_semester_id=semester["id"],
        module_id=module_id,
    )
    detail = f"/api/v1/programs/{program_id}/"
    assert admin.patch(detail, {"duration_years": 4}, format="json").status_code == 200
    assert admin.patch(detail, {"duration_years": 5}, format="json").status_code == 409
    updated = admin.get(f"/api/v1/curricula/{draft['id']}/editor/").json()["semesters"]
    assert len(updated) == 8
    assert updated[3]["id"] == semester["id"]
    assert updated[3]["modules"][0]["id"] == module_id
    frozen = admin.get(f"/api/v1/curricula/{frozen_id}/editor/").json()["semesters"]
    assert [entry["id"] for entry in frozen] == [frozen_semester_id]


def test_calendar_rejects_overlap_and_invalid_year_edits(admin: APIClient) -> None:
    year = submit(
        admin, "academic-years", name="2027", starts_on="2027-01-01", ends_on="2027-12-31"
    )
    period = submit(
        admin,
        "academic-periods",
        academic_year_id=year["id"],
        term=1,
        starts_at="2027-01-01T00:00:00+06:30",
        ends_at="2027-06-01T00:00:00+06:30",
    )
    payload = {
        "academic_year_id": year["id"],
        "term": 2,
        "starts_at": "2027-05-31T00:00:00+06:30",
        "ends_at": "2027-10-01T00:00:00+06:30",
    }
    assert admin.post("/api/v1/academic-periods/", payload, format="json").status_code == 409
    payload["starts_at"] = period["ends_at"]
    assert admin.post("/api/v1/academic-periods/", payload, format="json").status_code == 201
    response = admin.patch(
        f"/api/v1/academic-years/{year['id']}/", {"starts_on": "2027-02-01"}, format="json"
    )
    assert response.status_code == 409


def test_freeze_preserves_stages_mappings_and_module_titles(admin: APIClient) -> None:
    version, stage, module, mapping = curriculum_graph(admin)
    version_path = f"/api/v1/curricula/{version}/"
    assert admin.patch(version_path, {"is_frozen": True}, format="json").status_code == 200
    assert admin.patch(version_path, {"is_frozen": False}, format="json").status_code == 400
    patch_checks = [
        (f"curriculum-semesters/{stage}", {"study_year": 2}),
        (f"curriculum-semester-modules/{mapping}", {"module_id": module}),
        (f"modules/{module}", {"title": "Changed title"}),
    ]
    for path, payload in patch_checks:
        assert admin.patch(f"/api/v1/{path}/", payload, format="json").status_code == 409
    assert admin.get(f"/api/v1/modules/{module}/").json()["title"] == "Synthetic module"


def test_section_requires_frozen_version(admin: APIClient) -> None:
    version, stage, _, _ = curriculum_graph(admin)
    year = submit(
        admin, "academic-years", name="2027", starts_on="2027-01-01", ends_on="2027-12-31"
    )
    period = submit(
        admin,
        "academic-periods",
        academic_year_id=year["id"],
        term=1,
        starts_at="2027-01-01T00:00:00Z",
        ends_at="2027-06-01T00:00:00Z",
    )
    section = {"academic_period_id": period["id"], "curriculum_semester_id": stage, "name": "A"}
    assert admin.post("/api/v1/sections/", section, format="json").status_code == 409
    assert (
        admin.patch(f"/api/v1/curricula/{version}/", {"is_frozen": True}, format="json").status_code
        == 200
    )
    assert admin.post("/api/v1/sections/", section, format="json").status_code == 201
    assert admin.post("/api/v1/sections/", section, format="json").status_code == 409
