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

## v2.9.0 — approved 2026-12-25

- Added Administrator-only preview, list, detail and atomic confirmation for
  student roll-call `.xlsx` files and the lecturer timetable `.xls` file.
- Student previews deduplicate repeated roll-call rows, require active term
  program and semester links, and accept optional `StudentEmails` mappings.
  An initial import may allocate placeholder emails only if no student identity
  already exists; later imports require a complete mapping sheet.
- Lecturer previews split and deduplicate timetable lecturer names and accept
  optional `LecturerEmails` mappings. An initial import may allocate
  placeholders only if no lecturer identity exists; later imports require a
  complete mapping.
- Confirmation rechecks account, role, profile, active term-link and placement
  snapshots, creates or reuses email-identified accounts and profiles, and
  writes student term placements only. It does not create module offerings,
  teaching assignments, or assessment records.
- The owner approved the exact `contracts/v2.9-proposal.md` before
  implementation.

## v2.10.0 — approved 2026-12-27

- Replaced the gated assessment plan's module/lecturer ownership fields with
  one shared plan keyed by term and curriculum module.
- Added an active configurable assessment-category catalog, exact plan
  category allocation, and offering-specific assessment item operations.
- Co-teachers may manage the shared draft plan and categories. Only an
  Administrator may activate it. Lecturers can edit, publish, and cancel items
  for their assigned offering. Student Affairs has read-only access to
  assessment catalog and plan/item routes, with setup workbook preview and
  confirmation permission.
- Sections share item code, name, category, and allocated marks. Item dates and
  mode may vary by section. Plan totals are capped at 100.00. Assessment
  amounts permit at most two decimal places and are rejected without rounding
  when precision is exceeded.
- Added an assessment-only term template and preview/confirm import using
  `AssessmentPlans`, `PlanCategories`, and `AssessmentItems` sheets. Workbook
  rows include program and semester to resolve shared module codes through the
  explicit active term mappings.
- The owner approved the exact proposal in
  `contracts/v2.10-assessment-proposal.md` before implementation.

## v2.11.0 — owner decision recorded 2026-12-29

- A lecturer assigned to an offering may grant late access to one currently
  enrolled student by setting a revised deadline for that assessment item.
  No automatic late penalty is applied.
- The existing extension request/response schemas, role list, status codes and
  revision/idempotency headers are unchanged. Administrator and Student Affairs
  permissions remain as previously approved.
- U05 no longer gates the extension operations. U07 remains open for retention
  and privacy review. File upload and download remain gated by U07.

## v2.12.0 — owner decision recorded 2026-12-29

- Approved one minimal audited extension per active student enrollment and
  assessment item, retained with the term's assessment record. The record
  stores the student, item, revised deadline, reason and granting actor.
- Removed U07 from extension grant/update operations. U07 remains open for
  private file handling, recovery and external notification policy.
- `GET /me/tasks` uses the student's revised effective deadline in the existing
  `closes_at` field when an extension exists. Request and response schemas,
  operation permissions, status codes and revision/idempotency requirements
  remain unchanged.
- A revised deadline must be in the future and later than the original close.
  One extension can be created per student/item; `PATCH` revises it using
  `If-Match`. No automatic late penalty applies.
- The owner approved this retention boundary with “okay continue” on
  2026-12-29.

## v2.13 — workflow read completion

Existing documented submission history, extension retention and private published
results workflows receive additive role-scoped read operations. `GET /me/submissions`
returns only the authenticated student's submissions, including retained versions;
`GET /assessment-items/{item_id}/extensions` returns only authorized staff or
assigned lecturer records; `GET /publications` lists manifests for staff only.
All use the bounded page envelope. `GET /me/results` includes the published
timestamp and immutable academic/module, direct total and item evidence, taken
only from the authenticated student's published frozen snapshot. No live grade
recomputation or other student's data is returned. No institutional gate,
write authority, retention or publication rule is changed.
