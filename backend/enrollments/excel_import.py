from __future__ import annotations

import math
from io import BytesIO
from typing import Any

from django.core.files.uploadedfile import UploadedFile
from python_calamine import CalamineWorkbook
from rest_framework import serializers

from teaching.cohorts import normalize_section

MAX_IMPORT_BYTES = 5 * 1024 * 1024
MAX_IMPORT_ROWS = 100
REQUIRED_HEADERS = ("username", "program_code", "semester", "roll_number")


def _text(value: Any) -> str:
    if value is None or isinstance(value, bool):
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float) and math.isfinite(value) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _row_text(row: list[Any], index: int) -> str:
    return _text(row[index]) if index < len(row) else ""


def read_placement_rows(upload: UploadedFile[Any]) -> list[dict[str, Any]]:
    """Read and validate a single-sheet placement workbook without writing data."""
    if upload.size is not None and upload.size > MAX_IMPORT_BYTES:
        raise serializers.ValidationError({"file": "Workbook must not exceed 5 MiB."})

    upload.seek(0)
    try:
        workbook = CalamineWorkbook.from_filelike(BytesIO(upload.read()))
        try:
            if not workbook.sheet_names:
                raise serializers.ValidationError({"file": "Workbook contains no worksheets."})
            rows = workbook.get_sheet_by_name(workbook.sheet_names[0]).to_python(
                skip_empty_area=False
            )
        finally:
            workbook.close()
    except serializers.ValidationError:
        raise
    except Exception as exc:
        raise serializers.ValidationError(
            {"file": "Could not read this Excel workbook. Check that the file is not damaged."}
        ) from exc

    header_index = next(
        (index for index, row in enumerate(rows) if any(_text(cell) for cell in row)), None
    )
    if header_index is None:
        raise serializers.ValidationError({"file": "Workbook is empty."})

    headers = [_text(cell).casefold() for cell in rows[header_index]]
    duplicate_headers = sorted({name for name in headers if name and headers.count(name) > 1})
    if duplicate_headers:
        raise serializers.ValidationError({"file": "Workbook has duplicate column headers."})
    missing_headers = [name for name in REQUIRED_HEADERS if name not in headers]
    if missing_headers:
        raise serializers.ValidationError(
            {"file": f"Missing required columns: {', '.join(missing_headers)}."}
        )
    columns = {name: headers.index(name) for name in REQUIRED_HEADERS}

    section_index = headers.index("section") if "section" in headers else None
    result: list[dict[str, Any]] = []
    problems: dict[str, str] = {}
    seen_usernames: set[str] = set()
    for row_index, row in enumerate(rows[header_index + 1 :], start=header_index + 2):
        if not any(_text(cell) for cell in row):
            continue
        try:
            section = (
                normalize_section(_row_text(row, section_index))
                if section_index is not None
                else ""
            )
        except serializers.ValidationError:
            problems[str(row_index)] = "Invalid section label."
            continue
        username = _row_text(row, columns["username"])
        program = _row_text(row, columns["program_code"]).upper()
        semester_text = _row_text(row, columns["semester"])
        roll_number = _row_text(row, columns["roll_number"])
        missing = [
            name
            for name, value in (
                ("username", username),
                ("program_code", program),
                ("semester", semester_text),
                ("roll_number", roll_number),
            )
            if not value
        ]
        if missing:
            problems[str(row_index)] = f"Missing value for {', '.join(missing)}."
            continue
        try:
            semester_number = float(semester_text)
            if not math.isfinite(semester_number) or not semester_number.is_integer():
                raise ValueError
            semester = int(semester_number)
        except ValueError:
            problems[str(row_index)] = "Semester must be a whole number from 1 to 10."
            continue
        if len(username) > 150:
            problems[str(row_index)] = "Username must be at most 150 characters."
            continue
        if len(roll_number) > 32:
            problems[str(row_index)] = "Roll number must be at most 32 characters."
            continue
        if username.casefold() in seen_usernames:
            problems[str(row_index)] = "Username appears more than once in this workbook."
            continue
        seen_usernames.add(username.casefold())
        if len(result) >= MAX_IMPORT_ROWS:
            raise serializers.ValidationError(
                {"file": "Workbook may contain at most 100 data rows."}
            )
        result.append(
            {
                "username": username,
                "program_code": program,
                "semester": semester,
                "roll_number": roll_number,
                "sheet_row": row_index,
                "section": section,
            }
        )

    if problems:
        raise serializers.ValidationError({"rows": problems})
    if not result:
        raise serializers.ValidationError({"file": "Workbook contains no placement rows."})
    if len(result) > MAX_IMPORT_ROWS:
        raise serializers.ValidationError({"file": "Workbook may contain at most 100 data rows."})
    return result
