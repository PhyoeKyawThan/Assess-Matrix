import pytest
from rest_framework.test import APIClient

from academics.test_catalog import client_for, submit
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
