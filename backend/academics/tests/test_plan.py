import pytest

from academics.models import AcademicPeriod, AcademicYear
from academics.workbooks.plan import build_plan
from academics.workbooks.reader import read_workbook
from accounts.models import User
from assessments.models import AssessmentPlan
from curriculum.models import Module
from enrollments.services import place_student
from results.models import ResultSheet
from teaching.models import ModuleEnrollment, ModuleOffering, TeachingAssignment

from .test_workbook import fixture_file, sample

pytestmark = pytest.mark.django_db


def test_dry_plan_is_deterministic_and_scoped_to_term() -> None:
    content = fixture_file(sample())
    plan = build_plan(read_workbook(content, 1))
    assert not plan.book.issues
    assert plan.fingerprint() == build_plan(read_workbook(content, 1)).fingerprint()
    assert not User.objects.exists() and not AcademicYear.objects.exists()
    assert not Module.objects.exists() and not ModuleEnrollment.objects.exists()
    assert plan.counts["students"] == {"created": 1, "updated": 0, "skipped": 0}
    assert len(plan.additions[ModuleOffering]) == 1
    assert plan.additions[ModuleOffering][0].module.code == "CS-1"
    assert all(not user.has_usable_password() for user in plan.additions[User])


def test_missing_references_and_unusable_accounts() -> None:
    data = sample()
    data["Students"] = []
    data["Lecturers"] = []
    data["Modules"] = []
    User.objects.create(username="S001", role=User.Role.ADMIN)
    User.objects.create(username="L001", role=User.Role.LECTURER, is_active=False)
    plan = build_plan(read_workbook(fixture_file(data), 1))
    assert {issue["field"] for issue in plan.book.issues} == {
        "student_id",
        "lecturer_id",
        "module_code",
        "semester",
    }


def existing_setup() -> ModuleOffering:
    source = read_workbook(fixture_file(sample()), 1)
    year = AcademicYear.objects.create(
        name=source.year, starts_on=source.first, ends_on=source.last
    )
    term = AcademicPeriod.objects.create(
        academic_year=year, term=1, starts_at=source.start, ends_at=source.end
    )
    student = User.objects.create(username="S001", role=User.Role.STUDENT, first_name="မေမေ")
    instructor = User.objects.create(
        username="L001",
        role=User.Role.LECTURER,
        first_name="Synthetic lecturer",
        email="l1@example.test",
    )
    Module.objects.create(code="CS-1", title="First module", semester=1, program_codes=["CST"])
    Module.objects.create(code="CS-2", title="Second module", semester=2, program_codes=["CST"])
    ModuleOffering.objects.create(
        academic_period=term, module=Module.objects.get(code="CS-1"), program_code="CST"
    )
    place_student(
        student=student, academic_period=term, program_code="CST", semester=1, roll_number="001"
    )
    offering = ModuleOffering.objects.get()
    TeachingAssignment.objects.create(module_offering=offering, lecturer=instructor)
    return offering


def test_repeat_skips_and_corrections_show_before_and_after() -> None:
    existing_setup()
    data = sample()
    plan = build_plan(read_workbook(fixture_file(data), 1))
    assert not plan.book.issues and not plan.additions and not plan.updates
    assert plan.counts["rosters"]["skipped"] == 1
    data["Students"][0][1] = "Edited"
    data["T1 Enrollments"][0][3] = "002"
    data["Lecturers"].append(["L002", "Second", ""])
    data["T1 Assignments"][0][1] = "L002"
    plan = build_plan(read_workbook(fixture_file(data), 1))
    assert not plan.book.issues
    assert {(row["before"], row["after"]) for row in plan.changes} == {
        ("မေမေ", "Edited"),
        ("001", "002"),
        ("L001", "L002"),
    }
    assert User.objects.get(username="S001").first_name == "မေမေ"
    assert TeachingAssignment.objects.get().lecturer.username == "L001"


@pytest.mark.parametrize("status", ["SUBMITTED", "VERIFIED", "LOCKED"])
def test_protected_roster_and_assignments(status: str) -> None:
    offering = existing_setup()
    ResultSheet.objects.create(module_offering=offering, status=status)
    data = sample()
    data["T1 Enrollments"][0][3] = "002"
    data["Students"].append(["S002", "Another", ""])
    data["T1 Enrollments"].append(["S002", "CST", 1, "003"])
    data["Lecturers"].append(["L002", "Other", ""])
    data["T1 Assignments"][0][1] = "L002"
    plan = build_plan(read_workbook(fixture_file(data), 1))
    assert {issue["field"] for issue in plan.book.issues} == {
        "roll_number",
        "semester",
        "lecturer_id",
    }


def test_new_module_gets_existing_roster_but_plans_protect_lecturers() -> None:
    offering = existing_setup()
    AssessmentPlan.objects.create(module_offering=offering, allocated_mark=10)
    data = sample()
    data["Modules"].append(["CS-3", "Third module", 1, "CST"])
    data["T1 Enrollments"] = []
    data["Lecturers"].append(["L002", "Other", ""])
    data["T1 Assignments"][0][1] = "L002"
    plan = build_plan(read_workbook(fixture_file(data), 1))
    assert plan.book.issues[0]["field"] == "lecturer_id"
    assert plan.counts["rosters"]["created"] == 1
    assert plan.additions[ModuleEnrollment][0].module_offering.module.code == "CS-3"
