# Clean-room API contract artifacts

The v2.13 read-only workflow extension of the owner-approved v2.12 API baseline is generated from `generate_contract.py`.
The v2.1 amendment added the account revision needed by existing `If-Match`
operations and was approved on 2026-12-24. The v2.2 amendment adds revisions to
academic year/program/semester/module/curriculum mapping responses; terms use
their existing `setup_revision`. The owner approved v2.2 on 2026-12-24. The generator also
produces `api.d.ts`, an operation inventory, the contract-case matrix, and the
new Postman collection. The legacy v1 collection and API specification are not
inputs.

## Regenerate and validate

From the repository root:

```sh
python3 assess_matrix_backend/contracts/generate_contract.py
python3 assess_matrix_backend/contracts/create_synthetic_fixtures.py
python3 assess_matrix_backend/contracts/validate_contract.py
```

The generated TypeScript declarations cover every component schema and every
operation's request/response shape. IDs are strings to avoid JavaScript integer
precision loss. Decimal values are strings and are never silently rounded.

The Postman collection is
[`assess-matrix-v2.postman_collection.json`](assess-matrix-v2.postman_collection.json).
It includes all contract operations, role notes, auth/revision/idempotency
headers, query placeholders, and synthetic request examples. Its `.xlsx` and
`.pdf` files are generated in `fixtures/` and contain synthetic values only.

## Baseline and phase boundary

The owner approved v2.1, v2.2 and v2.3 on 2026-12-24, v2.4–v2.9 on 2026-12-25, v2.10 on 2026-12-27, and v2.11/v2.12 late-work decisions on 2026-12-29. Regenerate
artifacts with the project's generator after each contract change.
`x-allowed-roles`, `x-object-scope`, and `x-open-decision-gates` are explicit
contract metadata. Remaining U04/U05/U07 policy gates still apply to dependent
operations. Student Affairs can confirm term workbook setup under v2.3;
unrelated catalog and result permissions remain as contracted. Results are
locked evidence, and publication requires a separate explicit action.

Contract fixture cases describe the expected operation and failure scenarios.
Actual DRF response verification is performed as each route is implemented in
Phase 04 or later; health, account and Phase 05 catalog routes are covered by
actual-response tests.


## v2.5 module catalog import

The owner-approved v2.5 baseline adds Administrator-only module workbook preview, history, detail, and atomic confirmation. The single-sheet `Modules` workbook contains `code`, `name`, and `semester_number`; the import updates the global catalog only and does not create curriculum mappings. `module-catalog-synthetic.xlsx` is synthetic contract data.


## v2.6 visible module import preview

The owner approved v2.6 on 2026-12-25. Module import preview, history and detail responses include normalized staged module rows with the proposed action and prior catalog values, without exposing internal IDs or revisions. The Administrator UI presents these rows in a responsive table or card list before confirmation.


## v2.7 bulk program semester setup

The owner approved `POST /program-semesters/bulk` on 2026-12-25. Administrators
can create multiple selected semester rows for one program atomically. Existing
rows, including inactive ones, are returned in `skipped_existing` and remain
unchanged. New rows are active. The responsive UI shows existing semesters as
configured and sends the remaining selection in one idempotent request.


## v2.8 term-specific academic setup

The owner approved the term-scoped hierarchy on 2026-12-25. Each Term links
Programs, their configured ProgramSemesters, and matching CurriculumModules.
Archived terms are read-only; deactivated links remain in history and are not
silently reactivated by bulk create or workbook import. The existing term
workbook derives setup links from explicit Placements and ModuleAssignments
rows. Preview counts show new and already-present links at all three levels,
and placement enrollment uses only active term curriculum links. The
responsive Academic setup page selects a Term, Program and ProgramSemester,
then adds every active matching catalog Module with one action.


## v2.9 people workbook imports

The owner approved the exact v2.9 proposal on 2026-12-25. Administrators can
preview, review, and confirm student roll-call workbooks on the Students page
and the timetable workbook on the Lecturers page. Student imports use explicit
term program/semester links and term-scoped roll numbers; optional email mapping
sheets reconnect people to their stable email identity on later imports.
Lecturer imports only create or reuse lecturer accounts and profiles. The
responsive previews show validation errors, warnings, proposed counts, and
staged rows before confirmation.


## v2.10 assessment plans and items

The owner approved [`v2.10-assessment-proposal.md`](v2.10-assessment-proposal.md)
on 2026-12-27. It sets the shared assessment-plan scope, cross-section item
consistency, role permissions, and mark limits. Generated artifacts follow the
approved proposal.


## v2.11 per-student late work

The owner clarified on 2026-12-29 that an assigned lecturer may grant one
currently enrolled student a revised deadline for a specific assessment item.
No automatic late penalty applies. Existing extension request/response shapes
and role permissions stay as contracted. Extension persistence and private file
handling remain gated by U07 retention/privacy policy; submission attachments
must be empty until file handling is approved.


## v2.12 late-work record

The owner approved a minimal audited extension record retained with the term's
assessment record. It stores the student, item, revised deadline, reason, and
granting actor. A student's task response uses `closes_at` for that student's
revised effective deadline. U07 remains open for private file handling,
recovery, and notification policies.
