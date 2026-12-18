import pytest
from django.core.management.base import CommandError

from curriculum.management.commands.import_ucsh_rosters import (
    parse_roster_rows,
    parse_timetable_rows,
)


def test_timetable_rows_use_first_sheet_titles_and_semester_only_modules() -> None:
    rows = [
        ["2026-2027 (Semester - III)", ""],
        ["Timetable For Second Year", ""],
        [" CST - 2124 - ", "Software Engineering"],
        ["CST-2124-", "Introduction to Software Engineering"],
        ["CS-3124-", "Software Quality Assurance and Testing"],
    ]

    assert parse_timetable_rows(rows) == {
        "CST-2124": ("Introduction to Software Engineering", 3),
        "CS-3124": ("Software Quality Assurance and Testing", 3),
    }


def test_timetable_rejects_one_module_assigned_to_multiple_semesters() -> None:
    with pytest.raises(CommandError, match="more than one semester"):
        parse_timetable_rows(
            [
                ["Semester - III", ""], ["CS-3124-", "A"],
                ["Semester - V", ""], ["CS-3124-", "A"],
            ]
        )


def test_roster_rows_make_stable_usernames_without_printing_student_data() -> None:
    rows = [
        ["", "", "", ""],
        ["No.", "ခုံအမှတ်", "", "အမည်"],
        [1.0, "2CS", 1.0, "စမ်းသပ်ကျောင်းသား"],
        [2.0, "2CS", 2.0, "စမ်းသပ်ကျောင်းသားနှစ်"],
        [3.0, "2CS", "", ""],
    ]

    students = parse_roster_rows(rows, "2CS")
    assert [(row.username, row.program_code, row.semester) for row in students] == [
        ("2CS-001", "CS", 3), ("2CS-002", "CS", 3)
    ]


def test_roster_parser_rejects_unknown_cohort_names() -> None:
    with pytest.raises(CommandError, match="Unsupported roster folder"):
        parse_roster_rows([], "1CST")
