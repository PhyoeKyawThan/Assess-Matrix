# Academic and enrollment workflows

## Academic setup hierarchy

1. Admin or Student Affairs maintains one module catalog by code, title and semester. Students in a semester take the same modules in separate classes.
2. Admin records academic years and their dated academic periods. A period is current when the Asia/Yangon current instant falls within its start and end timestamps. If periods overlap, module-to-roster synchronization returns a conflict for staff to correct the calendar.
3. Admin selects a year, term, semester, program and optional section. Assign one lecturer for each module and class. A lecturer may teach several classes of the same module.
4. Admin or Student Affairs places each student with a term, program, semester, roll number and optional section. Only that class receives the student. The [annual workbook](academic-workbook.md) supports the same placements alongside lecturer assignments.
5. Staff reviews the next-period roster and decides each placement. No marks, grades, or calendar rule automatically advances a student. CST semester 2 requires an explicit CS or CT choice. Enter the destination section independently.

Adding a module synchronizes current-period students whose semester matches. It does not alter closed periods or released result history. Module roster endpoints are read-only; backend placement and catalog services own synchronization.

For bulk placement, staff select one academic period and upload an Excel workbook from Enrollment. The first worksheet uses the headers `username`, `program_code`, `semester`, `roll_number` and optional `section`. Usernames match existing active student accounts. The import validates up to 100 rows and saves the full workbook atomically, so an invalid row prevents partial placements.

## Assessment and results

Lecturers define allocated assessment plans, publish items, review submissions, and enter marks. Backend calculations are deterministic and authoritative. Student Affairs verifies and locks result snapshots. AI insights may explain authorized evidence but never determine marks, grades, or progression.

Student Affairs can open Reports and select an academic term to review enrollment counts, teaching assignment coverage, result-sheet locking progress and comparable released-mark statistics for individual modules. The report supports module search and pagination.

## Official result publication

Student Affairs opens Result publication, selects the academic year/term, semester and student program (or explicitly all programs), and selects locked module sheets. Include every matching section once per module. Each student must have one locked result for that module. Conflicting categories or allocations block the combined report. The summary lists each module once and student rows retain program and section. Review the cohort and selected modules, confirm publication, then download the Excel workbook or PDF. The student Official results page lists each student's own published module results. Publication and export use the frozen locked evidence and cannot alter marks or progression decisions.
