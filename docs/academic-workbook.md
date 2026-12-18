# Academic setup from Excel

An administrator can use **Academic setup** to import shared records and one term from a local Excel workbook. Keep one copy for the academic year. The existing enrollment upload and manual forms remain available.

## First import

1. Choose **Download template** in Academic setup. The template is also [in this repository](../backend/academics/workbooks/academic-setup.xlsx).
2. Keep all eight tabs and the headers in row 6. Start in B7. Paste values, keeping login IDs and roll numbers as text to preserve leading zeros. Leave unused rows blank.
3. Enter the calendar and shared lists. Complete the enrollment and assignment tabs for the term you want to set up. You can leave the future term blank.
4. Select the term, choose the file and select **Preview import**. Check the academic year, term, totals and every proposed correction. Preview saves nothing. If an error names a sheet, row and field, correct it locally and choose the saved file again.
5. Confirm within 15 minutes. Confirmation saves the whole batch together. If the file, term, administrator or planned changes differ, preview again. Recent imports shows the last 20 receipts. The server keeps counts and an administrator reference without keeping the uploaded workbook.
6. Set initial passwords for newly created accounts in **Users**. Accounts start without a usable password. Keep credentials out of spreadsheets.

## Sheet reference

| Sheet | Values | How records link |
| --- | --- | --- |
| Academic Calendar | One row with `academic_year`, `starts_on`, `ends_on`, `t1_starts_at`, `t1_ends_at`, `t2_starts_at`, `t2_ends_at` | Matches a year by name and a term by number. Existing dates must match. |
| Students | `student_id`, `full_name`, optional `email` | The ID is the permanent username. |
| Lecturers | `lecturer_id`, `full_name`, optional `email` | The ID is the permanent username. |
| Modules | `module_code`, `title`, `semester` | Use uppercase codes. Existing titles and semesters must match. |
| T1 Enrollments | `student_id`, `program_code`, `semester`, `roll_number`, optional `section` | One placement per student in Term 1. |
| T1 Assignments | `module_code`, `lecturer_id`, `program_code`, optional `section` | One responsible lecturer per module, program and section in Term 1. |
| T2 Enrollments | Same columns as T1 Enrollments | Enter the actual Term 2 placements, including repeaters. |
| T2 Assignments | Same columns as T1 Assignments | Assign lecturers independently for Term 2. |

Use real Excel dates or text such as `2026-12-01` and `2026-12-01 08:00` in Myanmar time. The year includes its last date. The term ends at the instant given. To include all of October 31, use November 1 at 00:00 as the term end. Enter both timestamps for each populated term. Terms must be ordered and cannot overlap.

A student called `S001` can have roll `001` in CST semester 1 in Term 1 and roll `014` in CST semester 2 in Term 2. Keep `S001` as the login ID on both enrollment tabs. Use CST in semesters 1–2 and CS or CT in semesters 3–10. A roll must be unique within the term, program and semester. Existing active students, lecturers and modules may be referenced by exact ID or code without copying their master rows.

## How to assign sections

For each term, program and semester, either leave every section blank or give each class a label. A blank matches only the unsplit class. Labels have up to 12 characters, start with an ASCII letter or digit and can also contain hyphens and underscores. The importer trims spaces and converts letters to uppercase. A roll number must still be unique across all sections of the same program and semester in the term.

For example, enter module M1 once in Modules with semester 3. Put each student in one of the groups below on T1 Enrollments. Then enter these three rows on T1 Assignments. The final cell is intentionally empty.

| module_code | lecturer_id | program_code | section |
| --- | --- | --- | --- |
| M1 | L1 | CS | A |
| M1 | L2 | CS | B |
| M1 | L1 | CT | |

L1 sees CS A and CT separately. L2 sees CS B. If two lecturers teach the same group, keep both names in the private source and resolve responsibility before importing. A second row for the same module, program and section blocks confirmation.

For the previous template, an enrollment with no section column means unsplit. An old assignment must resolve to one unambiguous unsplit group. If a row is ambiguous or a student already has a named section, download the current template and enter the program and section explicitly.

## Corrections and later terms

- Keep the same workbook and select Term 2 when its placements are known. All four shared sheets are read on each import. Changes to account names apply wherever those accounts are displayed. Only the selected term's placements, assignments, offerings and rosters are written.
- Every enrollment joins all modules in its semester. Each module has a separate roster for every program and section. A new module can add roster entries for students already placed in the selected term. Totals count database records, so one student can account for several entries.
- Unchanged data is skipped. Omitting a row never deletes a record. Preview lists old and new values for name changes, roll and section corrections and lecturer reassignments. Existing roles, email addresses, module definitions, placement programs and semesters cannot be overwritten here.
- A section correction moves the student across all matching modules in one transaction. Plans, result sheets and related performance targets can block a move. Recheck both classes before correcting a section. Changing terms never copies a section automatically.
- Submitted, verified and locked results protect rosters and roll numbers. An assessment plan or result sheet prevents lecturer changes. The importer makes no progression decisions and imports no marks. Use the existing review workflow for progression.
- Use a local `.xlsx` file up to 5 MiB with at most 2,000 data rows on each list and 50,000 affected roster entries. Split larger lists by semester. The importer rejects formulas, Excel errors, macros and external links. Automatic email links are read as plain cell values.
- Store the workbook securely and limit access to authorized staff. The importer has no Google Sheets connection.

## Local verification

Apply the backend migrations before using the screen. From the configured backend environment, run `python manage.py migrate` and `pytest -q academics/tests`. In the mobile project, run `npm run typecheck`, `npm run lint`, `npm run test` and `npm run export:web`. The [implementation log](agile/section-aware-teaching-plan.md) records the local checks and remaining verification boundaries.
