# Backend API rebuild backlog

**Purpose:** Track the clean-room backend rebuild from requirements review through a frontend-ready API release. This is the execution tracker for [backend-rebuild-plan.md](backend-rebuild-plan.md).

**Status as of 2027-01-01:** Approved ungated backend scope implemented through Phase 13; Phase 14 synthetic verification passes (94 MySQL, 89 SQLite, 5 MySQL-only skips, 104 subtests). Phase 15 handoff prepared; policy-dependent features and production/frontend acceptance remain open. See [release handoff](backend-release-handoff.md) for evidence, limitations and the next integration backlog. The legacy backend and actual academic database remain outside this test.

## Plan review

The rebuild plan has a strong clean-room safety direction: synthetic fixtures, a disposable database, no assumed historical migration, explicit manual publication, contract-first work, and phase gates. Its phases provide a useful sequence. The following are review clarifications for this clean start; they are not requests to align the new system with the old one.

| Review ID | Finding | Impact | Required resolution |
|---|---|---|---|
| R01 | Existing docs and `postman/specs/assess-matrix-v1.json` describe a different API, currently labeled `/api/v1/` and OpenAPI 0.42.0. | Reusing it would carry old operations and assumptions into the clean start. | Treat the existing contract as retired for rebuild purposes. Design a new API and version from this plan; choose its prefix and publish a new OpenAPI document in Phase 03. |
| R02 | Existing docs describe a different academic model and workflow from the rebuild proposal. | Old entities, routes and behavior could leak into the new design. | Use the rebuild plan’s Phase 00 decisions and Phase 01–03 artifacts only. Create new models and diagrams; do not reconcile by preserving legacy structure. |
| R03 | Existing docs include manual progression flows while the rebuild plan explicitly excludes promotion/progression endpoints and automatic advancement. | Accidental carryover would violate the rebuild scope. | Treat all existing progression flows as retired. Keep them out unless a new explicit requirement is approved during Phase 00. |
| R04 | Existing schema/code currently allows only one active lecturer per offering, while the owner now allows co-teaching. | Do not silently pick a lecturer or hide multiple lecturer assignments; make the group visible and follow the approved role policy. | v2.3 must update assignment constraints and import preview visibility; co-teaching edit/submit authority remains U03. |
| R05 | Existing product docs and code may describe weighted contributions/raw maxima while the rebuild plan specifies direct marks against allocated marks. | Old calculations or schemas could persist unintentionally. | Use the rebuild plan’s direct-mark model; finalize precision, rounding and missing/absent/excused policy through U04/U05 before affected slices. |
| R06 | Existing API/import flows differ from the plan’s term workbook setup and scoped lecturer markbook. | Existing file formats and semantics are not a valid baseline. | Specify fresh workbook schemas and corresponding API operations in the new contract. Retain only requirements explicitly stated by the rebuild plan. |
| R07 | Existing docs contain institutional policies and feature decisions that may conflict with U01–U07. | Treating old decisions as confirmed would introduce unapproved behavior. | Phase 00 owns a new decision register. Re-confirm every policy needed by the rebuild; carry no prior confirmation forward automatically. |
| R08 | Existing repository contains code, migrations, generated types, tests and UI coupled to the current backend. | Reuse would undermine the clean start and couple new work to the legacy backend. | Keep implementation under `assess_matrix_backend/` with new migrations and synthetic fixtures. Existing files are not a source dependency and are not part of this backend implementation scope. |

**Review disposition:** The user has clarified that this is a clean start. The rebuild plan is the initial product direction; legacy files are not constraints. Phase 00 must confirm the plan’s own unresolved U01–U07 decisions and scope, then Phase 01–03 creates new artifacts. No existing OpenAPI operation is carried forward without an explicit new decision and a fresh contract entry.

## Status legend

- **Pending** — not started or no evidence recorded.
- **In progress** — active work exists, with owner and scope recorded.
- **Blocked** — a named decision or dependency prevents this item; unrelated work continues.
- **Done** — acceptance criteria pass and evidence is linked. A checked box without evidence is not done.

No dates or owners are assigned. Add them when work is actually scheduled. Keep backlog item IDs stable for issue, test, commit and release traceability.

## Ordered backlog

| ID | Phase | Work item | Depends on | Status |
|---|---:|---|---|---|
| B00.1 | 00 | Record the clean-room boundary, implementation destination, repository reference point and disposable-database plan; legacy implementation behavior is not a requirement. | — | Done — `backend-rebuild-requirements.md`; owner approval and closeout commit `c6e6279` |
| B00.2 | 00 | Create a rebuild-owned requirements and decision register from the plan’s agreed decisions and U01–U07. Mark existing docs/contracts as legacy and non-authoritative for this rebuild. | B00.1 | Done — requirements baseline approved; closeout commit `c6e6279` |
| B00.3 | 00 | Confirm or explicitly scope identity source, account lifecycle, program/semester mappings, co-teaching, mark precision, missing/absent/excused behavior, correction route, privacy/retention and historical-data scope. | B00.2 | Done — safe scope recorded; institutional answers remain open and gated |
| B00.4 | 00 | Record clean-room acceptance scenarios, explicit exclusions, synthetic fixtures, database safety and no-reuse rule for code, migrations, contracts or generated types. New implementation destination is `assess_matrix_backend/`. | B00.2 | Done — synthetic scenarios and boundaries approved 2026-12-24 |
| B01.1 | 01 | Produce conceptual domain model and lifecycle diagrams from the clean-room requirements and Phase 00 safe scope. | B00.2–B00.4 | Done — reviewed against the owner-provided mindmap and requirements; `c6e6279` |
| B01.2 | 01 | Walk through two terms, changed roll/program/section, repeated semester, shared module, lecturer change and frozen result history. | B01.1 | Done — synthetic cases reviewed on paper; U02/U03 constraints recorded; `c6e6279` |
| B02.1 | 02 | Define logical entities, keys, state machines, provenance, audit history and deletion/archive rules. | B01.2 | Done — model reviewed against Phase 00/01 and synthetic examples; `66c2db8` |
| B02.2 | 02 | Resolve safe logical invariants for enrollment/roster derivation, mark uniqueness and precision, concurrency and publication overlap; record gates where institutional policy is required. | B02.1, B00.3 | Done — U02/U04/U05/U06 gates and safe interim invariants documented; `66c2db8` |
| B03.1 | 03 | Author and approve a new OpenAPI baseline from scratch: operations, schemas, roles, errors, examples, filters, pagination, idempotency and revision behavior. Do not copy the existing spec as a starting contract. | B02.2 | Done — clean-room v2 baseline and amendments through v2.9 approved by owner 2026-12-25 |
| B03.2 | 03 | Specify physical schema, MySQL constraints/indexes, migration isolation and historical-data decision. | B02.2 | Done — physical names/types/index proposal and fresh-database/no-transfer boundary in `backend-physical-schema.md`; database verification remains a later implementation check |
| B03.3 | 03 | Generate TypeScript types from the approved schema, establish contract-test cases/fixtures, and align Postman with the new contract. Verify actual DRF responses against these contracts as each operation is implemented in Phases 04–15. | B03.1 | Done — generated outputs and structural/example checks pass; live DRF response checks remain per implementation slice |
| B04.1 | 04 | Establish the Django/DRF project foundation under `assess_matrix_backend/`, with environment settings and dependency locks. Add contracted health operations and API error envelopes; validate each implemented response against OpenAPI. | B03.1–B03.3 | Done — SQLite test DB and configured fresh MySQL migrations applied; Django checks and migration drift check pass; 16 actual response tests pass |
| B04.2 | 04 | Implement custom account model, authentication/session behavior, role/object permissions, account lifecycle and audit operations from the contract. | B04.1, B03.3 | Done — account/profile/role/preference/session/idempotency/audit models; auth, account, audit and lifecycle routes contract-tested; U01/U07 gated as approved; 2026-12-24 |
| B05.1 | 05 | Implement academic calendars, program/semester configuration and module catalog/mappings per approved model. | B04.2 | Done — v2.2 and v2.7 approved; catalog routes include atomic bulk program-semester creation; 11 focused catalog contract tests pass under SQLite; no schema migration required |
| B06.1 | 06 | Implement term placement, deterministic offering/roster derivation and scoped teaching assignment history. | B05.1 | Done — contract-tested routes, CS A/B and unsplit CT/CST cohorts, assignment history, MySQL migrations and direct synthetic MySQL concurrency evidence; 2026-12-24 |
| B06.2 | 06 | Enable audited term placement corrections, including revision history and authority checks, after U06 is approved. | B06.1, U06 | Blocked — correction authority and history policy unresolved; route returns documented `policy_gate` |
| B07.1 | 07 | Implement approved enrollment/setup import preview, validation, confirm, idempotent receipt and audit. | B06.1, B03.1 | Done for approved v2.3/v2.8 — roster derivation/idempotent confirmation verified on SQLite and disposable MySQL; concurrent identical replay and competing stale preview tests pass with one atomic receipt and no partial writes. |
| B07.2 | 07 | Implement the approved v2.9 student roll-call and lecturer timetable preview/confirm flow in the Students and Lecturers screens. | B07.1, B03.1 | Done for approved v2.9 — student/lecturer import and roster reconciliation verified in both DB suites; no real workbook used. Dedicated people-import concurrency beyond existing tests remains a prospective stress check. |
| B08.1 | 08 | Implement the approved shared assessment plans/categories/items, budget invariants, workbook setup, and version/state transitions. | B06.1, B03.1, B00.3 | Done for approved v2.10 — assessment plans, categories, items, workbook, state/revision and budget guards pass both DB suites and four-role lifecycle. |
| B09.1 | 09 | Implement student submissions, immutable versions, scoped extensions and private attachment lifecycle if retained in agreed scope. | B08.1, B00.3 | Done for ungated safe scope — published tasks, online/hybrid/in-person validation, text/URL versions, scoped extensions, deadlines and authorization tested on both databases; private attachments remain blocked by U07. |
| B10.1 | 10 | Implement direct mark entry/markbook, revision conflicts, audit and released feedback according to the approved mark contract. | B08.1, B09.1, B03.1 | Done for safe scope — direct grade/markbook preview-confirm, revisions, audit and released feedback verified. U05 missing/absent/excused remain distinct and nonnumeric pending policy. |
| B11.1 | 11 | Implement result readiness, review/return, verification, locking, frozen snapshots, explicit publication and authorized reports. | B10.1, B00.3 | Done for safe scope — scope/readiness, review/return, verification/lock, immutable snapshots, explicit publication, PDF/XLSX and overlapping publication race verified. U05/U06 correction and supersession remain gated. |
| B12.1 | 12 | Implement deterministic student/class analytics with explicit denominators and authorization after the mark model is settled. | B10.1, B11.1 | Done for approved deterministic safe scope — released direct marks, comparable class sample, private targets and access checks verified. |
| B13.1 | 13 | Implement inbox/outbox and background delivery only after event, privacy and provider policies are approved; human action remains required for publication. | B09.1, B11.1, B00.3 | Done for private inbox/outbox safe scope — event rollback, retry/idempotency, deadline boundaries and device-digest registration verified; external notification providers remain disabled under U07. |
| B14.1 | 14 | Run end-to-end role workflows, MySQL migration/concurrency/access tests, schema drift checks, security/performance checks and backup/restore rehearsal. | B04.1–B13.1 | Verified for safe scope — 94 MySQL/89 SQLite pass, 104 subtests; synthetic two-term workflow, backup/restore, concurrency, security/dependency and 50/200/500 import benchmarks. Private-file recovery and live/production verification not completed. |
| B15.1 | 15 | Publish release evidence, operational/API documentation, deferred scope and frontend integration backlog from the verified contract. | B14.1 | Locally verified — release handoff, generated route/data dictionary, separate Docker image build/non-root health and PDF smoke, independent browser QA and frontend backlog prepared. Hosted CI, production acceptance and policy approvals remain pending. |

## Traceability and phase evidence

For every item, record links in the following form:

| Field | Value |
|---|---|
| Backlog item | `Bxx.x` |
| Requirement / decision | Document heading or decision ID |
| OpenAPI operation(s) | Operation ID(s), or `N/A — design item` |
| Acceptance evidence | Test name/report and environment |
| Change evidence | Commit / PR / review reference |
| Status and date | Current status; date evidence was checked |
| Known limitation | Explicitly scoped remaining issue, if any |

Phase exit requires all included items to be Done or explicitly moved out of scope, contract/docs updated, targeted checks recorded, and no unresolved blocker hidden as an assumption. This project’s current engineering instructions require contract approval before each implementation slice, generated TS types, and tests of actual DRF responses against the contract.

## Phase 03 closeout

| Evidence | Artifact / check |
|---|---|
| Physical names, FK relationships, unique/check/index proposals and transaction-only invariants | `backend-physical-schema.md` (B03.2 design complete; MySQL verification remains in implementation) |
| New versioned API paths, request/response schemas, role metadata, security transports, common errors, pagination, revision and idempotency headers | `contracts/openapi.json` (B03.1 approved baseline) |
| Generated client declarations and operation coverage | `contracts/api.d.ts`, `contracts/operation-inventory.json` |
| Success/validation/permission/conflict case matrix and synthetic workbook/PDF payloads | `contracts/contract-cases.json`, `contracts/fixtures/` |
| Matching requests and examples | `contracts/assess-matrix-v2.postman_collection.json` |
| Reproducible structural, schema, example, and artifact-parity check | `python3 assess_matrix_backend/contracts/validate_contract.py` |

**Phase 03 closeout:** the owner approved `contracts/openapi.json` v2.0, the v2.1 account revision amendment, the v2.2 catalog revision amendment and the v2.3 email/import amendment on 2026-12-24. B03.1–B03.3 are Done; subsequent changes must be versioned and regenerated through the contract script. Implemented responses are checked against OpenAPI.

**Phase 04 closeout evidence:** the configured MySQL database was confirmed to have no tables before migration. Initial account/audit migrations and framework migrations applied successfully. Database-backed checks passed. The account create/import behavior was later amended by approved v2.3; import provisioning is implemented in Phase07. U07 password recovery remains gated.

**Phase 05 closeout evidence:** v2.2 is owner-approved and generated from `contracts/generate_contract.py`. The `academics.0001_initial` migration creates the six catalog tables with uniqueness/date constraints and revision fields, and is applied on the clean-room MySQL database. All 24 health/account/catalog tests pass against actual DRF responses; tests cover idempotency, revisions, exact date bounds and term overlap, configurable CST/CS/CT mappings, role permissions, filters and a two-query paginated list. Migration drift, OpenAPI validation, Python compilation and `git diff --check` pass. No delete routes, promotion behavior or inferred curriculum mappings were added. Phase 06 safe scope is complete; U06 correction remains gated as B06.2.



**Phase 06 closeout evidence:** Term placement, offering, roster and assignment operations are implemented in `academics/enrollment_api.py`. Phase07 amended assignment uniqueness from one active lecturer per offering to one active row per lecturer/offering, allowing co-teaching. Exact-section and cohort-scoped roster behavior remains covered. B06.1 is Done. B06.2 remains blocked until U06 policy approval; it does not block subsequent work.

**Phase 07 implementation evidence:** The owner approved v2.3 identity/import behavior, v2.8 term-specific academic setup, and v2.9 people workbook imports. The v1.1 academic workbook validates exact columns and active mappings; the v2.9 roll-call/timetable imports validate source rows, email mappings, account/profile state, active term mappings and placement snapshots. Confirmation is atomic, idempotent, audited and replayable. People imports create or reuse accounts/profiles and student placements without creating teaching assignments. Contract artifacts generate and validate at 132 operations, 211 schemas, 132 cases and 132 Postman requests. Four focused v2.9 SQLite DRF response-contract tests pass; the combined academic/people import test run passes 10 tests, and mobile TypeScript checking passes. Migrations 0001–0008 are marked applied on the local clean-room MySQL database. MySQL transaction/lock behavior remains pending. Keep rollout benchmarks and MySQL verification under Phase 14.

**Phase 08 implementation evidence:** The owner-approved v2.10 contract now has shared term/curriculum-module plans, reusable categories, section-scoped items, revisions, permissions and an assessment-only workbook. The workbook requires explicit program, semester and module keys, exact existing sections, and active mappings. Preview only stores batch evidence; confirmation revalidates the digest, revision, mappings, categories, budgets and item consistency before atomic draft writes. Five focused SQLite tests exercise contract-shaped responses, co-teacher plan access, administrator-only activation, item lifecycle and section visibility, two-decimal rejection, workbook preview/confirm, replay, Student Affairs confirmation and stale-import conflict. All 57 backend tests pass on SQLite with one MySQL-only test skipped. `makemigrations --check --dry-run`, contract generation/validation at 134 operations and 223 schemas, and `git diff --check` pass. Migration 0009 and assessments.0001 are applied on the configured MySQL database. A MySQL-backed Django test run could not create the isolated `test_am_db` database because the configured account lacks `CREATE DATABASE`; transaction/lock verification remains outstanding.

**Phase 09 implementation evidence:** v2.12 describes student task, submission, submission directory/version history and per-student extension operations. The implementation stores text/URL payloads in sequential versions, enforces active enrollment and item windows, replays identical idempotency keys without duplicate versions, scopes lecturer reads to assigned offerings, and applies audited revised deadlines to one student/item. Student task `closes_at` reflects the student's effective deadline. Thirteen focused SQLite DRF response-contract tests pass; the full backend suite passes 70 tests with one skip. Migrations `submissions.0001_initial` and `0002_assessmentextension` are applied to configured MySQL, and migration drift is clear. Private file operations remain U07-gated.

**v2.6 module catalog import preview:** Added Admin-only preview, history, detail and atomic confirmation for a single-sheet `.xlsx` (`Modules`: `code`, `name`, `semester_number`). Imports upsert modules by normalized code; preview writes nothing, errors prevent confirmation, revisions and active curriculum semester rules are rechecked at confirmation, omitted modules are retained, and curriculum links are never created. Contract generation and validation pass (117 operations, 178 schemas, 117 cases and 117 Postman requests); mobile TypeScript checking passes. SQLite academic tests pass (23 tests, 1 MySQL-only skip), including two actual module import API checks against contract schemas. `makemigrations --check --dry-run` reports no model drift. The configured MySQL service is unavailable in this environment, so its migration/transaction check remains outstanding.

**v2.4 module-semester implementation evidence:** The owner approved the exact amendment in `contracts/v2.4-proposal.md`. Module responses and writes now include `semester_number`; active curriculum mappings must match it. OpenAPI validation passes with 113 operations, 168 schemas, 113 contract cases and 113 Postman requests. SQLite-backed academic checks pass (21 tests, one MySQL-only skip); migration backfill was exercised against a module with one active semester mapping. `makemigrations --check --dry-run` reports no model drift. The configured MySQL target remains unavailable in this environment.
