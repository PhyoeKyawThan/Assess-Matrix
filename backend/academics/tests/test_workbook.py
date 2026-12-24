from datetime import datetime
from io import BytesIO
from typing import Any

import pytest
import xlsxwriter
from rest_framework.exceptions import ValidationError

from academics.workbooks.reader import read_workbook
from academics.workbooks.schema import CALENDAR, SHEETS, TEMPLATE


def sample() -> dict[str, list[list[Any]]]:
    return {
        CALENDAR: [
            [
                "2026–27",
                "2026-12-01",
                "2027-10-31",
                "2026-12-01 08:00",
                "2027-04-01 00:00",
                "2027-05-01 08:00",
                "2027-11-01 00:00",
            ]
        ],
        "Students": [["S001", "မေမေ", ""]],
        "Lecturers": [["L001", "Synthetic lecturer", "l1@example.test"]],
        "Modules": [["CS-1", "First module", 1, "CST"], ["CS-2", "Second module", 2, "CST"]],
        "T1 Enrollments": [["S001", "CST", 1, "001"]],
        "T2 Enrollments": [["S001", "CST", 2, "014"]],
        "T1 Assignments": [["CS-1", "L001", "CST", ""]],
        "T2 Assignments": [["CS-2", "L001", "CST", ""]],
    }


def fixture_file(data: dict[str, list[list[Any]]]) -> bytes:
    stream = BytesIO()
    with xlsxwriter.Workbook(stream, {"in_memory": True}) as book:
        fmt = book.add_format({"num_format": "yyyy-mm-dd hh:mm"})
        for title, values in data.items():
            sheet = book.add_worksheet(title)
            sheet.write_row(5, 1, SHEETS[title])
            for i, cells in enumerate(values, 6):
                for j, value in enumerate(cells, 1):
                    if isinstance(value, datetime):
                        sheet.write_datetime(i, j, value, fmt)
                    else:
                        sheet.write(i, j, value)
    return stream.getvalue()


def test_shipped_template_matches_schema() -> None:
    result = read_workbook(TEMPLATE.read_bytes(), 1)
    assert [issue["field"] for issue in result.issues] == ["academic_year"]


def test_date_cells_text_ids_myanmar_names_and_term_selection() -> None:
    data = sample()
    data[CALENDAR][0][3] = datetime(2026, 12, 1, 8)
    data["T2 Enrollments"][0][2] = 11
    first = read_workbook(fixture_file(data), 1)
    assert not first.issues
    assert first.rows["Students"][0]["full_name"] == "မေမေ"
    assert first.enrollments[0]["roll_number"] == "001"
    assert first.start.isoformat() == "2026-12-01T08:00:00+06:30"
    assert "T2 Assignments" not in first.rows
    second = read_workbook(fixture_file(data), 2)
    assert second.issues[0]["field"] == "semester"


def test_global_login_cohort_and_assignment_uniqueness() -> None:
    data = sample()
    data["Lecturers"].append(["s001", "Duplicate", ""])
    data["T1 Enrollments"].extend([["S002", "CST", 1, "001"], ["S001", "CS", 2, "003"]])
    data["T1 Assignments"].append(["CS-1", "L002", "CST", ""])
    data[CALENDAR][0][5] = "2027-03-31"
    issues = read_workbook(fixture_file(data), 1).issues
    assert {(issue["row"], issue["field"]) for issue in issues} == {
        (8, "lecturer_id"),
        (8, "roll_number"),
        (9, "student_id"),
        (9, "program_code"),
        (7, "t2_starts_at"),
    }


def test_invalid_package_missing_sheet_and_formulas() -> None:
    data = sample()
    data["Modules"][0][1] = "=3+4"
    with pytest.raises(ValidationError, match="formulas"):
        read_workbook(fixture_file(data), 1)
    del data["Modules"]
    with pytest.raises(ValidationError, match="eight"):
        read_workbook(fixture_file(data), 1)
    with pytest.raises(ValidationError, match="Cannot read"):
        read_workbook(b"not an Excel workbook", 1)


def test_excel_email_links_and_row_limit() -> None:
    data = sample()
    data["Lecturers"][0][2] = "mailto:l1@example.test"
    parsed = read_workbook(fixture_file(data), 1)
    assert not parsed.issues
    assert parsed.rows["Lecturers"][0]["email"] == "l1@example.test"
    data["Students"] = [[]] * 2000 + [["S001", "One beyond limit", ""]]
    with pytest.raises(ValidationError, match="2,000"):
        read_workbook(fixture_file(data), 1)
    data["Students"] = [["S001", "https://example.test/", ""]]
    with pytest.raises(ValidationError, match="external links"):
        read_workbook(fixture_file(data), 1)


def test_name_lookups_are_display_only(monkeypatch: pytest.MonkeyPatch) -> None:
    data = sample()
    expected = read_workbook(fixture_file(data), 1)
    sheet = "T1 Enrollments"
    original = SHEETS[sheet]
    monkeypatch.setitem(SHEETS, sheet, ("student_id", "student_name", *original[1:]))
    row = data[sheet][0]
    row.insert(1, '=IF(B7="","",IFERROR(VLOOKUP(B7,Students!$B$7:$C$1000,2,FALSE),"Check ID"))')

    def read():
        content = fixture_file(data)
        with monkeypatch.context() as ctx:
            ctx.setitem(SHEETS, sheet, original)
            return read_workbook(content, 1)

    assert read().rows == expected.rows
    for bad in ("=1+1", row[1].replace("Students", "Lecturers"), row[1].replace("B7", "B8")):
        with pytest.raises(ValidationError, match="formulas"):
            row[1] = bad
            read()
