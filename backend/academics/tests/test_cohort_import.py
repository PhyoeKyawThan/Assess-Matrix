from pathlib import Path
from typing import Any

import pytest
import xlsxwriter
from django.core.management.base import CommandError

from academics.models import AcademicPeriod
from academics.test_catalog import client_for, submit, validate_response
from academics.workbooks.schema import SHEETS
from accounts.models import User
from assessments.models import AssessmentPlan
from curriculum.management.commands.import_ucsh_rosters import (
    read_student_rows,
    split_lecturers,
    worksheet_section,
)
from enrollments.models import SemesterEnrollment
from results.models import ResultSheet
from teaching.models import ModuleEnrollment, ModuleOffering

from .test_import_api import upload
from .test_workbook import fixture_file, sample
from .test_workbook_year import apply

pytestmark = pytest.mark.django_db


def groups() -> dict[str, list[list[Any]]]:
    data = sample()
    data["Students"] = [[f"S{i}", f"Student {i}", ""] for i in range(1, 4)]
    data["Lecturers"] = [["L1", "Teacher One", ""], ["L2", "Teacher Two", ""]]
    data["Modules"] = [["M1", "First", 3, "CS,CT"], ["M2", "Second", 3, "CS,CT"]]
    data["T1 Enrollments"] = [
        ["S1", "CS", 3, "001", " a "],
        ["S2", "CS", 3, "002", "B"],
        ["S3", "CT", 3, "001", ""],
    ]
    data["T1 Assignments"] = [
        ["M1", "L1", "CS", "A"],
        ["M1", "L2", "CS", "b"],
        ["M1", "L1", "CT", ""],
    ]
    return data


def test_cohort_identity_retry_move_and_independent_freeze() -> None:
    client = client_for(User.Role.ADMIN)
    data = groups()
    apply(client, fixture_file(data), 1)
    assert ModuleOffering.objects.count() == 6
    assert ModuleEnrollment.objects.count() == 6
    assert all(
        (r.module_offering.program_code, r.module_offering.section)
        == (r.semester_enrollment.program_code, r.semester_enrollment.section)
        for r in ModuleEnrollment.objects.all()
    )
    assert all(
        not r["created"] and not r["updated"] for r in upload(client, fixture_file(data))["summary"]
    )
    ct = ModuleOffering.objects.get(program_code="CT", module__code="M1")
    ResultSheet.objects.create(module_offering=ct, status="LOCKED")
    data["T1 Enrollments"][0][-1] = "B"
    data["T1 Enrollments"][0][3] = "005"
    apply(client, fixture_file(data), 1)
    placement = SemesterEnrollment.objects.get(student__username="S1")
    assert (placement.section, placement.roll_number) == ("B", "005")
    assert placement.moduleenrollment_set.filter(module_offering__section="B").count() == 2
    assert ModuleEnrollment.objects.count() == 6
    url = f"/api/v1/semester-enrollments/{placement.pk}/"
    assert (
        client.patch(url, {"expected_section": "A", "section": "C"}, format="json").status_code
        == 409
    )
    for module in ("M1", "M2"):
        ModuleOffering.objects.create(
            academic_period=placement.academic_period,
            module=ModuleOffering.objects.filter(module__code=module).first().module,
            program_code="CS",
            section="C",
        )
    move = client.patch(url, {"expected_section": "B", "section": "c"}, format="json")
    assert move.status_code == 200, move.json()
    validate_response("/semester-enrollments/{id}/", move.json(), "patch")
    assert placement.moduleenrollment_set.filter(module_offering__section="C").count() == 2
    AssessmentPlan.objects.create(
        module_offering=placement.moduleenrollment_set.first().module_offering, allocated_mark=20
    )
    assert (
        client.patch(url, {"expected_section": "C", "section": "B"}, format="json").status_code
        == 409
    )
    assert upload(client, fixture_file(data))["preview_token"] is None
    assert not ModuleOffering.objects.filter(section="D").exists()


def test_bad_section_and_mixed_cohorts_do_not_write() -> None:
    client = client_for(User.Role.ADMIN)
    for section in ("", "A/B", "x" * 13):
        data = groups()
        data["T1 Enrollments"][0][-1] = section
        result = upload(client, fixture_file(data))
        assert result["issues"] and not result["preview_token"]
    data = groups()
    data["T1 Assignments"].append(["M1", "L2", "CS", "b"])
    assert upload(client, fixture_file(data))["issues"][0]["field"] == "module_code"
    assert not SemesterEnrollment.objects.exists()


def test_old_module_layout_requires_current_template(monkeypatch: pytest.MonkeyPatch) -> None:
    client = client_for(User.Role.ADMIN)
    data = groups()
    with monkeypatch.context() as ctx:
        ctx.setitem(SHEETS, "Modules", ("module_code", "title", "semester"))
        old = fixture_file(data)
    response = upload(client, old, status=400)
    assert "preview_token" not in response
    assert "Modules needs the original headers" in str(response["fields"]["file"])


def test_source_membership_and_name_review() -> None:
    assert worksheet_section("2CS", "2CS (A)") == "A"
    assert worksheet_section("3CS", "Section B") == "B"
    assert worksheet_section("2CT", "All") == ""
    for name in ["All", "A / B"]:
        with pytest.raises(CommandError):
            worksheet_section("2CS", name)
    assert split_lecturers("One၊ Two။ Three, Four") == ["One", "Two", "Three", "Four"]


def test_a_swap_with_unchanged_roster_counts_invalidates_preview() -> None:
    client = client_for(User.Role.ADMIN)
    data = groups()
    apply(client, fixture_file(data), 1)
    proposal = groups()
    proposal["Modules"] = [["M3", "Extra", 3, "CS,CT"]]
    proposal["T1 Enrollments"] = []
    proposal["T1 Assignments"] = []
    file = fixture_file(proposal)
    preview = upload(client, file)
    assert preview["preview_token"]
    data["T1 Enrollments"][0][-1] = "B"
    data["T1 Enrollments"][1][-1] = "A"
    apply(client, fixture_file(data), 1)
    assert upload(client, file)["summary"] == preview["summary"]
    upload(client, file, token=preview["preview_token"], status=409)
    assert not ModuleOffering.objects.filter(module__code="M3").exists()


def test_link_limit_includes_students_on_every_matching_module(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("academics.workbooks.plan.MAX_ROSTER_ROWS", 5)
    client = client_for(User.Role.ADMIN)
    response = upload(client, fixture_file(groups()))
    assert response["preview_token"] is None
    assert "50,000" in str(response["issues"])
    assert not ModuleOffering.objects.exists()


def test_aggregate_roll_call_requires_one_matching_section_per_student(tmp_path: Path) -> None:
    cohort = tmp_path / "2CS"
    cohort.mkdir()

    def write(second: list[int]) -> None:
        with xlsxwriter.Workbook(cohort / "All students.xlsx") as workbook:
            for title, seats in [("All", [1, 2]), ("2CS (A)", [1]), ("Section B", second)]:
                sheet = workbook.add_worksheet(title)
                sheet.write_row(0, 0, ["No.", "ခုံအမှတ်", "", "အမည်"])
                for i, seat in enumerate(seats, 1):
                    sheet.write_row(i, 0, [i, "2CS", seat, f"Student {seat}"])

    for seats in [[], [1, 2], [3]]:
        write(seats)
        with pytest.raises(CommandError):
            read_student_rows(tmp_path)
    write([2])
    assert [(s.username, s.section) for s in read_student_rows(tmp_path)] == [
        ("2CS-001", "A"),
        ("2CS-002", "B"),
    ]


def test_progression_chooses_a_fresh_section_and_retries_only_that_placement() -> None:
    client = client_for(User.Role.ADMIN)
    staff = client_for(User.Role.STUDENT_AFFAIRS)
    data = groups()
    data["Modules"].append(["M4", "Next semester", 4, "CS"])
    data["T2 Enrollments"] = []
    data["T2 Assignments"] = []
    for term in (1, 2):
        apply(client, fixture_file(data), term)
    from curriculum.models import Module

    ModuleOffering.objects.create(
        academic_period=AcademicPeriod.objects.get(term=2),
        module=Module.objects.get(code="M4"),
        program_code="CS",
        section="B",
    )
    source = SemesterEnrollment.objects.get(student__username="S1")
    report = staff.get(
        f"/api/v1/analytics/academic-periods/{source.academic_period_id}/",
        {"program_code": "CS", "section": "A", "page_size": 1},
    ).json()
    validate_response("/analytics/academic-periods/{id}/", report)
    assert report["enrolled_student_count"] == 1
    assert report["count"] == report["offering_count"] == 2
    assert report["assigned_offering_count"] == 1
    decision = submit(
        staff,
        "progression-decisions",
        semester_enrollment_id=str(source.pk),
        eligible=True,
        reason="Synthetic review",
    )
    path = f"/api/v1/progression-decisions/{decision['id']}/apply/"
    payload = {
        "target_period_id": str(AcademicPeriod.objects.get(term=2).pk),
        "target_section": " b ",
        "roll_number": "004",
    }
    result = staff.post(path, payload, format="json")
    assert result.status_code == 200, result.json()
    validate_response("/progression-decisions/{id}/apply/", result.json(), "post")
    assert result.json()["section"] == "B"
    assert staff.post(path, payload, format="json").json() == result.json()
    payload["target_section"] = "A"
    assert staff.post(path, payload, format="json").status_code == 409
    source.refresh_from_db()
    assert source.section == "A"
    target = SemesterEnrollment.objects.get(academic_period__term=2)
    assert target.moduleenrollment_set.get().module_offering.section == "B"
