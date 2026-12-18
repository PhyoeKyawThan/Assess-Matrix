"""Import UCSH timetable modules and roll-call student accounts.

The workbooks are read at runtime; no source roster data is stored in code or fixtures.
Run without --commit for a redacted dry-run summary.
"""

from __future__ import annotations

import os
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from python_calamine import CalamineWorkbook

from academics.models import AcademicPeriod
from accounts.models import User
from curriculum.models import Module
from enrollments.models import SemesterEnrollment
from enrollments.services import place_student
from teaching.services import sync_module_to_current_period

SEMESTERS = {
    "I": 1,
    "II": 2,
    "III": 3,
    "IV": 4,
    "V": 5,
    "VI": 6,
    "VII": 7,
    "VIII": 8,
    "IX": 9,
    "X": 10,
}
YEAR_SEMESTERS = {2: 3, 3: 5, 4: 7, 5: 9}
CODE_RE = re.compile(r"^[A-Z]{1,4}\s*-\s*\d{4}[A-Z]?(?:\s*-)?$", re.IGNORECASE)
SEMESTER_RE = re.compile(r"Semester\s*-\s*(VIII|VII|VI|IV|III|II|IX|V|X|I)\b", re.IGNORECASE)
COHORT_RE = re.compile(r"^(2|3|4|5)(CS|CT)$", re.IGNORECASE)

# The first timetable worksheet repeats each course under cohort sections; these are
# the majority titles where the same code has spelling/title variants.
TITLE_OVERRIDES = {
    "CST-2124": "Introduction to Software Engineering",
    "CST-2135": "Computer Architecture & Organization",
    "CST-2126": "Database Management System",
}


@dataclass(frozen=True)
class StudentRow:
    username: str
    name: str
    program_code: str
    semester: int


def normalize_code(value: str) -> str:
    return re.sub(r"\s+", "", value).rstrip("-").upper()


def parse_timetable_rows(rows: list[list[Any]]) -> dict[str, tuple[str, int]]:
    """Return module code -> (canonical title, semester) from a timetable worksheet."""
    semester: int | None = None
    titles: dict[tuple[str, int], Counter[str]] = {}
    for row in rows:
        first = str(row[0] or "").strip() if row else ""
        match = SEMESTER_RE.search(first)
        if match:
            semester = SEMESTERS[match.group(1).upper()]
            continue
        title = " ".join(str(row[1] or "").split()) if len(row) > 1 else ""
        if semester is None or not title or not CODE_RE.fullmatch(first):
            continue
        code = normalize_code(first)
        titles.setdefault((code, semester), Counter())[title] += 1

    modules: dict[str, tuple[str, int]] = {}
    for (code, semester), counts in titles.items():
        selected = TITLE_OVERRIDES.get(code, counts.most_common(1)[0][0])
        previous = modules.get(code)
        if previous and previous[1] != semester:
            raise CommandError(f"The timetable places module {code} in more than one semester.")
        modules[code] = (selected, semester)
    if not modules:
        raise CommandError("No module rows were found in the first timetable worksheet.")
    return modules


def integer_cell(value: Any) -> int | None:
    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if isinstance(value, float) and value != number:
        return None
    if isinstance(value, str) and value.strip() != str(number):
        return None
    return number


def parse_roster_rows(rows: list[list[Any]], cohort: str) -> list[StudentRow]:
    match = COHORT_RE.fullmatch(cohort.upper())
    if not match:
        raise CommandError(f"Unsupported roster folder {cohort!r}; expected a 2CS–5CT cohort.")
    year, program = int(match.group(1)), match.group(2)
    semester = YEAR_SEMESTERS[year]
    header = next(
        (
            index
            for index, row in enumerate(rows)
            if len(row) > 3 and str(row[1] or "").strip() == "ခုံအမှတ်"
            and str(row[3] or "").strip() == "အမည်"
        ),
        None,
    )
    if header is None:
        return []

    students: list[StudentRow] = []
    seen: set[str] = set()
    for row in rows[header + 1 :]:
        if len(row) < 4:
            continue
        prefix = str(row[1] or "").strip().upper()
        seat = integer_cell(row[2])
        name = str(row[3] or "").strip()
        if prefix != cohort.upper() or seat is None or seat < 1 or not name:
            continue
        username = f"{prefix}-{seat:03d}"
        if username in seen:
            continue
        seen.add(username)
        students.append(
            StudentRow(username=username, name=name, program_code=program, semester=semester)
        )
    return students


def read_module_rows(path: Path) -> dict[str, tuple[str, int]]:
    if not path.is_file():
        raise CommandError(f"Timetable workbook not found: {path}")
    workbook = CalamineWorkbook.from_path(str(path))
    rows = workbook.get_sheet_by_name(workbook.sheet_names[0]).to_python(skip_empty_area=False)
    return parse_timetable_rows(rows)


def read_student_rows(root: Path) -> list[StudentRow]:
    if not root.is_dir():
        raise CommandError(f"Roll-call directory not found: {root}")
    students: list[StudentRow] = []
    for cohort_dir in sorted(root.iterdir()):
        if not cohort_dir.is_dir() or not COHORT_RE.fullmatch(cohort_dir.name.upper()):
            continue
        workbooks = sorted(path for path in cohort_dir.glob("All*.xlsx") if path.is_file())
        if not workbooks:
            raise CommandError(f"No All*.xlsx roll-call workbook found for {cohort_dir.name}.")
        for path in workbooks:
            workbook = CalamineWorkbook.from_path(str(path))
            for sheet_name in workbook.sheet_names:
                rows = workbook.get_sheet_by_name(sheet_name).to_python(skip_empty_area=False)
                students.extend(parse_roster_rows(rows, cohort_dir.name))
    usernames = [student.username for student in students]
    if len(usernames) != len(set(usernames)):
        duplicates = [name for name, count in Counter(usernames).items() if count > 1]
        raise CommandError(f"Duplicate roll numbers across roster sheets: {len(duplicates)}.")
    if not students:
        raise CommandError("No students were found in All*.xlsx roll-call workbooks.")
    return students


class Command(BaseCommand):
    help = "Seed modules from the UCSH timetable and student accounts from All roll-call workbooks."

    def add_arguments(self, parser) -> None:
        repo_root = settings.BASE_DIR.parent
        parser.add_argument(
            "--timetable", type=Path, default=repo_root / "docs/requirements/Time Table.xls"
        )
        parser.add_argument(
            "--roster-root",
            type=Path,
            default=repo_root / "docs/requirements/Roll Call  2026-2027 First  Term Roll Call",
        )
        parser.add_argument("--academic-period-id", type=UUID)
        parser.add_argument(
            "--commit", action="store_true", help="Write changes; omit for a read-only dry run."
        )

    def handle(self, *args, **options) -> None:
        modules = read_module_rows(options["timetable"])
        students = read_student_rows(options["roster_root"])
        period_id = options["academic_period_id"]
        period = None
        if period_id:
            try:
                period = AcademicPeriod.objects.get(pk=period_id)
            except AcademicPeriod.DoesNotExist as exc:
                raise CommandError("The selected academic period does not exist.") from exc
            missing_semesters = sorted({row.semester for row in students} - set(
                Module.objects.filter(semester__in={row.semester for row in students})
                .values_list("semester", flat=True)
            ) - {semester for _, semester in modules.values()})
            if missing_semesters:
                raise CommandError(
                    f"No timetable modules exist for semesters: {missing_semesters}."
                )

        new_modules = 0
        for code, (title, semester) in modules.items():
            existing = Module.objects.filter(code=code).first()
            if existing and (existing.title != title or existing.semester != semester):
                raise CommandError(f"Existing module {code} conflicts with timetable data.")
            new_modules += int(existing is None)

        new_students = 0
        new_placements = 0
        for student in students:
            existing = User.objects.filter(username=student.username).first()
            if existing and existing.role != User.Role.STUDENT:
                raise CommandError("A roll-number username belongs to a non-student account.")
            new_students += int(existing is None)
            if period:
                placement = SemesterEnrollment.objects.filter(
                    student=existing, academic_period=period
                ).first() if existing else None
                if placement and (
                    placement.semester != student.semester
                    or placement.program_code != student.program_code
                    or placement.roll_number != student.username
                ):
                    raise CommandError("An existing student placement conflicts with the roster.")
                new_placements += int(placement is None)

        mode = "COMMIT" if options["commit"] else "DRY RUN"
        self.stdout.write(
            f"{mode}: {len(modules)} modules ({new_modules} new), "
            f"{len(students)} students ({new_students} new accounts)"
            + (
                f", {new_placements} new semester placements in the selected period."
                if period
                else "."
            )
        )
        if not options["commit"]:
            self.stdout.write("No database changes made. Add --commit to apply the import.")
            return

        password = os.environ.get("ASSESS_MATRIX_SEED_PASSWORD", "P@ssw0rd")
        if not password:
            raise CommandError("ASSESS_MATRIX_SEED_PASSWORD must not be empty.")
        with transaction.atomic():
            for code, (title, semester) in modules.items():
                module, created = Module.objects.get_or_create(
                    code=code, defaults={"title": title, "semester": semester}
                )
                if created:
                    sync_module_to_current_period(module)
            account_by_username: dict[str, User] = {}
            for row in students:
                account = User.objects.filter(username=row.username).first()
                if account is None:
                    account = User(
                        username=row.username,
                        email="",
                        role=User.Role.STUDENT,
                        first_name=row.name,
                    )
                    account.set_password(password)
                    account.save(force_insert=True)
                account_by_username[row.username] = account
            if period:
                for row in students:
                    if not SemesterEnrollment.objects.filter(
                        student=account_by_username[row.username], academic_period=period
                    ).exists():
                        place_student(
                            student=account_by_username[row.username],
                            academic_period=period,
                            program_code=row.program_code,
                            semester=row.semester,
                            roll_number=row.username,
                        )
        self.stdout.write(self.style.SUCCESS("UCSH timetable and roll-call import completed."))
