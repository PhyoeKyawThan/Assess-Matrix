# Academic setup workbook

The downloadable workbook is a plain row based `.xlsx` file with eight sheets. It has no decorative formatting and headers start in row 1, column A. Blue-free lookup columns next to IDs show student, lecturer and module names in Excel or Google Sheets; the importer ignores those display-only values. Older copies with headers in row 6, column B remain accepted.

| Sheet | Input columns |
| --- | --- |
| Academic Calendar | academic year, start date, end date, Term 1 start/end, Term 2 start/end |
| Students | student ID, full name, email |
| Lecturers | lecturer ID, full name, email |
| Modules | module code, title, semester, program codes |
| T1 Enrollments | student ID, student name (lookup), program, semester, roll number, optional section |
| T1 Assignments | module code, module title (lookup), lecturer ID, lecturer name (lookup), program, optional section |
| T2 Enrollments | same columns as T1 Enrollments |
| T2 Assignments | same columns as T1 Assignments |

Use `CST` for semester 1 or 2 modules. For semesters 3 through 10, use `CS`, `CT`, or `CS,CT` when a module is shared by both programs. Enter one assignment row for each lecturer teaching a module/program/section. An empty section means the cohort is unsplit.

An enrollment creates the student's term placement and automatically enrolls the student in every module mapped to the same semester and program. Section-specific offerings and module rosters are created or synchronized by the system. Staff do not enter offerings or elective choices. Changing a module mapping synchronizes unprotected current-period rosters and is rejected when it would invalidate protected assessment or result work. Historical period data is preserved.

The workbook import preview validates the whole selected term before commit. Repeating an unchanged import is idempotent. Keep IDs exact and use the adjacent lookup columns to verify identities while editing. The importer treats IDs and input columns as authoritative, ignores lookup formula output, and rejects other formulas or spreadsheet error cells.

Private UCSH data is not committed to this repository. Use synthetic records when testing workbook imports.
