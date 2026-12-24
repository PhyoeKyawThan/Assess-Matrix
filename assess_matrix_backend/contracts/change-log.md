# API contract change log

## v2.0.0 — approved 2026-12-24

The owner approved the clean-room v2 baseline. This version remains authoritative
until a later amendment is approved.

## v2.1.0 — approved 2026-12-24

- Add required `revision` to `Account` responses. `PATCH /users/{user_id}`,
  account activation/deactivation, and `PATCH /me/preferences` already require
  `If-Match`; clients need the current revision from `GET /me`,
  `GET /users/{user_id}`, or account list/login responses.
- Update the synthetic login response example and regenerate TypeScript,
  operation artifacts, contract cases, and Postman from the contract source.

The amendment does not change routes, permissions, roles, or the URL prefix.
The project owner approved it for implementation on 2026-12-24.

## v2.2.0 — approved 2026-12-24

- Add required `revision` to AcademicYear, Program, ProgramSemester, Module and
  CurriculumModule responses. Their PATCH operations already require
  `If-Match`, but the v2.1 responses did not provide the current revision.
- Document that Term PATCH uses the existing `setup_revision` as its
  `If-Match` value.
- No route or permission changes. The project owner approved this amendment
  for implementation on 2026-12-24.

## v2.3.0 — approved 2026-12-24

The owner approved normalized unique email identity/login, initial email password
with forced first-login change, removal of university student/lecturer profile
codes, account/profile reuse across terms, co-teaching with section-scoped
lecturer writes and same-module cohort roster reads, and Administrator/Student
Affairs term workbook preview/confirmation. The approved operation-level
amendment is recorded in [`v2.3-proposal.md`](v2.3-proposal.md) and generated
from `generate_contract.py`.

The project owner approved v2.3 for implementation on 2026-12-24. The exact
generated baseline is `openapi.json`; changes beyond the approved proposal need
a later versioned amendment.

## v2.4.0 — approved 2026-12-25

- Add required `semester_number` to Module create/update requests and all Module
  responses. The field records the university timetable semester on the module
  catalog row.
- Require each active CurriculumModule mapping's ProgramSemester number to
  match the Module semester. Module semester edits that would invalidate an
  active mapping return `409 catalog_in_use`; mismatched mapping writes and
  ProgramSemester changes that would invalidate active mappings return
  `400 validation_error`.
- Term workbook assignment rows must match the module semester as well as the
  active program-semester mapping.
- No route or permission changes. The project owner approved the v2.4 proposal
  on 2026-12-25.


## v2.5.0 — approved 2026-12-25

- Added Administrator-only module catalog Excel preview, history/detail and atomic confirmation operations.
- Workbook has exactly one `Modules` sheet with `code`, `name`, and `semester_number`; preview stages normalized upserts, confirmation checks captured revisions, and no omitted modules or curriculum mappings are changed.
- The owner approved the module import contract before implementation.


## v2.6.0 — approved 2026-12-25

- Added normalized staged row details to module import batch responses: row number, code, name, semester, action, and previous name/semester values.
- Kept existing roles, routes, and confirmation rules. No internal database IDs or captured revisions are exposed.
- The Administrator UI renders review rows as a table on wide screens and cards on narrow screens.


## v2.7.0 — approved 2026-12-25

- Added Administrator-only `POST /program-semesters/bulk` for one atomic
  multi-semester create request. It requires an idempotency key, creates new
  rows active, and reports existing rows (including inactive rows) in
  `skipped_existing` without modifying them.
- Added a responsive Program semesters UI with multi-select semester chips and
  an existing-semester indicator. The owner approved the v2.7 proposal before
  implementation.


## v2.8.0 — approved 2026-12-25

- Added `TermProgram`, `TermProgramSemester`, and `TermCurriculumModule` with
  create/list/status operations; all term setup writes are Administrator-only
  and read access is available to Administrator and Student Affairs.
- Added atomic `POST /term-curriculum-modules/bulk`; existing associations,
  including inactive associations, are reported without reactivation.
- The term workbook derives setup links from explicit placement and module
  assignment rows, with separate created/already-present preview counts at
  each level. Placement writes and roster derivation require active term
  program, semester and curriculum associations.
- Archived terms are read-only. New terms start without copied setup, and
  omitted workbook links are retained.
- The owner approved the complete proposal before implementation.
