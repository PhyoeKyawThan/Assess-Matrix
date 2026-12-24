import pytest
from rest_framework.test import APIClient

from academics.test_catalog import client_for, submit, validate_response
from accounts.models import User
from teaching.models import ModuleOffering, TeachingAssignment

from .fixtures import assigned_offering

pytestmark = pytest.mark.django_db


def test_placement_adds_one_roster_per_matching_module_and_rejects_duplicate() -> None:
    lecturer, offering, period = assigned_offering()
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    student = User.objects.create_user(username="synthetic-student", role=User.Role.STUDENT)
    placement = {
        "student_id": str(student.pk),
        "academic_period_id": period["academic_period_id"],
        "program_code": "CST",
        "semester": 1,
        "roll_number": "SYN-01",
    }
    enrolled = submit(affairs, "semester-enrollments", **placement)
    validate_response("/semester-enrollments/", enrolled, "post", "201")
    roster = lecturer.get("/api/v1/module-enrollments/")
    assert roster.status_code == 200
    [row] = roster.json()["results"]
    assert row["module_offering_id"] == offering["id"]
    assert row["semester_enrollment_id"] == enrolled["id"]
    duplicate = affairs.post("/api/v1/semester-enrollments/", placement, format="json")
    assert duplicate.status_code == 201
    assert duplicate.json()["id"] == enrolled["id"]
    assert lecturer.get("/api/v1/semester-enrollments/").status_code == 403
    assert (
        affairs.post(
            "/api/v1/module-enrollments/",
            {"module_offering_id": offering["id"], "semester_enrollment_id": enrolled["id"]},
            format="json",
        ).status_code
        == 403
    )


def test_placement_requires_matching_catalog_modules() -> None:
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    admin = client_for(User.Role.ADMIN)
    year = submit(
        admin, "academic-years", name="2028", starts_on="2028-01-01", ends_on="2028-12-31"
    )
    period = submit(
        admin,
        "academic-periods",
        academic_year_id=year["id"],
        term=1,
        starts_at="2028-01-01T00:00:00Z",
        ends_at="2028-07-01T00:00:00Z",
    )
    student = User.objects.create_user(username="no-modules-yet", role=User.Role.STUDENT)
    response = affairs.post(
        "/api/v1/semester-enrollments/",
        {
            "student_id": str(student.pk),
            "academic_period_id": period["id"],
            "program_code": "CST",
            "semester": 1,
            "roll_number": "SYN-02",
        },
        format="json",
    )
    assert response.status_code == 409
    assert not student.semesterenrollment_set.exists()

    submit(
        admin,
        "modules",
        code="SYN-CST-02",
        title="Common module",
        semester=2,
    )
    invalid = affairs.post(
        "/api/v1/semester-enrollments/",
        {
            "student_id": str(student.pk),
            "academic_period_id": period["id"],
            "program_code": "CS",
            "semester": 2,
            "roll_number": "SYN-03",
        },
        format="json",
    )
    assert invalid.status_code == 400


def test_staff_term_review_keeps_promotion_manual_and_rolls_back_invalid_batch() -> None:
    _, _, period = assigned_offering()
    admin = client_for(User.Role.ADMIN)
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    source = admin.get(f"/api/v1/academic-periods/{period['academic_period_id']}/").json()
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
        program_code="CST",
        semester=1,
        roll_number="SYN-TERM-01",
    )
    path = "/api/v1/term-preparation/"
    params = {"source_period_id": source["id"], "target_period_id": target["id"]}
    pending = {"source_enrollment_id": placement["id"], "outcome": "PENDING"}
    nonexistent = {"source_enrollment_id": str(student.pk), "outcome": "PENDING"}
    assert admin.get(path, params).status_code == 200
    invalid = affairs.post(path, {**params, "choices": [pending, nonexistent]}, format="json")
    assert invalid.status_code == 400
    before = affairs.get(path, {**params, "status": "UNREVIEWED"}).json()
    assert before["count"] == 1
    validate_response("/term-preparation/", before)
    response = affairs.post(path, {**params, "choices": [pending]}, format="json")
    assert response.status_code == 200
    validate_response("/term-preparation/", response.json(), "post")
    assert affairs.get(path, {**params, "status": "UNREVIEWED"}).json()["count"] == 0
    saved = affairs.get(path, {**params, "status": "PENDING"}).json()["results"][0]
    assert saved["saved_outcome"] == "PENDING"
    assert saved["target_enrollment_id"] is None


def test_staff_advances_only_to_a_catalog_available_program_semester() -> None:
    _, _, period = assigned_offering()
    admin = client_for(User.Role.ADMIN)
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    for code, program, semester in (
        ("SYN-CST-02", "CST", 2),
        ("SYN-CS-03", "CS", 3),
        ("SYN-CT-03", "CT", 3),
    ):
        submit(
            admin,
            "modules",
            code=code,
            title=f"{program} module",
            semester=semester,
        )
    student = User.objects.create_user(username="semester-only-student", role=User.Role.STUDENT)
    placement = submit(
        affairs,
        "semester-enrollments",
        student_id=str(student.pk),
        academic_period_id=period["academic_period_id"],
        program_code="CST",
        semester=2,
        roll_number="SYN-02",
    )
    source_period = admin.get(f"/api/v1/academic-periods/{period['academic_period_id']}/").json()
    target = submit(
        admin,
        "academic-periods",
        academic_year_id=source_period["academic_year_id"],
        term=2,
        starts_at="2027-07-01T00:00:00Z",
        ends_at="2027-12-31T00:00:00Z",
    )
    path = "/api/v1/term-preparation/"
    params = {"source_period_id": source_period["id"], "target_period_id": target["id"]}
    row = affairs.get(path, params).json()["results"][0]
    assert row["target_program_options"] == ["CS", "CT"]
    choice = {
        "source_enrollment_id": placement["id"],
        "outcome": "PROMOTE",
        "target_program_code": "CT",
        "target_section": "B",
    }
    payload = {**params, "choices": [choice]}
    assert affairs.post(path, payload, format="json").status_code == 200
    assert affairs.post(path, payload, format="json").status_code == 200
    changed = {**params, "choices": [{**choice, "target_program_code": "CS"}]}
    assert affairs.post(path, changed, format="json").status_code == 409
    moved = affairs.get(
        "/api/v1/semester-enrollments/", {"academic_period_id": target["id"]}
    ).json()["results"]
    [next_placement] = [row for row in moved if row["student_id"] == str(student.pk)]
    assert next_placement["section"] == "B"
    assert (next_placement["program_code"], next_placement["semester"]) == ("CT", 3)


def test_module_assignment_is_term_scoped_and_supports_multiple_modules_per_lecturer() -> None:
    lecturer, _, period = assigned_offering()
    admin = client_for(User.Role.ADMIN)
    replacement = User.objects.create_user(username="year-lecturer", role=User.Role.LECTURER)
    second = client_for(User.Role.LECTURER)
    module = submit(
        admin,
        "modules",
        code="SYN-CS-03",
        title="CS systems",
        semester=3,
    )
    url = f"/api/v1/academic-periods/{period['academic_period_id']}/module-assignments/"
    payload = {"module_id": module["id"], "lecturer_id": str(replacement.pk), "program_code": "CS"}
    assert second.get(url).status_code == 403
    changed = admin.post(url, payload, format="json")
    assert changed.status_code == 200
    validate_response("/academic-periods/{id}/module-assignments/", changed.json(), "post")
    offering = ModuleOffering.objects.get(
        academic_period_id=period["academic_period_id"], module_id=module["id"]
    )
    assignment = TeachingAssignment.objects.get(module_offering=offering)
    assert assignment.lecturer_id == replacement.pk
    results = admin.get(url, {"semester": 3, "search": "systems"})
    assert results.status_code == 200
    validate_response("/academic-periods/{id}/module-assignments/", results.json())
    assert results.json()["results"][0]["semester"] == 3
    assert results.json()["results"][0]["lecturer_id"] == str(replacement.pk)
    second_module = submit(admin, "modules", code="SYN-CS-04", title="Second systems", semester=3)
    second_assignment = admin.post(
        url,
        {
            "module_id": second_module["id"],
            "lecturer_id": str(replacement.pk),
            "program_code": "CS",
        },
        format="json",
    )
    assert second_assignment.status_code == 200
    other_period = submit(
        admin,
        "academic-periods",
        academic_year_id=period["academic_year_id"],
        term=2,
        starts_at="2027-07-01T00:00:00Z",
        ends_at="2027-12-31T00:00:00Z",
    )
    other_url = f"/api/v1/academic-periods/{other_period['id']}/module-assignments/"
    next_lecturer = User.objects.create_user(username="next-term-lecturer", role=User.Role.LECTURER)
    other_assignment = admin.post(
        other_url,
        {"module_id": module["id"], "lecturer_id": str(next_lecturer.pk), "program_code": "CS"},
        format="json",
    )
    assert other_assignment.status_code == 200
    other_rows = admin.get(other_url, {"search": "CS systems"}).json()["results"]
    assert other_rows[0]["lecturer_id"] == str(next_lecturer.pk)
    assert admin.get(url, {"search": "CS systems"}).json()["results"][0]["lecturer_id"] == str(
        replacement.pk
    )
    assert lecturer.get("/api/v1/module-offerings/").status_code == 200


def test_student_affairs_module_report_is_available_and_lecturer_scope_is_preserved() -> None:
    lecturer, offering, _ = assigned_offering()
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    report_path = f"/api/v1/analytics/module-offerings/{offering['id']}/"
    response = affairs.get(report_path)
    assert response.status_code == 200
    validate_response("/analytics/module-offerings/{id}/", response.json())
    other_lecturer = APIClient()
    other_lecturer.force_authenticate(
        User.objects.create_user(username="unassigned-lecturer", role=User.Role.LECTURER)
    )
    assert other_lecturer.get(report_path).status_code == 404
    assert lecturer.get(report_path).status_code == 200


def test_term_assignment_rosters_existing_students_and_period_report_filters() -> None:
    _, _, period = assigned_offering()
    admin = client_for(User.Role.ADMIN)
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    student = User.objects.create_user(username="term-roster-student", role=User.Role.STUDENT)
    placement = submit(
        affairs,
        "semester-enrollments",
        student_id=str(student.pk),
        academic_period_id=period["academic_period_id"],
        semester=1,
        program_code="CST",
        roll_number="SYN-09",
    )
    module = submit(admin, "modules", code="SYN-NEW", title="New module", semester=1)
    lecturer = User.objects.get(username=User.Role.LECTURER)
    path = f"/api/v1/academic-periods/{period['academic_period_id']}/module-assignments/"
    payload = {"module_id": module["id"], "lecturer_id": str(lecturer.pk)}
    first = admin.post(path, payload, format="json")
    assert first.status_code == 200
    second = admin.post(path, payload, format="json")
    assert second.status_code == 200
    assert not second.json()["created"]
    assert first.json()["assignment_id"] == second.json()["assignment_id"]
    new_offering = ModuleOffering.objects.get(pk=first.json()["module_offering_id"])
    assert list(new_offering.roster.values_list("semester_enrollment_id", flat=True)) == [
        student.semesterenrollment_set.get(pk=placement["id"]).pk
    ]
    assert (
        admin.patch(f"/api/v1/modules/{module['id']}/", {"semester": 2}, format="json").status_code
        == 409
    )
    report_path = f"/api/v1/analytics/academic-periods/{period['academic_period_id']}/"
    report = affairs.get(report_path, {"page_size": 1})
    validate_response("/analytics/academic-periods/{id}/", report.json())
    assert report.json()["count"] == report.json()["offering_count"] == 2
    assert report.json()["assigned_offering_count"] == 2
    assert report.json()["enrolled_student_count"] == 1
    assert report.json()["next"] is not None
    another_period = submit(
        admin,
        "academic-periods",
        academic_year_id=period["academic_year_id"],
        term=2,
        starts_at="2027-07-01T00:00:00Z",
        ends_at="2027-12-31T00:00:00Z",
    )
    empty = affairs.get(f"/api/v1/analytics/academic-periods/{another_period['id']}/")
    assert empty.status_code == 200
    validate_response("/analytics/academic-periods/{id}/", empty.json())
    assert empty.json()["count"] == empty.json()["enrolled_student_count"] == 0
    assert empty.json()["results"] == []
    filtered = affairs.get(report_path, {"search": "SYN-NEW"}).json()
    assert filtered["count"] == 1 and filtered["offering_count"] == 2
    assert filtered["results"][0]["analytics"]["scope_id"] == str(new_offering.pk)
    assert filtered["results"][0]["analytics"]["mean"] is None
    for role in (User.Role.ADMIN, User.Role.LECTURER, User.Role.STUDENT):
        assert client_for(role).get(report_path).status_code == 403
    assert APIClient().get(report_path).status_code == 401
    assert affairs.get(report_path, {"search": "x" * 151}).status_code == 400
    assert (
        admin.get(
            f"/api/v1/academic-years/{period['academic_year_id']}/module-lecturers/"
        ).status_code
        == 404
    )
