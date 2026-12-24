# Academic and enrollment workflows

## Academic setup hierarchy

1. Admin or Student Affairs maintains a module catalog by code, title, semester and applicable program codes. CST is used for semesters 1–2; CS and CT are used from semester 3.
2. Admin records academic years and their dated academic periods. A period is current when the Asia/Yangon current instant falls within its start and end timestamps.
3. Admin assigns one or more lecturers to each module/program/section for the selected academic period. A lecturer may teach several modules or sections. The system creates and maintains the backend offerings needed by marking and results.
4. Admin or Student Affairs places each student for a term with program, semester, roll number and optional section. The system enrolls the student in every module mapped to that semester and program. The [academic setup workbook](academic-workbook.md) supports the catalog, placements and lecturer assignments.
5. Staff reviews the next-term roster and decides each placement. No marks, grades, or calendar rule automatically advances a student. A destination program and section are entered for the new term.

Module roster endpoints are read-only; backend placement and catalog services own synchronization. Mapping updates synchronize the current term and preserve history. Changes that would invalidate assessment or result work are rejected.

For bulk placement, staff upload the current eight-sheet academic setup workbook from Academic setup. The import previews and validates the selected term before an atomic commit. IDs are authoritative; adjacent lookup columns are display-only.

## Assessment and results

Lecturers define allocated assessment plans, publish items, review submissions, and enter marks. Backend calculations are deterministic and authoritative. All assigned lecturers mark the same evidence revision ready. The last approval submits it automatically. An administrator or Student Affairs reviewer can return it with a reason or verify and lock it. AI insights may explain authorized evidence but never determine marks, grades, or progression.

Student Affairs can open Reports and select an academic term to review enrollment counts, teaching assignment coverage, result-sheet locking progress and comparable released-mark statistics for individual modules. The report supports module search and pagination.

## Official result publication

Student Affairs opens Result publication, selects the academic year/term, semester and student program (or explicitly all programs), and selects locked module sheets. Include every matching section once per module. Each student needs one locked result per enrolled module. An em dash means the student did not take that module. Conflicting categories or allocations block the combined report. The summary lists each module once and student rows retain program and section. Review the cohort and selected modules, confirm publication, then download the Excel workbook or PDF. The student Official results page lists each student's own published module results. Publication and export use the frozen locked evidence and cannot alter marks or progression decisions.
