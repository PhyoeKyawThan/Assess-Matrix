"""Read dated, term-scoped rows from the versioned local workbook."""

import re
from dataclasses import dataclass, field
from datetime import date, datetime, time
from io import BytesIO
from typing import Any
from xml.parsers import expat
from zipfile import ZipFile

from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from python_calamine import CalamineWorkbook
from rest_framework.exceptions import ValidationError

from academics.serializers import YANGON, within_year
from accounts.models import User
from accounts.serializers import split_account_name
from curriculum.serializers import CODE
from enrollments.services import validate_program_semester
from teaching.cohorts import normalize_section

from .schema import CALENDAR, HEADER_ROW, MAX_BYTES, MAX_ROWS, SHEETS


@dataclass
class Row:
    sheet: str
    number: int
    values: dict[str, str]
    legacy: bool = False

    def __getitem__(self, key: str) -> str:
        return self.values[key]

    @property
    def semester(self) -> int:
        return int(self["semester"])


@dataclass
class Workbook:
    term: int
    year: str = ""
    first: date = date.min
    last: date = date.min
    start: datetime = datetime.min
    end: datetime = datetime.min
    rows: dict[str, list[Row]] = field(default_factory=dict)
    issues: list[dict[str, Any]] = field(default_factory=list)

    @property
    def enrollments(self) -> list[Row]:
        return self.rows[f"T{self.term} Enrollments"]

    @property
    def assignments(self) -> list[Row]:
        return self.rows[f"T{self.term} Assignments"]

    def error(self, row: Row, key: str, message: str) -> None:
        self.issues.append(
            {"sheet": row.sheet, "row": row.number, "field": key, "message": message}
        )


def invalid(message: str) -> ValidationError:
    return ValidationError({"file": message})


LOOKUPS = {
    "student_id": ("student_name", "Students"),
    "lecturer_id": ("lecturer_name", "Lecturers"),
    "module_code": ("module_title", "Modules"),
}
FORMULA_ERROR = "Replace Excel formulas and error cells with plain values."


def check_package(content: bytes) -> dict[str, set[tuple[str, str]]]:
    """Bound the ZIP and cell coordinates before Calamine allocates a rectangular range."""
    if len(content) > MAX_BYTES:
        raise invalid("Workbook must not exceed 5 MiB.")

    sheet_names: dict[str, str] = {}
    targets: dict[str, str] = {}
    formulas: dict[str, set[tuple[str, str]]] = {}
    address = ""
    formula: list[str] | None = None

    def characters(value: str) -> None:
        if formula is not None:
            formula.append(value)

    def end_element(name: str) -> None:
        nonlocal formula, address
        tag = name.split(":")[-1]
        if tag == "c":
            address = ""
        if tag != "f":
            return
        if not formula or not address:
            raise invalid(FORMULA_ERROR)
        row = address[1:]
        body = "".join(formula)
        formula = None
        lookup_sources = (
            ("C", "B", "Students", "$B$7:$C$1000"),
            ("E", "D", "Lecturers", "$B$7:$C$1000"),
            ("C", "B", "Modules", "$B$7:$C$1000"),
            ("B", "A", "Students", "$A$2:$B$1000"),
            ("D", "C", "Lecturers", "$A$2:$B$1000"),
            ("B", "A", "Modules", "$A$2:$B$1000"),
        )
        for target, source_col, master, lookup_range in lookup_sources:
            if address[0] != target:
                continue
            source = f"{source_col}{row}"
            expected = (
                f'IF({source}="","",IFERROR(VLOOKUP({source},'
                f'{master}!{lookup_range},2,FALSE),"Check ID"))'
            )
            if body == expected:
                formulas.setdefault(part, set()).add((address[0], master))
                return
        raise invalid(FORMULA_ERROR)

    def check_element(name: str, attrs: dict[str, str]) -> None:
        nonlocal formula, address
        tag = name.split(":")[-1]
        if formula is not None or (tag == "c" and attrs.get("t") == "e"):
            raise invalid(FORMULA_ERROR)
        if tag == "sheet" and part == "xl/workbook.xml":
            sheet_names[attrs["r:id"]] = attrs["name"]
        if tag == "Relationship" and part == "xl/_rels/workbook.xml.rels":
            target = attrs["Target"]
            targets[attrs["Id"]] = target.lstrip("/") if target.startswith("/") else "xl/" + target
        if tag == "f":
            if attrs or not address:
                raise invalid(FORMULA_ERROR)
            formula = []
        if tag == "c":
            address = attrs.get("r", "")
            match = re.fullmatch(r"[A-H]([1-9][0-9]{0,3})", attrs.get("r", ""))
            if not match or int(match[1]) > MAX_ROWS + HEADER_ROW:
                raise invalid("Use the template columns and at most 2,000 data rows per sheet.")
        # Excel often adds a mailto hyperlink when someone types an email address.
        # Only the cell value is read. We never follow hyperlinks.
        if (
            tag == "Relationship"
            and attrs.get("TargetMode") == "External"
            and not (
                attrs.get("Type", "").endswith("/hyperlink")
                and attrs.get("Target", "").lower().startswith("mailto:")
            )
        ):
            raise invalid("Remove external links from the workbook.")

    def reject_doctype(*args: Any) -> None:
        raise invalid("Unsupported Excel XML.")

    with ZipFile(BytesIO(content)) as archive:
        files = archive.infolist()
        if (
            len(files) > 200
            or sum(item.file_size for item in files) > 32 * 1024 * 1024
            or len(set(archive.namelist())) != len(files)
        ):
            raise invalid("Workbook expands beyond the allowed size or has duplicate entries.")
        if "xl/workbook.xml" not in archive.namelist():
            raise invalid("Use the academic setup .xlsx template.")
        for item in files:
            part = item.filename
            name = part.lower()
            if name.endswith(".bin") or name.startswith("xl/externallinks/"):
                raise invalid("Remove macros and external links from the workbook.")
            if name.endswith((".xml", ".rels")):
                parser = expat.ParserCreate()
                address = ""
                parser.StartElementHandler = check_element
                parser.EndElementHandler = end_element
                parser.CharacterDataHandler = characters
                parser.StartDoctypeDeclHandler = reject_doctype
                parser.Parse(archive.read(item), True)
    by_path = {targets[key]: title for key, title in sheet_names.items() if key in targets}
    if formulas.keys() - by_path.keys():
        raise invalid(FORMULA_ERROR)
    return {by_path[path]: refs for path, refs in formulas.items()}


def cell_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, datetime):
        return value.isoformat(" ")
    return str(value).strip()


def read_workbook(content: bytes, term: int) -> Workbook:
    source = Workbook(term)
    try:
        formulas = check_package(content)
        with CalamineWorkbook.from_filelike(BytesIO(content)) as excel:
            if sorted(excel.sheet_names) != sorted(SHEETS):
                raise invalid("Use the current eight-sheet academic setup template.")
            for sheet, columns in SHEETS.items():
                rows = excel.get_sheet_by_name(sheet).to_python(skip_empty_area=False)
                is_term = sheet.startswith(("T1 ", "T2 "))
                expanded = []
                positions = []
                for key in columns:
                    positions.append(len(expanded))
                    expanded.append(key)
                    if is_term and key in LOOKUPS:
                        expanded.append(LOOKUPS[key][0])
                new_expanded = expanded if is_term else list(columns)
                new_plain = list(columns)
                old_expanded = ([""] + expanded) if is_term else ["", *columns]
                old_plain = ["", *columns]
                if rows and rows[0] == new_expanded:
                    header_row = 1
                    header = rows[0]
                    indexes = positions if is_term else list(range(len(columns)))
                    legacy = False
                elif rows and rows[0] == new_plain:
                    header_row = 1
                    header = rows[0]
                    indexes = list(range(len(columns)))
                    legacy = False
                elif len(rows) >= HEADER_ROW and rows[HEADER_ROW - 1] == old_expanded:
                    header_row = HEADER_ROW
                    header = rows[HEADER_ROW - 1]
                    indexes = [position + 1 for position in positions] if is_term else list(range(1, len(columns) + 1))
                    legacy = True
                elif len(rows) >= HEADER_ROW and rows[HEADER_ROW - 1] == old_plain:
                    header_row = HEADER_ROW
                    header = rows[HEADER_ROW - 1]
                    indexes = list(range(1, len(columns) + 1))
                    legacy = True
                else:
                    raise invalid(f"{sheet} needs the expected headers in row 1 or row {HEADER_ROW}.")
                allowed: set[tuple[str, str]] = set()
                if is_term:
                    allowed = {
                        (chr(66 + i), LOOKUPS[key][1])
                        for i, key in zip(indexes, columns, strict=True)
                        if key in LOOKUPS
                    }
                if formulas.get(sheet, set()) - allowed:
                    raise invalid(FORMULA_ERROR)
                if sheet.startswith(f"T{3 - term} "):
                    continue
                data = source.rows[sheet] = []
                for index, cells in enumerate(rows[header_row:], start=header_row + 1):
                    values = [cell_text(cells[i]) for i in indexes]
                    margin = cell_text(cells[0]) if legacy else ""
                    if not margin and not any(values):
                        continue
                    row = Row(sheet, index, dict(zip(columns, values, strict=True)))
                    if margin:
                        source.error(row, "A", "Keep the left margin blank.")
                    data.append(row)
    except ValidationError:
        raise
    except Exception as exc:
        raise invalid("Cannot read the Excel workbook. Check the file and try again.") from exc
    validate_calendar(source)
    validate_rows(source)
    return source


def validate_calendar(book: Workbook) -> None:
    rows = book.rows[CALENDAR]
    if len(rows) != 1:
        book.error(Row(CALENDAR, 7, {}), "academic_year", "Enter exactly one academic year.")
        return
    row = rows[0]
    book.year = row["academic_year"]
    if not 1 <= len(book.year) <= 150:
        book.error(row, "academic_year", "Enter an academic year of up to 150 characters.")
    for key in ("starts_on", "ends_on"):
        try:
            value = datetime.fromisoformat(row[key])
            if value.time() != time.min or value.tzinfo is not None:
                raise ValueError
            if key == "starts_on":
                book.first = value.date()
            else:
                book.last = value.date()
        except ValueError:
            book.error(row, key, "Use a calendar date such as 2026-12-01.")
    if book.first > book.last:
        book.error(row, "ends_on", "The academic year must end on or after its start date.")
    periods: dict[int, tuple[datetime, datetime]] = {}
    for term in (1, 2):
        first, last = f"t{term}_starts_at", f"t{term}_ends_at"
        if term != book.term and not (row[first] or row[last]):
            continue
        try:
            start, end = (datetime.fromisoformat(row[key]) for key in (first, last))
            if start.tzinfo or end.tzinfo or start.year < 2 or end.year < 2:
                raise ValueError
            start, end = start.replace(tzinfo=YANGON), end.replace(tzinfo=YANGON)
        except ValueError:
            book.error(row, first, "Enter both Myanmar dates and times, e.g. 2026-12-01 08:00.")
            continue
        if start >= end or not within_year(start, end, book.first, book.last):
            book.error(row, last, "Use an increasing date range within the academic year.")
        periods[term] = start, end
        if term == book.term:
            book.start, book.end = start, end
    if len(periods) == 2 and periods[1][1] > periods[2][0]:
        book.error(row, "t2_starts_at", "Term 2 must start at or after the end of Term 1.")


def validate_rows(book: Workbook) -> None:
    seen: dict[tuple[str, ...], Row] = {}

    def unique(row: Row, key: str, *scope: str) -> None:
        identity = (*scope, row[key].casefold())
        if previous := seen.get(identity):
            book.error(row, key, f"Already listed on {previous.sheet} row {previous.number}.")
        else:
            seen[identity] = row

    for sheet, rows in book.rows.items():
        if sheet == CALENDAR:
            continue
        for row in rows:
            if sheet.endswith(("Enrollments", "Assignments")):
                try:
                    row.values["section"] = normalize_section(row.values.get("section", ""))
                except ValidationError:
                    row.values["section"] = ""
                    book.error(
                        row, "section", "Use a section label of up to 12 letters, digits, _ or -."
                    )
            for key, value in row.values.items():
                if not value and key not in ("email", "section"):
                    book.error(row, key, "This value is required.")
            if "semester" in row.values and row["semester"] not in {str(n) for n in range(1, 11)}:
                book.error(row, "semester", "Use a semester from 1 to 10.")
                continue
            if sheet in ("Students", "Lecturers"):
                key = "student_id" if sheet == "Students" else "lecturer_id"
                unique(row, key, "login")
                try:
                    UnicodeUsernameValidator()(row[key])
                    if len(row[key]) > 150 or User.normalize_username(row[key]) != row[key]:
                        raise DjangoValidationError("Invalid login ID.")
                except DjangoValidationError:
                    book.error(row, key, "Use a valid permanent login ID of up to 150 characters.")
                try:
                    split_account_name(row["full_name"])
                except ValidationError:
                    book.error(row, "full_name", "This account name is too long.")
                if row["email"]:
                    unique(row, "email", "email")
                    try:
                        validate_email(row["email"])
                        if len(row["email"]) > 254:
                            raise DjangoValidationError("Invalid email.")
                    except DjangoValidationError:
                        book.error(row, "email", "Enter a valid email address or leave it blank.")
            elif sheet == "Modules":
                unique(row, "module_code", sheet)
                if len(row["module_code"]) > 32 or not re.fullmatch(CODE, row["module_code"]):
                    book.error(
                        row, "module_code", "Use an uppercase module code of up to 32 characters."
                    )
                if len(row["title"]) > 150:
                    book.error(row, "title", "Use up to 150 characters.")
                codes = [code.strip().upper() for code in row["program_codes"].split(",") if code.strip()]
                if len(codes) != len(set(codes)):
                    book.error(row, "program_codes", "Each program can appear only once.")
                semester = row.semester
                allowed = {"CST"} if semester <= 2 else {"CS", "CT"}
                if not codes or not set(codes).issubset(allowed):
                    book.error(row, "program_codes", "Use CST in semesters 1–2 and CS/CT in semesters 3–10.")
                row.values["program_codes"] = ",".join(sorted(set(codes)))
            elif sheet.endswith("Enrollments"):
                unique(row, "student_id", sheet)
                unique(row, "roll_number", sheet, row["program_code"], row["semester"])
                if len(row["roll_number"]) > 32:
                    book.error(row, "roll_number", "Use up to 32 characters.")
                try:
                    validate_program_semester(row["program_code"], row.semester)
                except ValidationError:
                    book.error(
                        row, "program_code", "Use CST for semesters 1–2 and CS or CT for 3–10."
                    )
            else:
                unique(
                    row,
                    "module_code",
                    sheet,
                    row.values.get("program_code", ""),
                    row["section"],
                    row["lecturer_id"],
                )
