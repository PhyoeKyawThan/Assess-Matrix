# Backend rebuild requirements baseline

**Status:** Phase 00 approved and complete. U01–U04 decisions and U06 term-workbook permission are recorded. U05 missing/absent/excused handling and U07 file/recovery/notification details remain unresolved; the U05 late-access rule and U07 minimal extension-record retention boundary are approved.
**Authority:** [Backend rebuild master plan](backend-rebuild-plan.md).
**Implementation root:** `assess_matrix_backend/`.
**Last reviewed:** 2026-12-24 by project owner; approval to begin the rebuild was given in the project conversation.

## 1. Goal and scope

Build a new Django REST Framework backend and database for Assess Matrix. The new backend is the API contract for later clients. This phase defines requirements and safe boundaries; it does not implement academic behavior or API operations.

In scope for the rebuild:

- Account identity and four role scopes.
- Academic year and two independently dated terms.
- Email-based stable account identity for students and lecturers, with student placement details attached to a term. The university has no separate profile codes.
- Explicit program, semester, curriculum, section, offering and roster relationships.
- Workbook-based term setup, scoped lecturer markbooks and atomic preview/confirmation workflows.
- Shared assessment plans and direct marks against allocated item marks.
- Student submissions, private files, result review, immutable snapshots and explicit official publication.
- Deterministic analytics, notifications and operational/security work after their dependencies and policies are approved.

Out of scope:

- Reusing or porting legacy code, migrations, API routes, generated types or workflow behavior.
- Historical-data transfer unless separately designed, rehearsed and approved.
- Frontend/mobile changes during backend delivery.
- Google Sheets integration, AI-generated insights, AI official grading, final-exam management, exam marks, GPA, automatic pass/fail or automatic progression.
- Reading institution-supplied workbooks or using real student data during implementation. Use generated synthetic fixtures only.

The legacy application remains outside the new implementation boundary. Its existence does not establish a requirement. The new folder, new migrations, new contract and new tests are the rebuild artifacts.

## 2. Roles and authority

| Role | Allowed scope in the proposed workflow | Boundaries |
|---|---|---|
| Administrator | Manage accounts; academic year/term and catalog setup; curriculum mappings and teaching assignments; authorized shared assessment-plan management; verify and lock results, explicitly confirm publication. | Cannot bypass lifecycle checks or edit frozen evidence. |
| Student Affairs | Set up terms using the approved workbook import; review academic records and authorized corrections; verify and lock result sheets; confirm publication and export official reports. | Workbook preview and confirmation are allowed; catalog writes outside the term workbook still follow their own API contract. |
| Lecturer | Access assigned offerings only; submit for their responsible section; view student rosters in other sections of the same term/program/semester/module. | No access to other offerings, peer student data outside that module cohort, or unpublished official results outside assigned scope. |
| Student | Read own placements/classes, available tasks, own submissions, released marks/feedback, personal analytics and published official results. | No access to another student's records or unreleased marks. |

All object and bulk-row scope is checked by the backend before results are returned or writes are applied. Client-side checks do not grant authority. Exact operations and response schemas will be approved in the new OpenAPI contract before implementation.

## 3. Core workflow requirements

1. Staff set up a term using a versioned workbook. Preview has no academic side effects; confirmation is atomic, scoped and replay-safe. Omission from a workbook does not delete records.
2. A permanent student account is distinct from each term placement. Roll number, program, semester and optional section are placement data and may change in a later term.
3. Offerings and module rosters are derived from explicit term, program, semester, curriculum and exact section rules. Blank section means an unsplit cohort, not a wildcard.
4. Assessment category allocations are shared for sections of the same curriculum module and term. Assignment and activity scheduling may vary only as permitted by the confirmed policy.
5. Marks are direct obtained marks bounded by each item's allocated marks. Zero is graded; missing/ungraded is not zero. There is no hidden weighting or contribution conversion.
6. Unresolved grading states block official result submission. Student Affairs verifies and locks immutable evidence. Official publication requires an explicit authorized action and is never triggered by a schedule or reminder.
7. Frozen results remain reproducible after later catalog or placement changes. Corrections after locking/publication require an approved, audited route.

## 4. Decision register

Unresolved points below are not institution-confirmed. Owner decisions are recorded where supplied; partial decisions do not close a decision ID. Interim behaviors allow independent design to continue while blocking only dependent features.

| ID | Open question | Safe interim behavior | Affected work |
|---|---|---|---|
| U01 | How are accounts created/activated, and can one account hold multiple active roles? | **Resolved 2026-12-24:** there are no separate university student/lecturer codes. Normalized unique email matches imports and is the login ID; reuse an existing account/profile and only change term-scoped data on later imports; create unmatched accounts with email as initial password and force a change after login; one account may hold student and lecturer profiles/roles selected separately at login. | Account schema, role assignment and provisioning (04), workbook references (07). |
| U02 | Which program/semester mappings, shared modules, split groups and electives are valid? | **Resolved 2026-12-24:** accept only explicit active program + semester + module mappings and exact section matches. Do not infer progression, cross-program eligibility or elective enrollment. Reject unsupported/ambiguous rows. | Academic catalog and roster derivation (05–07). |
| U03 | Can an offering be co-taught, and who can edit or submit? | **Resolved 2026-12-24:** allow multiple lecturers for an offering; every assigned lecturer may submit work for their responsible section and may view student rosters in other sections of the same term/program/semester/module. Import preview must show all lecturers for a group with multiple assignments. | Teaching (06), import (07), assessment/mark permissions (08–10), result submission (11). |
| U04 | Which assessment categories, totals, item-consistency rules, decimal precision and rounding policy are authorized? | **Resolved 2026-12-27:** use a configurable assessment-category catalog and one shared plan per term/curriculum module. Plan category allocations must sum exactly to the plan total on activation. Sections share item code, name, category, and allocated marks. Dates and mode may vary by section. Administrators and assigned co-teachers manage draft plans/categories; administrators activate. Lecturers manage items for assigned offerings. Student Affairs is read-only. Use at most two fractional digits, reject excess precision without rounding, and cap plan total at 100.00. | Plan activation (08); direct marks and reports (10–12). |
| U05 | How are missing, absent, excused and late work handled? | **Late work resolved 2026-12-29:** an assigned lecturer can grant one active student a revised deadline for a specific item; no automatic penalty. Missing, absent and excused state handling remains unresolved; keep those states distinct and block official result submission while required states are unresolved. | Per-student extension (09); grading/result readiness (10–12). |
| U06 | Who verifies/locks, what is the official report scope, and how are locked/published corrections approved? | Owner decision: Administrator and Student Affairs may preview and confirm term workbook setup. Lecturer submits. On 2027-01-01 the owner approved verification, locking and manual publication by both Administrator and Student Affairs. Term, program-semester and offering publications require complete locked coverage with no overlapping results. Keep v2.12 only. Freeze locked evidence. Correction/supersession after publication and other setup-write scope remain gated. | Role matrix, setup permissions (00/04–07), results/publication (11). |
| U07 | What retention, privacy, recovery-contact and external-notification rules apply? | **Partial decision 2026-12-29:** retain only student, item, revised deadline, reason and granting actor for extensions, with the term assessment record. File retention/scanning, recovery contact and external delivery remain unresolved; keep files private and disable delivery until approved. | Extension record (09); accounts/recovery (04), files (09), notifications/operations (13–15). |

### U01 owner decision recorded (2026-12-24)

- Email is trimmed and case-folded across the complete address, unique per account, and is the login ID for student and lecturer imports. When an imported record matches an account, reuse its existing profile; do not duplicate or update the persistent profile. New account creation is expected on first import when no normalized email matches.
- One account may have both student and lecturer profiles/roles. The user selects one active role at login; role permissions are not unioned.
- For a newly created account, the owner specified that the initial password is the email value and that the user must change it after first login. Re-importing a matched account must not reset its password.
- This initial credential is predictable to anyone who knows the email address, leaving an account-takeover window until the user changes it. The contract proposal requires a forced-change gate on first login; implementation must not treat the email value as a normal long-term password.
- Resolved: normalized email uniqueness and login identifier; no external student/lecturer codes; persistent profile reuse; separate student/lecturer roles selected at login. The current physical/API schema does not yet support these decisions or the forced password-change requirement.
- The current schema does not make email unique. Any schema or API changes must follow a reviewed, versioned contract amendment before implementation.

If an answer is not available for Phase 00, retain it as open with the interim behavior and phase boundary above. Do not change its status to confirmed by assumption.

## 5. Synthetic acceptance scenarios

These scenarios guide conceptual, API and test design. They contain no real student information.

| ID | Scenario | Expected behavior |
|---|---|---|
| A00-01 | Same normalized student email appears in two terms with changed roll, semester and section. | One permanent account/profile; distinct term placements; prior placement and result evidence remain unchanged. |
| A00-02 | A student repeats a semester or changes program in a later term. | Use the explicit workbook placement; no marks-based or calendar-based advancement. Create only offerings allowed by confirmed mappings. |
| A00-03 | CS sections A/B and a CT unsplit cohort share a module code. | Each roster is exact; blank section does not match A/B; no cross-cohort enrollment. |
| A00-04 | Workbook has duplicate identifiers, an ambiguous lecturer, or one invalid row. | Preview identifies sheet/row/field; confirmation is unavailable; no partial academic writes occur. |
| A00-05 | Same valid workbook is confirmed twice, or a stale preview is confirmed. | Same confirmation returns the original receipt; stale scope/revision is rejected without writes. Omitted rows do not delete existing data. |
| A00-06 | Shared plan categories sum to an authorized total and section-specific items consume category budgets. | Exact budget rules are enforced; unsupported mismatch or overspend is rejected. No weight conversion occurs. |
| A00-07 | Mark is zero, positive decimal, maximum, missing, absent or excused. | Zero remains a graded numeric value; other states remain distinct; invalid precision/range is rejected; unresolved state blocks official submission. |
| A00-08 | Lecturer, Student Affairs or student requests a foreign offering/student record, including in a bulk request. | Scope is enforced per object and row; no unauthorized data is disclosed and no partial bulk write occurs. |
| A00-09 | Result is returned, verified, locked and published; catalog data later changes. | Frozen result evidence remains stable; only an explicit authorized publication makes it official; schedules never publish. |
| A00-10 | Two concurrent mark writes or publication confirmations use stale revisions/duplicate keys. | One valid state transition wins; stale writes conflict; retry behavior is idempotent; history is auditable. |
| A00-11 | Analytics include partial released marks. | Current achievement and earned progress use documented denominators; zero denominator is null; unreleased marks do not leak. |

## 6. Historical-data and repository boundary

- Create fresh database and migration history for the new backend.
- No legacy data migration is approved. Historical transfer, if later requested, requires separate mapping, rehearsal, reconciliation and explicit approval.
- Never run rebuild migrations against the legacy database.
- Do not copy legacy secrets, datasets, model code, route code or generated client code.
- New implementation files land under `assess_matrix_backend/`; generated fixtures contain synthetic data only.
- At Phase 00 entry the workspace branch was `feat/core-excel-global-entry` at commit `722790ea299f1f79b087e30c72debf450a462fd2`. The working tree was already modified in unrelated areas. No branch switch, cleanup or legacy-file mutation was performed for this baseline. Use an isolated worktree/checkout before application implementation.

## 7. Client and toolchain boundary

- Frontend and mobile code remain frozen during the backend rebuild.
- The clean-room scaffold targets Python `>=3.12,<3.15`, Django `5.2.20`, Django REST Framework `3.18.3`, MySQL driver `mysqlclient 2.3.2`, and Gunicorn `27.0.1`; direct dependencies are pinned and `uv.lock` exists.
- `.python-version` selects the installed Python 3.12 minor series. Dependency installation was not completed in this workspace because package-index DNS resolution failed; install evidence is pending and must not be reported as passed.
- Build and release checks remain part of later phases. No API operation or health route has been added; route schemas, permissions, errors and examples require approval in Phase 03 before implementation.

## 8. Phase 00 exit checklist

- [x] Clean-room code and data boundary recorded.
- [x] Scope and explicit exclusions recorded.
- [x] Four-role action matrix recorded with unresolved authority called out.
- [x] U01–U07 each has safe interim behavior and affected phases; none is falsely marked confirmed.
- [x] Synthetic acceptance scenarios and no-migration default recorded.
- [x] Frontend freeze and current toolchain selection recorded; dependency installation limitation recorded.
- [x] Project owner reviewed and approved beginning the rebuild on 2026-12-24. Open institutional decisions remain explicitly scoped; no dependent policy has been assumed.
- [x] Phase 00 baseline committed on `feat/backend-rebuild`; closeout and transition evidence are recorded in the repository history on 2026-12-24.
