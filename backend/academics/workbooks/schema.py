"""Simple eight-sheet workbook for academic setup and term placements."""

from pathlib import Path

TEMPLATE = Path(__file__).with_name("academic-setup.xlsx")
MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 2000
HEADER_ROW = 6
CALENDAR = "Academic Calendar"
ENROLLMENTS = ("student_id", "program_code", "semester", "roll_number", "section")
ASSIGNMENTS = (
    "module_code",
    "lecturer_id",
    "program_code",
    "section",
)
SHEETS = {
    CALENDAR: (
        "academic_year",
        "starts_on",
        "ends_on",
        "t1_starts_at",
        "t1_ends_at",
        "t2_starts_at",
        "t2_ends_at",
    ),
    "Students": ("student_id", "full_name", "email"),
    "Lecturers": ("lecturer_id", "full_name", "email"),
    "Modules": ("module_code", "title", "semester", "program_codes"),
    "T1 Enrollments": ENROLLMENTS,
    "T1 Assignments": ASSIGNMENTS,
    "T2 Enrollments": ENROLLMENTS,
    "T2 Assignments": ASSIGNMENTS,
}
