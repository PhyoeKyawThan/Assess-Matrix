"""Two explicit term imports, corrections and synthetic batch-scale checks."""

from io import BytesIO
from xml.etree import ElementTree
from zipfile import ZipFile

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from academics.models import AcademicImport, AcademicPeriod, AcademicYear
from academics.test_catalog import client_for
from academics.workbooks.schema import CALENDAR, SHEETS, TEMPLATE
from accounts.models import User
from curriculum.models import Module
from enrollments.models import (
    ProgramEnrollment,
    ProgressionDecision,
    SemesterEnrollment,
    TermPlacementReview,
)
from results.models import ResultSheet
from teaching.models import ModuleEnrollment, ModuleOffering, TeachingAssignment

from .test_import_api import upload
from .test_workbook import fixture_file, sample

pytestmark = pytest.mark.django_db


def populated_template() -> bytes:
    """Fill the actual download's first input cells while retaining its Excel formatting."""
    stream = BytesIO()
    fixture = sample()
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    sheets = {f"xl/worksheets/sheet{i}.xml": name for i, name in enumerate(SHEETS, 1)}
    with ZipFile(TEMPLATE) as source, ZipFile(stream, "w") as target:
        for part in source.infolist():
            body = source.read(part)
            if part.filename in sheets:
                root = ElementTree.fromstring(body)
                for row, values in enumerate(fixture[sheets[part.filename]], 7):
                    for col, value in enumerate(values, 66):
                        cell = root.find(f".//{ns}c[@r='{chr(col)}{row}']")
                        assert cell is not None
                        if isinstance(value, int):
                            cell.set("t", "n")
                            ElementTree.SubElement(cell, ns + "v").text = str(value)
                        elif value:
                            cell.set("t", "inlineStr")
                            ElementTree.SubElement(
                                ElementTree.SubElement(cell, ns + "is"), ns + "t"
                            ).text = value
                body = ElementTree.tostring(root, encoding="utf-8")
            target.writestr(part, body)
    return stream.getvalue()


def apply(client: APIClient, content: bytes, term: int) -> None:
    preview = upload(client, content, term=term)
    assert not preview["issues"], preview["issues"]
    assert (
        upload(client, content, term=term, token=preview["preview_token"])["summary"]
        == preview["summary"]
    )


def test_real_template_full_year_no_automatic_progression_or_history_changes() -> None:
    client = client_for(User.Role.ADMIN)
    content = populated_template()
    apply(client, content, 1)
    assert AcademicPeriod.objects.get().term == 1
    assert ModuleOffering.objects.get().module.code == "CS-1"
    original = SemesterEnrollment.objects.get()
    ResultSheet.objects.create(module_offering=ModuleOffering.objects.get(), status="LOCKED")
    apply(client, content, 2)
    original.refresh_from_db()
    assert original.roll_number == "001" and original.semester == 1
    assert AcademicYear.objects.count() == 1 and AcademicPeriod.objects.count() == 2
    assert User.objects.filter(role="STUDENT").count() == 1
    assert ProgramEnrollment.objects.count() == 1
    assert SemesterEnrollment.objects.get(academic_period__term=2).roll_number == "014"
    assert ModuleEnrollment.objects.count() == 2 and TeachingAssignment.objects.count() == 2
    assert not ModuleEnrollment.objects.filter(
        module_offering__academic_period__term=2, semester_enrollment=original
    ).exists()
    assert not ProgressionDecision.objects.exists() and not TermPlacementReview.objects.exists()
    assert ResultSheet.objects.get().status == "LOCKED"
    assert AcademicImport.objects.count() == 2


def test_partial_update_roll_name_and_assignment_never_deletes_other_records() -> None:
    client = client_for(User.Role.ADMIN)
    data = sample()
    data["Students"].append(["S002", "Another student", ""])
    data["T1 Enrollments"].append(["S002", "CST", 1, "002"])
    apply(client, fixture_file(data), 1)
    data = sample()
    data["Students"][0][1] = "New name"
    data["T1 Enrollments"][0][3] = "003"
    data["Lecturers"] = [["L002", "New lecturer", ""]]
    data["T1 Assignments"] = [["CS-1", "L002", "CST", ""]]
    data["Modules"] = []
    apply(client, fixture_file(data), 1)
    assert User.objects.get(username="S001").get_full_name() == "New name"
    assert TeachingAssignment.objects.get().lecturer.username == "L002"
    assert sorted(SemesterEnrollment.objects.values_list("roll_number", flat=True)) == [
        "002",
        "003",
    ]
    assert ModuleEnrollment.objects.count() == 2 and Module.objects.count() == 2
    data["Students"][0][2] = "edited@example.test"
    assert upload(client, fixture_file(data))["issues"][0]["field"] == "email"


def test_incomplete_future_term_and_invalid_placement_changes() -> None:
    client = client_for(User.Role.ADMIN)
    data = sample()
    data[CALENDAR][0][5:] = ["", ""]
    apply(client, fixture_file(data), 1)
    result = upload(client, fixture_file(data), term=2)
    assert result["issues"] and not result["preview_token"]
    data["T1 Enrollments"][0][2] = 2
    result = upload(client, fixture_file(data))
    assert result["issues"][0]["field"] == "student_id" and not result["preview_token"]
    data[CALENDAR][0][4] = "2027-03-22"
    assert upload(client, fixture_file(data))["issues"][0]["field"] == "t1_starts_at"
    assert AcademicPeriod.objects.count() == 1


def test_bulk_import_has_bounded_queries_and_distinct_program_rosters() -> None:
    client = client_for(User.Role.ADMIN)
    data = sample()
    data["Students"] = [[f"S{i:04}", f"Synthetic {i}", ""] for i in range(500)]
    data["T1 Enrollments"] = [
        [r[0], "CS" if i % 2 else "CT", 3, f"{i:03}"] for i, r in enumerate(data["Students"])
    ]
    data["Modules"] = [[f"CS-{i}", f"Module {i}", 3] for i in range(1, 6)]
    data["T1 Assignments"] = [["CS-1", "L001", "CS", ""], ["CS-1", "L001", "CT", ""]]
    content = fixture_file(data)
    with CaptureQueriesContext(connection) as captured:
        apply(client, content, 1)
    assert len(captured) < 110
    assert SemesterEnrollment.objects.count() == 500 and ModuleEnrollment.objects.count() == 2500
    assert ModuleOffering.objects.count() == 10
    assert all(o.roster.count() == 250 for o in ModuleOffering.objects.all())
    plan = upload(client, content)
    assert not plan["issues"] and all(row["created"] == 0 for row in plan["summary"])


def test_invalid_last_row_blocks_entire_import() -> None:
    client = client_for(User.Role.ADMIN)
    data = sample()
    data["T1 Enrollments"].extend([["S999", "CS", 3, "007"], ["S998", "CS", 3, "008"]])
    result = upload(client, fixture_file(data))
    assert {issue["row"] for issue in result["issues"]} == {8, 9}
    assert result["preview_token"] is None
    assert not AcademicPeriod.objects.exists() and User.objects.count() == 1


def test_overlapping_year_cannot_make_current_term_ambiguous() -> None:
    client = client_for(User.Role.ADMIN)
    data = sample()
    apply(client, fixture_file(data), 1)
    data[CALENDAR][0][0] = "Another name"
    invalid = upload(client, fixture_file(data))
    assert invalid["issues"][0]["field"] == "academic_year"
    assert invalid["preview_token"] is None
    assert AcademicYear.objects.count() == 1
