# Optional sections and lecturer assignments

Local implementation on `feat/core-excel-global-entry` follows OpenAPI 0.40.0.
See the [workbook guide](../academic-workbook.md) for the eight-tab template and
[local implementation record](#local-implementation-record) for phase evidence.
Private source reconciliation and Android device acceptance remain open.

## How it should work

Keep the module catalog unchanged. Store an optional section label on each
semester enrollment so a student can change sections between terms. Staff
can enter A, B or C directly without maintaining a section directory.

Each offering belongs to one academic period, module, program and section.
The module supplies the semester. A blank section means the program cohort
is unsplit. It never grants access to students in named sections.
One lecturer can hold many offerings. Each offering has one responsible
lecturer.

For example, one Term 1 module in semester 3 could have these offerings.

| Program | Section | Lecturer | Visible students |
| --- | --- | --- | --- |
| CS | A | Lecturer 1 | CS A only |
| CS | B | Lecturer 2 | CS B only |
| CT | Blank | Lecturer 1 | Unsplit CT cohort only |

Different lecturers teaching the same section together require a separate
decision. Preserve both names for review and do not choose the first name
or create a combined login.

## Phase 1 — Agree on the contract

- Update the product baseline, architecture, sprint backlog and API guide.
  Specify how to normalize labels, handle blank sections, prevent mixed
  split and unsplit placements, and correct a section after enrollment.
- Document enrollment, assignment, offering, roster, history and reporting
  requests and responses in OpenAPI. Include permissions, filters, examples,
  validation errors and conflicts. Update Postman and generate TypeScript types.
- Confirm how staff handle co-teaching and how official reports combine
  sections with different assessment plans. Track unresolved cases separately.

Exit when the affected contracts and acceptance examples are approved.

## Phase 2 — Migrate enrollments and offerings

- Add an optional section character field to semester enrollment. Keep one
  placement per student per period and existing cohort roll uniqueness.
- Replace period/module uniqueness with period/module/program/section
  uniqueness. Use one canonical blank value so MySQL enforces uniqueness
  for unsplit groups too.
- Preserve historical offering IDs, rosters, assignments, submissions,
  marks and locked snapshots. Identify legacy offerings spanning programs
  before migration. Keep historical shared records intact and require
  explicit reconciliation before splitting active records with dependent work.

Exit when migration checks cover fresh and populated databases, duplicate
offerings, mixed legacy rosters and recovery without changing past results.

## Phase 3 — Enroll students and import Excel

- Add section to manual enrollment, bulk placement, term preparation,
  directory filters, history and both enrollment import formats. Staff
  choose the new term's section independently of the previous placement.
- Add optional `section` to both term enrollment tabs. Add `program_code`
  and optional `section` to both assignment tabs. Validate repeat module
  codes by program and section. Flag ambiguous older workbook rows in preview.
- Read A/B worksheet membership for 2CS and 3CS. Leave confirmed single
  rosters blank. Flag missing or conflicting section evidence for review.
  Split co-teacher names on Myanmar punctuation as well as English commas.
- Apply the same roster rules to placement, import, section correction and
  modules added during a term. Preserve semester-based module selection.

Exit when repeated imports are idempotent, invalid batches are atomic and
each student has one matching roster entry per applicable module.

## Phase 4 — Assign modules and display classes

- Let administrators select year, term, semester, program and optional
  section, then assign or change a lecturer for each offering. Show missing
  assignments and distinguish repeated module codes by cohort.
- Show the same labels in lecturer views, desktop tables and mobile cards.
  Update English and Myanmar text. Protect assignments with existing plans
  or results consistently across manual and Excel workflows.

Exit when the example above can be entered without overwriting another
offering and the lecturer with two offerings can distinguish both rosters.

## Phase 5 — Enforce lecturer access

- Scope server reads and writes by assigned offering across assessments,
  rosters, submissions, files, extensions, marks, feedback, notifications,
  analytics and result sheets. Apply scope before pagination and totals.
- Check direct record requests and every row in bulk writes. Reject the
  entire batch if a row belongs to another offering. Verify reassignment
  removes the previous lecturer's access.

Exit when synthetic permission tests cover different sections, programs
and terms, including identical section labels and unsplit cohorts.

## Phase 6 — Publish and export results

- Review and lock each offering independently. Combine the selected locked
  sheets by module for the official cohort report. Match each student to
  exactly one applicable snapshot per module and flag missing or duplicate
  coverage before publication.
- Show each module once in the summary and include section in student
  detail for Excel and PDF. Preserve the original allocation evidence,
  decimal totals and historical exports. Keep individual results private.

Exit when combined reports reconcile to locked records across split and
unsplit cohorts, including retries and overlapping publication attempts.

## Phase 7 — Verify locally and hand over

- Rebuild the eight-tab template and prepare a private local workbook from
  the timetable and roll calls. Reconcile lecturer identities, official
  login IDs and co-teaching exceptions before confirming an import.
- Run MySQL migration checks, backend workflow and DRF contract tests,
  lint, type checks, frontend tests and web export. Exercise the four roles
  on desktop web, mobile web and Android with synthetic fixtures.
- Record evidence, unresolved institutional decisions and recovery steps
  in the handover. Keep real rosters, filled workbooks and backups local.

Exit when the import, assignment, marking, review and export workflows have
been checked end to end and remaining limitations are documented.

## Local implementation record

1. Contract defined in OpenAPI 0.40.0 and the API guide. Postman and the specification agree on 123 operations. Regenerated TypeScript. The starting suite passed 67 tests on SQLite. The examples and conservative defaults cover the supported single-lecturer workflow. Policy for co-teaching and combining incompatible plans remains open.
2. Migration checked on SQLite and local MySQL 8.4.13. A populated upgrade preserves roster, assignment, offering and locked snapshot identities. Empty upper-year and mixed offerings become LEGACY. The reverse check refuses to collapse split data. Back up before upgrading and restore that backup if the old layout cannot represent the new data.
3. Added independent target sections, manual and bulk placement, corrections, history and filters. Rebuilt the eight-tab template and updated both Excel formats. Local checks passed 41 academic, enrollment and curriculum tests and client type checking. Prior templates are accepted only where the assignment is unambiguous. The roster command checks 2CS and 3CS worksheet membership and accepts an explicit lecturer column for co-teaching review. Actual source workbooks remain unverified.
4. Web and Android assignment forms, filters, cohort labels and row identities now use the full offering scope. Manual assignment changes use the same plan and result restrictions as the workbook. Nine focused backend tests, nine client tests and the TypeScript check passed.
5. Confirmed lecturer authorization by offering before pagination, including same labels across programs and terms. Six focused tests passed, including multi-section requests, file and submission visibility, markbook rollback across two offerings of one lecturer, notifications and immediate loss of access on reassignment.
6. Result tests passed four workflows, including end-to-end marking, submission, verification, locking and combined publication. CS A, CS B and unsplit CT contributed three rows to one module. Exact totals, student privacy, PDF and Excel, old report layouts, retries, incomplete coverage, conflicting categories and overlapping drafts were checked.
7. Local verification completed on 18 December 2026. All 85 backend tests passed separately on SQLite and MySQL 8.4.13. All nine client tests passed. The extra progression regression verifies a CS student can move from A to B next term without resubmitting an unchanged program. Repeating the request preserves the new placement. An attempt to change the confirmed target is rejected.

### Final local checks

| Check | Evidence |
| --- | --- |
| API | OpenAPI 0.40.0 passed the specification validator. Postman matched 123 operations. Regenerating TypeScript reproduced the same files. |
| Database | Django system checks and migration drift checks passed. Both test databases exercised the populated upgrade and guarded reverse migration. The 500-student workbook test retained bounded query counts. |
| Backend | Ruff passed. Strict mypy passed across 108 files. Bandit reported 11 existing low-severity B101 findings for assertions in `config/test_environment.py`. No medium or high findings. |
| Client | ESLint, TypeScript and Vitest passed. Expo exported the web app and Android JavaScript bundle. |
| Browser | A disposable SQLite database and synthetic authenticated sessions exercised all four roles in Chromium at 1,390 and 390 pixels. The actual eight-tab template was filled, previewed and confirmed. A repeat preview showed no changes. Section filters, an assignment to CS A leaving CS B unchanged, lecturer choices, staff history and student progress passed at the tested widths. |
| Publication | Five result tests passed. Added checks reject missing or repeated item evidence, inconsistent contributions and mismatched display totals. Verified historical records with no section fields. |

Run `python scripts/check_contract.py` from the repository root. In the backend test environment run `python manage.py check`, `python manage.py makemigrations --check --dry-run`, `ruff check .`, `mypy .` and `python -m pytest -q`. To exercise MySQL, set `TEST_DATABASE=mysql` and point the `DB_*` settings at a disposable local MySQL instance with test database privileges. In `mobile` run `npm run generate:api`, `npm run typecheck`, `npm run lint`, `npm run test`, `npm run export:web` and `npx expo export --platform android`.

### Remaining acceptance work

Private roll calls and the timetable were unavailable, so no real annual workbook or live accounts were created. A physical Android device or emulator was unavailable. Co-teaching, incompatible assessment structures and any split of an existing shared class with dependent work require explicit reconciliation. See the [handover](../handover.md#optional-teaching-sections--local-handover--18-december-2026) for the recovery procedure.
