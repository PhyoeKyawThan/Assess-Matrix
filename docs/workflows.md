# Academic and enrollment workflows

## Academic setup hierarchy

1. Admin or Student Affairs maintains the direct Modules catalog: module code, module name, and semester. Student program remains on placement records; modules are shared by all students in the semester.
2. Admin records academic years and their dated academic periods. A period is current when the Asia/Yangon current instant falls within its start and end timestamps. If periods overlap, module-to-roster synchronization returns a conflict for staff to correct the calendar.
3. Admin selects an academic year and term, then assigns a lecturer to each module for that academic period. The same lecturer can teach multiple modules. A newly created offering receives the matching semester roster.
4. Student Affairs places a student into a period, program, and semester with a roll number. This creates/reuses all matching period offerings and adds the student to each roster. There are no curriculum versions, curriculum mapping steps, or class sections.
5. Staff reviews the next-period roster and decides each placement. No marks, grades, or calendar rule automatically advances a student. CST semester 2 requires an explicit CS or CT choice.

Adding a module synchronizes current-period students whose semester matches. It does not alter closed periods or released result history. Module roster endpoints are read-only; backend placement and catalog services own synchronization.

For bulk placement, staff select one academic period and upload an Excel workbook from Enrollment. The first worksheet uses the headers `username`, `program_code`, `semester`, and `roll_number`; usernames match existing active student accounts. The import validates up to 100 rows and saves the full workbook atomically, so an invalid row prevents partial placements.

## Assessment and results

Lecturers define allocated assessment plans, publish items, review submissions, and enter marks. Backend calculations are deterministic and authoritative. Student Affairs verifies and locks result snapshots. AI insights may explain authorized evidence but never determine marks, grades, or progression.

Student Affairs can open Reports and select an academic term to review enrollment counts, teaching assignment coverage, result-sheet locking progress and comparable released-mark statistics for individual modules. The report supports module search and pagination.

## Official result publication

Student Affairs opens Result publication, selects the academic year/term, semester and student program (or explicitly all programs), and selects locked module sheets. The report includes only the selected cohort's student placements. Review the cohort and selected modules, confirm publication, then download the Excel workbook or PDF. The student Official results page lists each student's own published module results. Publication and export use the frozen locked evidence and cannot alter marks or progression decisions.
