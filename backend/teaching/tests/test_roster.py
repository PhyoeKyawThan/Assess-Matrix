import pytest
from rest_framework.test import APIClient

from academics.test_catalog import client_for, submit, validate_response
from accounts.models import User

from .fixtures import assigned_offering

pytestmark = pytest.mark.django_db


def test_standalone_module_can_be_offered_only_in_its_semester() -> None:
    _, _, section = assigned_offering()
    admin = APIClient()
    admin.force_authenticate(User.objects.get(username=User.Role.ADMIN))
    right = submit(
        admin,
        "semester-modules",
        code="SYN-110",
        title="Matching module",
        semester=1,
        program_name="CST",
    )
    wrong = submit(
        admin,
        "semester-modules",
        code="SYN-310",
        title="Later module",
        semester=3,
        program_name="CS",
    )
    payload = {"academic_period_id": section["academic_period_id"], "section_ids": [section["id"]]}
    accepted = submit(admin, "module-offerings", **payload, module_id=right["id"])
    assert accepted["module_id"] == right["id"]
    rejected = admin.post(
        "/api/v1/module-offerings/", {**payload, "module_id": wrong["id"]}, format="json"
    )
    assert rejected.status_code == 400


def test_placement_adds_scoped_roster_and_rejects_duplicate() -> None:
    lecturer, offering, section = assigned_offering()
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    student = User.objects.create_user(username="synthetic-student", role=User.Role.STUDENT)
    placement = {
        "student_id": str(student.pk),
        "academic_period_id": section["academic_period_id"],
        "curriculum_semester_id": section["curriculum_semester_id"],
        "section_id": section["id"],
        "roll_number": "SYN-01",
    }
    enrolled = submit(affairs, "semester-enrollments", **placement)
    roster = lecturer.get("/api/v1/module-enrollments/")
    assert roster.status_code == 200
    [row] = roster.json()["results"]
    assert row["module_offering_id"] == offering["id"]
    assert row["semester_enrollment_id"] == enrolled["id"]
    duplicate = affairs.post("/api/v1/semester-enrollments/", placement, format="json")
    assert duplicate.status_code == 409
    assert lecturer.get("/api/v1/semester-enrollments/").status_code == 403


def test_curriculum_assigns_modules_across_sections_and_into_selected_track() -> None:
    admin = client_for(User.Role.ADMIN)
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    shared = submit(admin, "modules", code="SYN-SHARED", title="Shared")
    versions = {}
    for program, stage_modules in (
        ("CST", (shared,)),
        ("CS", (shared, submit(admin, "modules", code="SYN-CS", title="CS module"))),
        ("CT", (shared, submit(admin, "modules", code="SYN-CT", title="CT module"))),
    ):
        program_row = submit(admin, "programs", code=program, name=program)
        version = submit(admin, "curricula", program_id=program_row["id"], version="Synthetic")
        url = f"/api/v1/curricula/{version['id']}/"
        if program == "CST":
            stages = admin.get(url + "editor/").json()["semesters"]
            assert [(row["study_year"], row["term"]) for row in stages] == [(1, 1), (1, 2)]
        else:
            payload = {"curriculum_id": version["id"], "term": 1}
            assert (
                admin.post(
                    "/api/v1/curriculum-semesters/", {**payload, "study_year": 1}, format="json"
                ).status_code
                == 400
            )
            stages = [submit(admin, "curriculum-semesters", study_year=2, **payload)]
        for stage in stages:
            for module in stage_modules:
                submit(
                    admin,
                    "curriculum-semester-modules",
                    curriculum_semester_id=stage["id"],
                    module_id=module["id"],
                )
        assert admin.patch(url, {"is_frozen": True}, format="json").status_code == 200
        versions[program] = stages[-1]["id"]

    def period(year: int, term: int) -> str:
        record = submit(
            admin,
            "academic-years",
            name=str(year),
            starts_on=f"{year}-01-01",
            ends_on=f"{year}-12-31",
        )
        return str(
            submit(
                admin,
                "academic-periods",
                academic_year_id=record["id"],
                term=term,
                starts_at=f"{year}-01-01T00:00:00Z",
                ends_at=f"{year}-12-31T00:00:00Z",
            )["id"]
        )

    previous = period(2026, 2)
    upcoming = period(2027, 1)
    sections = {
        group: submit(
            admin,
            "sections",
            academic_period_id=period_id,
            curriculum_semester_id=versions[program],
            name=group,
        )
        for group, program, period_id in (
            ("A", "CST", previous),
            ("B", "CST", previous),
            ("CS", "CS", upcoming),
            ("CT", "CT", upcoming),
        )
    }
    for group, target in (("A", "CS"), ("B", "CT")):
        student = APIClient()
        account = User.objects.create_user(username=f"student-{group}", role=User.Role.STUDENT)
        student.force_authenticate(account)
        prior = submit(
            affairs,
            "semester-enrollments",
            student_id=str(account.pk),
            academic_period_id=previous,
            curriculum_semester_id=versions["CST"],
            section_id=sections[group]["id"],
            roll_number=group,
        )
        assert [
            r["offering_label"]
            for r in student.get("/api/v1/me/academic-history/").json()["results"]
        ] == [f"SYN-SHARED · {group}"]
        decision = submit(
            affairs,
            "progression-decisions",
            semester_enrollment_id=prior["id"],
            eligible=True,
            reason="Verified synthetic placement",
        )
        applied = affairs.post(
            f"/api/v1/progression-decisions/{decision['id']}/apply/",
            {
                "target_period_id": upcoming,
                "target_stage_id": versions[target],
                "target_section_id": sections[target]["id"],
                "roll_number": group,
            },
            format="json",
        )
        assert applied.status_code == 200, applied.json()
        assert {
            r["offering_label"]
            for r in student.get("/api/v1/me/academic-history/").json()["results"]
            if r["academic_period_id"] == upcoming
        } == {
            f"SYN-SHARED · {target}",
            f"SYN-{target} · {target}",
        }
        staff_path = f"/api/v1/students/{account.pk}/academic-history/"
        assert student.get(staff_path).status_code == 403
        for staff in (admin, affairs):
            payload = staff.get(staff_path).json()
            validate_response("/students/{id}/academic-history/", payload)
            assert [(row["program"], row["semester"]) for row in payload["results"]] == [
                (target, 3),
                ("CST", 2),
            ]
            assert {module["code"] for module in payload["results"][0]["modules"]} == {
                f"SYN-{target}",
                "SYN-SHARED",
            }


def test_term_review_saves_repeat_without_enrollment_and_rolls_back_invalid_batch() -> None:
    _, _, section = assigned_offering()
    admin = APIClient()
    admin.force_authenticate(User.objects.get(username=User.Role.ADMIN))
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    source = admin.get(f"/api/v1/academic-periods/{section['academic_period_id']}/").json()
    target = submit(
        admin,
        "academic-periods",
        academic_year_id=source["academic_year_id"],
        term=2,
        starts_at="2027-07-01T00:00:00Z",
        ends_at="2027-12-31T00:00:00Z",
    )
    student = User.objects.create_user(username="term-review-student", role=User.Role.STUDENT)
    placement = submit(
        affairs,
        "semester-enrollments",
        student_id=str(student.pk),
        academic_period_id=source["id"],
        curriculum_semester_id=section["curriculum_semester_id"],
        section_id=section["id"],
        roll_number="SYN-TERM-01",
    )
    path = "/api/v1/term-preparation/"
    params = {"source_period_id": source["id"], "target_period_id": target["id"]}
    repeat = {"source_enrollment_id": placement["id"], "outcome": "REPEAT"}
    nonexistent = {"source_enrollment_id": str(student.pk), "outcome": "PENDING"}
    assert admin.get(path, params).status_code == 403
    assert (
        affairs.post(path, {**params, "choices": [repeat, nonexistent]}, format="json").status_code
        == 400
    )
    before = affairs.get(path, {**params, "search": "TERM-REVIEW", "status": "UNREVIEWED"}).json()
    assert before["count"] == 1
    assert affairs.get(path, {**params, "search": "wrong"}).json()["count"] == 0
    enrollments = affairs.get(
        "/api/v1/semester-enrollments/",
        {
            "search": "syn-term-01",
            "academic_period_id": source["id"],
        },
    ).json()
    validate_response("/semester-enrollments/", enrollments)
    assert enrollments["results"][0]["username"] == student.username
    validate_response("/term-preparation/", before)
    assert before["results"][0]["saved_outcome"] is None
    response = affairs.post(path, {**params, "choices": [repeat]}, format="json")
    assert response.status_code == 200
    validate_response("/term-preparation/", response.json(), "post")
    assert response.json()["results"] == [{**repeat, "enrollment_id": None}]
    assert affairs.get(path, {**params, "status": "UNREVIEWED"}).json()["count"] == 0
    saved = affairs.get(path, {**params, "status": "REPEAT"}).json()["results"][0]
    assert saved["saved_outcome"] == "REPEAT"
    assert saved["target_enrollment_id"] is None
    assert saved["repeat_sections"] == []


def test_year_lecturer_fills_offerings_and_preserves_explicit_and_assessed_assignments() -> None:
    former_lecturer, explicit, section = assigned_offering()
    admin = APIClient()
    admin.force_authenticate(User.objects.get(username=User.Role.ADMIN))
    second = APIClient()
    assigned = User.objects.create_user(username="year-lecturer", role=User.Role.LECTURER)
    replacement = User.objects.create_user(username="next-lecturer", role=User.Role.LECTURER)
    second.force_authenticate(assigned)
    period = admin.get(f"/api/v1/academic-periods/{section['academic_period_id']}/").json()
    url = f"/api/v1/academic-years/{period['academic_year_id']}/module-lecturers/"
    module_id = explicit["module_id"]

    def offering(name: str) -> str:
        group = submit(
            admin,
            "sections",
            academic_period_id=period["id"],
            curriculum_semester_id=section["curriculum_semester_id"],
            name=name,
        )
        result = submit(
            admin,
            "module-offerings",
            academic_period_id=period["id"],
            section_ids=[group["id"]],
            module_id=module_id,
        )
        return str(result["id"])

    before = offering("Before annual assignment")
    data = {"module_id": module_id, "lecturer_id": str(assigned.pk)}
    assert second.get(url).status_code == 403
    applied = admin.post(url, data, format="json")
    assert applied.status_code == 200, applied.json()
    validate_response("/academic-years/{id}/module-lecturers/", applied.json(), "post")
    assert applied.json()["updated_offerings"] == 1
    assert applied.json()["preserved_offerings"] == 1
    assert admin.post(url, data, format="json").json()["updated_offerings"] == 0
    after = offering("After annual assignment")

    def ids(client: APIClient) -> set[str]:
        return {row["id"] for row in client.get("/api/v1/module-offerings/").json()["results"]}

    assert ids(second) == {before, after}
    submit(second, "assessment-plans", module_offering_id=before, allocated_mark="10")
    updated = admin.post(url, {**data, "lecturer_id": str(replacement.pk)}, format="json")
    assert updated.status_code == 200, updated.json()
    assert updated.json()["updated_offerings"] == 1
    assert updated.json()["preserved_offerings"] == 2
    assert ids(second) == {before}
    assert ids(former_lecturer) == {explicit["id"]}
    second.force_authenticate(replacement)
    assert ids(second) == {after}
    listed = admin.get(url, {"search": "SYN"}).json()
    validate_response("/academic-years/{id}/module-lecturers/", listed)
    assert listed["results"][0]["lecturer_id"] == str(replacement.pk)
    submit(admin, "modules", code="A-SYN-OTHER", title="Unmapped module")
    stage_filter = {"curriculum_semester_id": section["curriculum_semester_id"]}
    filtered = admin.get(url, {**stage_filter, "search": "SYN", "page_size": 1})
    assert filtered.status_code == 200
    assert filtered.json()["count"] == 1
    assert filtered.json()["results"][0]["module_id"] == module_id
    assert admin.get(url, {**stage_filter, "search": "UNMATCHED"}).json()["count"] == 0
    assert admin.get(url, {"curriculum_semester_id": "invalid"}).status_code == 400
