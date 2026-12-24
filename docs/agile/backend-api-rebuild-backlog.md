# Backend API rebuild backlog

**Purpose:** Track the clean-room backend rebuild from requirements review through a frontend-ready API release. This is the execution tracker for [backend-rebuild-plan.md](backend-rebuild-plan.md).

**Status as of 2026-12-24:** Phases 00, 01 and 02 are complete. U01–U07 remain open with explicit interim scope, and dependent features stay gated. Phase 02’s logical entities, keys, constraints and state machines are recorded in [backend-logical-data-model.md](backend-logical-data-model.md). Phase 01’s conceptual ER, business entity catalog, lifecycle diagrams and paper walkthroughs are recorded in [backend-rebuild-domain-model.md](backend-rebuild-domain-model.md). A non-route Django/DRF scaffold and dependency lock exist in the parent project; no academic models, migrations or API operations have been implemented. Existing application code, API contracts, workflows, migrations and generated types are not to be ported. The master plan and rebuild-owned requirements are authoritative.

## Plan review

The rebuild plan has a strong clean-room safety direction: synthetic fixtures, a disposable database, no assumed historical migration, explicit manual publication, contract-first work, and phase gates. Its phases provide a useful sequence. The following are review clarifications for this clean start; they are not requests to align the new system with the old one.

| Review ID | Finding | Impact | Required resolution |
|---|---|---|---|
| R01 | Existing docs and `postman/specs/assess-matrix-v1.json` describe a different API, currently labeled `/api/v1/` and OpenAPI 0.42.0. | Reusing it would carry old operations and assumptions into the clean start. | Treat the existing contract as retired for rebuild purposes. Design a new API and version from this plan; choose its prefix and publish a new OpenAPI document in Phase 03. |
| R02 | Existing docs describe a different academic model and workflow from the rebuild proposal. | Old entities, routes and behavior could leak into the new design. | Use the rebuild plan’s Phase 00 decisions and Phase 01–03 artifacts only. Create new models and diagrams; do not reconcile by preserving legacy structure. |
| R03 | Existing docs include manual progression flows while the rebuild plan explicitly excludes promotion/progression endpoints and automatic advancement. | Accidental carryover would violate the rebuild scope. | Treat all existing progression flows as retired. Keep them out unless a new explicit requirement is approved during Phase 00. |
| R04 | Existing docs/code may contain multi-lecturer team behavior while the rebuild plan provisionally allows one active responsible lecturer and flags co-teaching under U03. | Old team behavior must not silently shape constraints. | Implement only the approved Phase 00 policy. Until confirmed, reject ambiguous multi-lecturer imports as the rebuild plan specifies. |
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
| B02.1 | 02 | Define logical entities, keys, state machines, provenance, audit history and deletion/archive rules. | B01.2 | Done — model reviewed against Phase 00/01 and synthetic examples in `backend-logical-data-model.md` |
| B02.2 | 02 | Resolve safe logical invariants for enrollment/roster derivation, mark uniqueness and precision, concurrency and publication overlap; record gates where institutional policy is required. | B02.1, B00.3 | Done — U02/U04/U05/U06 gates and safe interim invariants are explicit in the model |
| B03.1 | 03 | Author and approve a new OpenAPI baseline from scratch: operations, schemas, roles, errors, examples, filters, pagination, idempotency and revision behavior. Do not copy the existing spec as a starting contract. | B02.2 | Pending |
| B03.2 | 03 | Specify physical schema, MySQL constraints/indexes, migration isolation and historical-data decision. | B02.2 | Pending |
| B03.3 | 03 | Generate TypeScript types from approved schema and establish contract tests against actual DRF responses; align Postman collection. | B03.1 | Pending |
| B04.1 | 04 | Establish the Django/DRF project foundation under `assess_matrix_backend/`, with environment settings and dependency locks. Add health operations, API error envelopes and authentication only after their contracts are approved. | B03.3 | Pending — scaffold and lock already exist; dependency installation evidence remains pending |
| B04.2 | 04 | Implement custom account model, authentication/session behavior, role/object permissions, account lifecycle and audit operations from the contract. | B04.1, B03.3 | Pending |
| B05.1 | 05 | Implement academic calendars, program/semester configuration and module catalog/mappings per approved model. | B04.2 | Pending |
| B06.1 | 06 | Implement period placement, deterministic offering/roster derivation, teaching assignments/teams and historical-safe corrections. | B05.1 | Pending |
| B07.1 | 07 | Implement approved enrollment/setup import preview, validation, confirm, idempotent receipt and audit. | B06.1, B03.1 | Pending |
| B08.1 | 08 | Implement assessment plans/categories/items, budget invariants and version/state transitions. | B06.1, B03.1, B00.3 | Pending |
| B09.1 | 09 | Implement student submissions, immutable versions, scoped extensions and private attachment lifecycle if retained in agreed scope. | B08.1, B00.3 | Pending |
| B10.1 | 10 | Implement direct mark entry/markbook, revision conflicts, audit and released feedback according to the approved mark contract. | B08.1, B09.1, B03.1 | Pending |
| B11.1 | 11 | Implement result readiness, review/return, verification, locking, frozen snapshots, explicit publication and authorized reports. | B10.1, B00.3 | Pending |
| B12.1 | 12 | Implement deterministic student/class analytics with explicit denominators and authorization after the mark model is settled. | B10.1, B11.1 | Pending |
| B13.1 | 13 | Implement inbox/outbox and background delivery only after event, privacy and provider policies are approved; human action remains required for publication. | B09.1, B11.1, B00.3 | Pending |
| B14.1 | 14 | Run end-to-end role workflows, MySQL migration/concurrency/access tests, schema drift checks, security/performance checks and backup/restore rehearsal. | B04.1–B13.1 | Pending |
| B15.1 | 15 | Publish release evidence, operational/API documentation, deferred scope and frontend integration backlog from the verified contract. | B14.1 | Pending |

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

## Immediate next steps

1. Begin Phase 03 with a physical MySQL schema specification and fresh-migration boundary.
2. Draft a new OpenAPI document from the clean-room requirements, defining operations, roles, permissions, errors and examples before any API implementation.
3. Keep unresolved U04/U05/U06 policy-dependent operations explicitly gated; generate TypeScript types only from the approved contract.

