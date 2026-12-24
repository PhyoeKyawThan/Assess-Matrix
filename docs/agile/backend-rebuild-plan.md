# Assess Matrix — Backend rebuild master development plan

**Status:** Phase 02 logical relational design in progress. Phases 00 and 01 are complete; institutional policies U01–U07 remain open and scoped.
**Branch:** `feat/backend-rebuild`
**Baseline:** `feat/backend-rebuild` includes `feat/core-excel-global-entry` through merge commit `95b23f6` (24 December 2026). The rebuild uses only its clean-room requirements, not the legacy implementation as a design source.
**Scope:** Backend, database, REST API, local verification and deployment readiness. Frontend changes are deferred until backend acceptance.
**Strategy:** Build new Django/DRF code under `assess_matrix_backend/` with a new database and migration history. Do not reuse or port existing application logic, workflows, models, migrations, routes or generated types. Never apply rebuild migrations to the legacy database. Historical data transfer is out of scope unless separately designed, rehearsed and approved.

## 1. Agreed product decisions

- An academic year contains Term 1 and Term 2 with independently defined dates.
- Every term's Excel workbook is the authoritative source for enrollment. No promotion, automatic semester advancement, graduation eligibility or automated pass/fail rules.
- Use a permanent student code and lecturer code; a student's roll number, program, semester and optional section belong to their term placement.
- Support CST, CS and CT as configurable programs. Semester ranges and actual transitions are defined by the university; do not assume which program uses semesters 1–8 or 1–10.
- Derive class offerings and module rosters from term, program, semester, curriculum and section. Blank section represents an unsplit cohort, never a wildcard.
- Share assessment category names and allocations for sections of the same curriculum module in the same term. Lecturer assignments can differ.
- Lecturers enter marks directly against each item's allocated marks. There is no separate raw maximum, weighting formula or contribution conversion. A zero is a graded value, and missing is ungraded.
- Admin or Student Affairs explicitly triggers official publication. Activity scheduling and reminders must never publish official results.
- One local Excel workbook per term for setup, with optional assessment setup sheets. Lecturer marks use scoped templates during the term. Google Sheets and AI-generated insights are deferred.
- Preserve historical placements, roster evidence, marks, result snapshots and publication history. Do not read user-supplied university files during implementation; use generated fixtures.
- Backend API is the contract for later frontend work; do not modify the existing mobile/web client during this plan.
- Each phase is completed, locally tested, documented and committed before moving forward; no PR approval gate.

### University decisions and safe provisional behavior

| ID | Decision still to confirm | Interim behavior / phase dependency |
| --- | --- | --- |
| U01 | Permanent student and lecturer identifiers, account lifecycle and whether an account may hold multiple active roles | Require stable external codes; do not infer identity from roll number, email or name. Do not assume permission union across multiple roles. |
| U02 | Actual program/semester mappings, common modules, split groups and elective exceptions | Configure explicit curriculum mapping for each program/semester; no inferred progression or cross-program roster. Require an explicit rule for electives before supporting them (05–07). |
| U03 | Co-teaching same classroom and who can edit/submit | Model assignments separately; provisionally allow one active responsible lecturer per offering. Reject ambiguous multi-lecturer imports; do not silently choose one. Revisit before enabling co-teaching (06/10/11). |
| U04 | Required assessment categories, total allocations, item consistency and marks precision | Use explicit authorized shared plan, configurable categories, direct decimal marks. Items may have section-specific dates; confirm whether names/structure must be identical too. Choose precision and rounding in 02–03; never silently round. |
| U05 | Missing, absent, excused and late work policies | Record distinct states, block official result submission for unresolved cases. No automatic conversion to zero or penalty (08–11). |
| U06 | Verification, official report scope and corrections after locking/publication | Lecturer submits, Student Affairs verifies/locks, Admin or Student Affairs publishes. Block changes to frozen evidence; document approved correction/supersession route before enabling it (11). |
| U07 | Retention, privacy, recovery contact and external notification policy | Minimize data, private attachments, local synthetic tests, disable external delivery by default until policy/configuration confirmed (04/09/13–15). |

Phase 00 records confirmed answers and explicit temporary scope boundaries. Unresolved policies only block features that depend on them; the core design and independent implementation can continue. Do not invent rules or mark a policy confirmed on the user's behalf.

## 2. Target academic data model

Conceptual relationship:

```mermaid
flowchart TD
  Y[Academic year] --> T[Term]
  T --> E[Term enrollment]
  T --> O[Module offering]
  P[Program and semester] --> E
  P --> C[Curriculum module]
  C --> O
  E --> R[Module enrollment]
  O --> R
  O --> A[Teaching and assessments]
  R --> M[Direct student marks]
  A --> M
  M --> S[Verified and published results]
  M --> I[Performance analytics]
```

Logical proposal (identifiers are internal PKs unless noted; exact physical fields and choices are finalized in phases 02–03).

### Academic identity and placement

```mermaid
erDiagram
    USER ||--o| STUDENT : profile
    USER ||--o| LECTURER : profile
    ACADEMIC_YEAR ||--o{ TERM : contains
    PROGRAM ||--o{ SEMESTER : defines
    STUDENT ||--o{ TERM_ENROLLMENT : records
    TERM ||--o{ TERM_ENROLLMENT : contains
    SEMESTER ||--o{ TERM_ENROLLMENT : places
```

| Entity | Core fields | Constraints / purpose |
| --- | --- | --- |
| User | id, login_id, password_hash, role, active, email, display_name | Unique normalized login; four roles; use Django password hashing, never return password hash. |
| Student | id, user_id, student_code | One account per profile; permanent unique student_code. |
| Lecturer | id, user_id, lecturer_code | One account per profile; permanent unique lecturer_code. |
| AcademicYear | id, label, start_date, end_date | Unique label, ordered dates. |
| Term | id, academic_year_id, number, start_date, end_date, setup_revision | Unique(year,number), number 1/2, dates within year and non-overlapping. Draft term allowed until import. |
| Program | id, code, name, enabled | Unique code; configured CST/CS/CT; no hard-coded duration. |
| Semester | id, program_id, number | Unique(program,number), positive configured number. |
| TermEnrollment | id, student_id, term_id, semester_id, roll_number, section, status | Unique(student,term); program derives from semester; roll uniqueness within university-defined cohort (proposed term/semester/section); normalize codes, preserve leading zeros. |

### Curriculum, teaching and rosters

```mermaid
erDiagram
    MODULE ||--o{ CURRICULUM_MODULE : maps
    SEMESTER ||--o{ CURRICULUM_MODULE : includes
    CURRICULUM_MODULE ||--o{ MODULE_OFFERING : offers
    TERM ||--o{ MODULE_OFFERING : contains
    MODULE_OFFERING ||--o{ MODULE_ASSIGNMENT : assigns
    LECTURER ||--o{ MODULE_ASSIGNMENT : teaches
    MODULE_OFFERING ||--o{ MODULE_ENROLLMENT : contains
    TERM_ENROLLMENT ||--o{ MODULE_ENROLLMENT : generates
```

| Entity | Core fields | Constraints / purpose |
| --- | --- | --- |
| Module | id, code, name, active | Stable catalog code; if official code is not globally unique, decide explicit catalog namespace in 02. |
| CurriculumModule | id, module_id, semester_id | Unique(module,semester); semester determines program. Retire mappings rather than mutating historical evidence. |
| ModuleOffering | id, term_id, curriculum_module_id, section, status | Unique(term,curriculum_module,section); canonical empty string for unsplit. |
| ModuleAssignment | id, offering_id, lecturer_id, assigned_at, ended_at | Unique identity for assignment; enforce one active responsible assignment per offering transactionally; retain assignment history. |
| ModuleEnrollment | id, offering_id, term_enrollment_id, status | Unique(offering,term_enrollment); same term, semester and section; no mixed split/unsplit cohort. Preserve dependent records during corrections. |

A lecturer may teach multiple offerings. Lecturer ID does not belong on Module or AssessmentPlan. Offerings preserve stable class identity even if a lecturer changes.

### Assessments, submissions and direct marks

```mermaid
erDiagram
    TERM ||--o{ ASSESSMENT_PLAN : contains
    CURRICULUM_MODULE ||--o{ ASSESSMENT_PLAN : receives
    ASSESSMENT_PLAN ||--o{ PLAN_CATEGORY : allocates
    ASSESSMENT_CATEGORY ||--o{ PLAN_CATEGORY : classifies
    PLAN_CATEGORY ||--o{ ASSESSMENT_ITEM : bounds
    MODULE_OFFERING ||--o{ ASSESSMENT_ITEM : schedules
    MODULE_ENROLLMENT ||--o{ STUDENT_MARK : receives
    ASSESSMENT_ITEM ||--o{ STUDENT_MARK : grades
```

```mermaid
erDiagram
    MODULE_ENROLLMENT ||--o{ SUBMISSION : submits
    ASSESSMENT_ITEM ||--o{ SUBMISSION : accepts
    SUBMISSION ||--o{ SUBMISSION_VERSION : versions
    SUBMISSION_VERSION ||--o{ ATTACHMENT : contains
    MODULE_ENROLLMENT ||--o{ EXTENSION : receives
    ASSESSMENT_ITEM ||--o{ EXTENSION : extends
    STUDENT_MARK ||--o{ MARK_REVISION : audits
```

| Entity | Core fields | Constraints / purpose |
| --- | --- | --- |
| AssessmentCategory | id, code, name, active | Unique category code; use a reusable catalog. |
| AssessmentPlan | id, term_id, curriculum_module_id, total_marks, state, revision | Unique(term,curriculum_module); shared by sections; draft then active; protected after dependent grades. |
| PlanCategory | id, assessment_plan_id, category_id, allocated_marks | Unique(plan,category), positive allocations; sum equals plan total on activation. |
| AssessmentItem | id, plan_category_id, offering_id, item_code, name, allocated_marks, mode, opens_at, closes_at, state | Unique(offering,item_code); category plan and offering must match term/curriculum; positive allocation; per-offering/category sum ≤ category budget, equals budget before final result submission. |
| StudentMark | id, module_enrollment_id, assessment_item_id, obtained_marks, grading_status, feedback, released_at, revision | Unique(enrollment,item); same offering; decimal mark 0 ≤ obtained ≤ allocated; ungraded has null mark. |
| MarkRevision | id, student_mark_id, actor_id, before, after, created_at, reason | Immutable audit of edits/releases; prevent stale concurrent overwrites. |
| Submission | id, module_enrollment_id, assessment_item_id, state | Unique(enrollment,item); same offering; student owns submission. |
| SubmissionVersion | id, submission_id, version_no, submitted_at, text, url, request_key | Unique(submission,version_no) and request replay key; immutable version. |
| Attachment | id, submission_version_id, storage_key, checksum, byte_count, media_type, scan_state | Private storage; media/content validation, quarantine pending scan. |
| Extension | id, module_enrollment_id, assessment_item_id, deadline, actor_id, reason | Unique(enrollment,item); validate dates and scope. |

Example direct allocation: plan 40, Assignments 10 (5+5), Practical 15 (5+10), Tutorials 10 (5+5), Quiz 5. Marks 4+5+4+8+3+4+5 = 33 out of 40. No weighting factor. A student with 9 of 10 graded marks and 40 planned marks has current achievement 90% and earned progress 22.5%. Ungraded marks are null, not silently zero.

### Results, publication and operational records

```mermaid
erDiagram
    MODULE_OFFERING ||--o{ RESULT_SHEET : reviews
    RESULT_SHEET ||--o{ RESULT_SNAPSHOT : freezes
    MODULE_ENROLLMENT ||--o{ RESULT_SNAPSHOT : identifies
    PUBLICATION ||--o{ PUBLICATION_ENTRY : includes
    RESULT_SNAPSHOT ||--o{ PUBLICATION_ENTRY : references
```

| Entity | Core fields | Constraints / purpose |
| --- | --- | --- |
| ResultSheet | id, offering_id, version, state, submitted_by, verified_by, locked_at, revision | Unique(offering,version); explicit state transitions; only one current review version. |
| ResultSnapshot | id, result_sheet_id, module_enrollment_id, immutable_mark_evidence, total_obtained, total_allocated, created_at | Unique(sheet,enrollment); frozen display identity, plan/category/item evidence, marks and totals; no recomputation from mutable live data after locking. |
| Publication | id, term_id, scope, state, revision, published_by, published_at, idempotency_key | Explicit actor action; published_at is event time, never a schedule; immutable manifest after publication. |
| PublicationEntry | id, publication_id, result_snapshot_id | Unique(publication,snapshot); one applicable student/module result per publication scope; prevent overlaps unless authorized supersession policy exists. |
| ImportBatch | id, kind, target_term_key, actor_id, file_digest, preview_digest, base_revision, expires_at, state, staged_changes | Short-lived preview with actor/scope binding and normalized intended changes; no academic row writes at preview; protect private data and expire staging. |
| ImportReceipt | id, import_batch_id, confirmed_by, confirmed_at, counts, digest | One per committed batch; idempotent replay returns same receipt. |
| Notification | id, recipient_id, event_type, event_key, created_at, read_at | Unique(recipient,event_key); private inbox. |
| DeliveryRecord | id, notification_id, channel, status, attempts, next_attempt_at, provider_ref | Idempotent channel delivery, retry/backoff; no marks in push/email content. |
| AuditEvent | id, actor_id, action, target_type, target_id, event_at, metadata | Append-only; redact credentials and avoid raw workbook/attachment retention. |

### Physical model rules to finalize

- Use InnoDB, utf8mb4, named DB constraints, UTC timestamps with Asia/Yangon presentation; ISO date values for academic dates and timezone-aware activity dates.
- Choose consistent BigAutoField or UUID strategy in Phase 03. Use stable public codes for Excel references, never raw database IDs in staff templates.
- Use DecimalField with an agreed scale/capacity (proposed 2 decimal places, subject to U04); reject excess precision. Store exact marks; round only displayed percentages using documented policy. Define HTTP decimal representation consistently (proposed strings).
- Index term + semester + section, offering + active assignment, enrollment + item, result state + offering, notification recipient + created_at; check actual query plans and avoid duplicated indexes.
- Use restrictive FK deletion for academic evidence. Deactivate/archive referenced master records. Allow cleanup only for unreferenced drafts and expired operational staging under retention policy.
- Enforce row-local checks and uniqueness in DB. Enforce cross-table/class membership, allocation sums, date overlap, optimistic revisions and state transitions in services with atomic transactions and row locking. Test MySQL locking and case/collation behavior; SQLite alone is insufficient.
- Prevent historical catalog renames or curriculum changes from altering frozen reports. Store snapshot display values and reconcile migration/export.
- One current placement per student per term. Re-import identical data is a no-op; omission does not delete existing records. Corrections involving dependent work require explicit supported action, otherwise return conflict.

## 3. API contract and workflows

Base path proposed /api/v2/ because the direct-mark and term model changes are breaking. Keep the previous API/client on its preserved branch. Final OpenAPI document, schemas, roles, status codes and operation IDs are baselined in 03 and maintained per phase.

API conventions: JSON, paginated lists with allowed filters, immutable IDs in API paths, server-side scope before pagination, 400 validation (field/sheet/row detail), 401 unauthenticated, 403 forbidden role, 404 inaccessible or missing scoped object, 409 state/revision conflict, 413 oversized uploads, 429 rate-limited. Machine-readable error code, message and field details. Use consistent revision/If-Match or explicit expected_revision for mutable records. Confirm/retry endpoints receive scoped idempotency keys. API transactions never depend on UI validation.

| Role | Authority |
| --- | --- |
| Admin | Accounts and term setup, curriculum/assignments, authorized shared plan management, publication confirmation. |
| Student Affairs | Academic record review/authorized corrections, verify/lock results, publication confirmation and official exports. Exact setup-write scope finalized in 00. |
| Lecturer | Assigned offerings only; rosters, activities, submissions, markbooks, feedback and result submission. No access to other sections or unpublished official results outside their scope. |
| Student | Own placements/classes, available assessment tasks, own submissions, released marks/feedback, personal analytics and published official results. |

### API inventory (proposed route groups)

Paths below are relative to the base prefix. CRUD methods are only implemented where allowed by the permission/state matrix. No generic destructive delete for protected academic records.

| Domain | Operations |
| --- | --- |
| Accounts | POST auth/login, refresh, logout, password-reset/request, password-reset/confirm; GET me; PATCH me/preferences; GET/POST/PATCH users; activation/deactivation actions. |
| Academic setup | GET/POST/PATCH academic-years, terms, programs, semesters, modules, curriculum-modules; GET students, lecturers, term-enrollments; controlled placement correction action. |
| Teaching | GET module-offerings, offerings/{id}/roster, me/offerings; POST offerings/{id}/assignments; controlled end/reassign action; GET assignment history. |
| Global import | GET academic-imports/template?year=&term=; POST academic-imports/preview; POST academic-imports/{batch}/confirm; GET academic-imports/{batch}, terms/{id}/import-history. |
| Assessment | GET/POST/PATCH assessment-categories, assessment-plans, plans/{id}/categories; POST plans/{id}/activate; GET/POST/PATCH offerings/{id}/assessment-items; POST items/{id}/publish or cancel; POST assessment-imports/preview and confirm. |
| Submissions | GET me/tasks; GET items/{id}/submissions; POST items/{id}/submissions; GET submissions/{id}/versions; GET authorized attachments/{id}/download; POST/PATCH items/{id}/extensions. |
| Marks | GET items/{id}/markbook; PUT items/{id}/marks/bulk; GET offerings/{id}/markbook/template; POST mark-imports/preview and confirm; POST marks/release; GET me/marks. |
| Results | GET/POST offerings/{id}/result-sheets; POST sheets/{id}/submit, return, verify, lock; POST publications/prepare; POST publications/{id}/publish; GET publications/{id}/exports?format=xlsx|pdf; GET me/results. |
| Analytics | GET me/progress?offering=; GET me/history; GET offerings/{id}/analytics; GET me/targets, POST/PATCH me/targets (target model finalized in 02). |
| Notifications | GET me/notifications; POST notifications/{id}/read; POST me/devices/register or revoke; staff-only delivery diagnostics. |
| Operations | GET health/live, health/ready, schema, docs (restrict appropriately); staff audit/import history. |

### Term workbook contract and import flow

Use one .xlsx template for a selected academic year and term. Metadata is part of the workbook and must agree with the requested scope; allow first import to create year/term if absent, avoiding an extra mandatory setup form.

| Sheet | Columns (proposal) |
| --- | --- |
| Term | schema_version, academic_year, year_start, year_end, term_number, term_start, term_end |
| Students | student_code, roll_number, full_name, email, program_code, semester_number, section |
| Lecturers | lecturer_code, full_name, email |
| Modules | module_code, module_name, program_code, semester_number |
| Assignments | module_code, program_code, semester_number, section, lecturer_code |
| Assessment Plans (optional at setup) | module_code, program_code, semester_number, plan_total, category_code, category_allocated_marks |
| Assessment Items (optional at setup) | module_code, program_code, semester_number, section, category_code, item_code, item_name, allocated_marks, mode, opens_at, closes_at |

Programs/semesters and categories are reusable configuration. Module rows map curriculum explicitly. The plan total must agree across category rows. Optional assessment sheets are implemented in Phase 08; initial Phase 07 template is setup-only, versioned, and must reject unsupported non-empty sheets. Student marks are ongoing, using a separate lecturer-scoped workbook prefilled with offering, student_code, current roll and item_code; editable columns obtained_marks/status/feedback. A term import never writes marks or publishes results on its own.

```mermaid
sequenceDiagram
    participant Staff
    participant API
    participant DB
    Staff->>API: GET template
    API-->>Staff: Prefilled term workbook
    Staff->>API: POST preview (file + target)
    API->>DB: Read current records + stage preview
    API-->>Staff: Counts, row errors, preview ID/revision
    Staff->>API: POST confirm (preview ID)
    API->>DB: Lock scope, revalidate and commit atomically
    DB-->>API: Receipt / rollback
    API-->>Staff: Committed counts or conflict
```

Validation order: file/schema/sheet/row limits; normalize IDs, section and dates; resolve master data; validate unique placements/curriculum/assignments; derive offerings and module rosters; show missing assignments and protected conflicts; optionally stage plans/items. Reject macros, formulas, malformed archives, external links and ambiguous IDs; bound decompressed sizes. Leading zeros remain strings. Preview has no academic side effects. Confirmation is actor-bound, expires, revalidates revision/digest, locks the scope, commits all requested changes or none, returns receipt. Duplicate confirmation returns same receipt. New previews of identical records report unchanged counts. No silent deletion by omission; explicit correction preserves history.

### Assessment, marking and official result flow

```mermaid
flowchart TD
    A[Shared assessment plan] --> B[Activate valid category totals]
    B --> C[Offering-specific assessment items]
    C --> D[Submission or in-person activity]
    D --> E[Enter direct marks or import]
    E --> F[Release feedback]
    E --> G[Submit result sheet]
    G --> H{Student Affairs review}
    H -->|Return with reason| E
    H -->|Verify| I[Lock snapshot]
    I --> J[Prepare combined publication]
    J --> K[Admin or Student Affairs confirms]
    K --> L[Student reads own results]
```

- Plan categories sum to total; items consume budget separately per offering. A shared plan change cannot silently invalidate dependent work. No raw maximum/contribution conversion.
- Assignments and item/mark access are checked for every record, even bulk rows. Submit versioned work only within effective access window, including approved extension; late policy remains explicit.
- Direct mark entry can set grade 0 through allocated maximum (inclusive), or leave ungraded/null with separate status. Validate all rows before committing; store revisions and release independently of official results.
- Result sheet submission requires complete assessment allocations, eligible roster and resolved grading statuses. Verify/return by Student Affairs; lock immutable per-student evidence, then reconcile selected locked sheets for full required coverage and compatible distributions. Reject duplicate/missing eligible students and overlapping publication. Retry same confirmation safely; publish once, notify after commit.
- Student results API reads published snapshots only. Released feedback/analytics may be available earlier with clear distinction. Official reports derive from immutable publication manifest.
- Analytics use sums of released direct marks. Current achievement = sum earned / sum allocations of released graded items; earned progress = sum earned / full plan allocation; return null for zero denominator. Use category-level equivalents and disclose denominator/sample size. Cohort comparison only for same scope and complete comparable evidence; personal targets do not affect official marks.

## 4. Phase-by-phase delivery checklist

**Execution rule:** A phase is complete only after its deliverables exist, applicable checks pass, and the plan records evidence (commands or review method, environment, known limitations, commit). Design phases validate documents and examples, not nonexistent application tests. After a phase passes, commit and continue. Never write frontend code during these phases. If a university answer blocks a feature, record the decision ID and safe scope; continue independent work.

### Phase 00 — Requirements and rebuild baseline — complete

**Depends on:** this plan. **Deliverables:** product specification, role/action matrix, scope boundaries, university decision log, branch baseline.
- [x] Review the repository context and explicitly retire legacy implementation behavior as a rebuild source.
- [x] Document term setup, identity and placement, curriculum matching, direct marks, publication and exclusions.
- [x] Scope U01–U07 with safe interim behavior; institutional answers remain open and are not assumed.
- [x] Define synthetic acceptance scenarios and fresh-database/no-transfer default.
- [x] Record frontend freeze and toolchain choice, including the dependency-install limitation.
- [x] Record role boundaries, traceability and expected core workflow outcomes.
- [x] Project owner approved beginning the plan on 24 December 2026; baseline evidence is in `backend-rebuild-requirements.md` and this commit.

**Gate evidence:** owner approval recorded 24 December 2026. U01–U07 remain open and block only their dependent features. Requirements baseline: `backend-rebuild-requirements.md`.

### Phase 01 — Conceptual database design from the sketch

**Depends on:** 00. **Deliverables:** conceptual ER diagrams, business entity catalog and lifecycle diagrams.
- [x] Translate the approved concepts into the clean-room domain model and business lifecycle diagrams in `backend-rebuild-domain-model.md`.
- [x] Distinguish permanent identities/catalog from term-specific academic events.
- [x] Define relationships, conceptual cardinalities, history and entity ownership.
- [x] Model unsplit/split groups and students changing program, roll, section or semester between terms, with U02 boundaries intact.
- [x] Walk through CST/CS/CT scenarios; explain cohort eligibility and common modules without inferring mappings.
- [x] Test on paper with two terms, one repeated semester, changed program/roll/section and lecturer, and section A/B plus unsplit sample. Verify no promotion is needed.
- [x] Review student-to-roster and offering-to-mark relationship chains; record walkthrough outcomes in the domain model.

**Gate evidence:** The conceptual diagrams, catalog and walkthroughs in `backend-rebuild-domain-model.md` explain the student-to-roster and offering-to-mark paths. Exact-section eligibility is explicit; U02/U03-dependent facts remain gated. Design review was performed against the requirements and owner-provided mindmap on 24 December 2026. No runtime tests apply to this document-only phase.

### Phase 02 — Logical relational design

**Depends on:** 01. **Deliverables:** logical ER diagrams, data dictionary, keys/constraints matrix, state machines.
- [x] Finalize logical entities, field semantics, candidate keys, relationships and cardinalities in `backend-logical-data-model.md`; include targets/devices only as explicitly optional concepts.
- [x] Normalize curriculum eligibility, placements, offerings, rosters and lecturer assignments; keep active class identity independent from assignment changes.
- [x] Define shared plan/category/item budgets and direct marks; record safe behavior where precision, item consistency or grading statuses remain policy-gated.
- [x] Define submissions/versions, revisions, attachments, import batches/receipts, notification events and audit provenance.
- [x] Define frozen result evidence and publication overlap rules with U06-safe interim behavior.
- [x] Walk representative rows and constraints across terms, programs, sections, shared module mappings, marks and state transitions.
- [x] Reconcile conceptual and logical diagrams; record open policy gates and review evidence in `backend-logical-data-model.md`.

**Gate evidence:** the logical model has one source of truth for placement, offering eligibility, assessment allocation and direct marks. U02 cross-program cohort behavior defaults to separate mappings; U04/U05 mark precision/statuses and U06 publication/correction scope remain explicitly gated. Reviewed against synthetic cases on 24 December 2026. No runtime tests apply to this design-only phase.

### Phase 03 — Physical database and API contract design

**Depends on:** 02. **Deliverables:** physical schema specification, migration strategy, OpenAPI baseline, test design, Postman requests/examples.
- [ ] Define Django model types/MySQL constraints, indexes, date/time and decimal conventions, canonical section representation and FK deletion rules.
- [ ] Specify constraints that require transactional service validation, concurrency lock order and optimistic concurrency contracts.
- [ ] Design fresh migrations on a separate database; if legacy data is required, map old fields and decide how old weighted marks/evidence are preserved. Do not convert or erase historical results without reconciliation.
- [ ] Specify API prefix/version, route/method inventory, schemas, permissions, statuses, errors, filtering, pagination, import formats and state transitions.
- [ ] Draft synthetic fixtures and expected API payloads for every success, invalid input, permission failure and conflict.
- [ ] Validate OpenAPI syntax and operation ID uniqueness; reconcile Postman against inventory. Review constraints against MySQL behavior during implementation.
- [ ] Record design verification, checklist and commit; freeze initial contracts with versioned changes thereafter.

**Gate:** implementation-ready database specification and API contract, including tests and clear scope for every endpoint.

### Phase 04 — Django foundation, authentication and accounts

**Depends on:** 03. **Deliverables:** fresh backend application, initial auth migrations, account API, CI/local commands.
- [ ] Build isolated Django/DRF project and settings for local, test and production; lock dependencies, configure MySQL, environment-based secrets, health probes, logging and consistent error envelope.
- [ ] Create custom User and student/lecturer profile models early, seed permissions/roles, implement account activation and deactivation.
- [ ] Implement login, token refresh/revocation/logout, password reset, me, scoped account administration and audit; define native bearer/web authentication and CSRF behavior in the API contract for future clients.
- [ ] Unit/API tests: login success/failure, invalid/expired/revoked tokens, inactive users, role changes, safe recovery responses, rate limits, forbidden list/detail/writes, no secret exposure.
- [ ] Run fresh migrations on SQLite and disposable MySQL, Django system checks, lint/type checks and API schema validation.
- [ ] Record evidence and commit.

**Gate:** secure authenticated API foundation with no frontend dependency.

### Phase 05 — Academic catalogs and calendar

**Depends on:** 04. **Deliverables:** academic year, term, program, semester, module and curriculum CRUD/read APIs.
- [ ] Implement academic models and migrations; validate term date boundaries, year/term uniqueness and configured semester ranges.
- [ ] Implement reusable master records, curriculum mapping, filters and controlled archive/update behavior.
- [ ] Provide staff term setup/read APIs and relevant student/lecturer profiles; no promotion endpoints.
- [ ] Tests: create two terms, invalid dates/overlap, repeated catalog codes, CST/CS/CT mapping, unsupported semesters, protected archive/deletion, unauthorized writes, query counts and API response schemas.
- [ ] Check migrations, model drift, regression suite and documentation; commit.

**Gate:** valid reusable catalog supports a new term without manual promotions or duplicating catalog entries.

### Phase 06 — Term enrollment, offering and assignment services

**Depends on:** 05. **Deliverables:** roster derivation service, teaching/placement APIs, migration and scoped query layer.
- [ ] Implement TermEnrollment, ModuleOffering, ModuleAssignment and ModuleEnrollment with uniqueness and protected relations.
- [ ] Generate correct rosters from term + curriculum + program/semester + exact section; expose staff and lecturer list/roster endpoints.
- [ ] Implement assignment/reassignment, active assignment validation and correction workflow, lock or reject changes with dependent academic evidence.
- [ ] Apply lecturer scope to all list/detail/bulk operations and histories; use shared authorization helpers for future phases.
- [ ] Tests: changed roll/program/section, repeated semester, CS A/B, CT or CST unsplit, same module across programs, missing/co-teaching assignment, duplicate placements, reassignment revocation, concurrent roster creation, historical isolation.
- [ ] Verify database constraints and query counts on MySQL; document and commit.

**Gate:** deterministic correct rosters, class access and historical placement records without Excel or UI workarounds.

### Phase 07 — Global term Excel import

**Depends on:** 05–06. **Deliverables:** versioned template, import preview/confirm/receipt APIs and generated example workbook.
- [ ] Build .xlsx template, prefill stable catalog and account identifiers, validate workbook metadata and scoped sheet data.
- [ ] Normalize field types/leading zeros; validate file safety, identity/reference, curriculum and assignment completeness; return row-specific errors and proposed changes.
- [ ] Create actor-bound expiring preview, store digest/revision, atomically confirm through Phase 06 services, generate receipt and history. No automatic deletion or promotion.
- [ ] Tests: valid workbook, 12 students across three cohorts/two modules = 24 module enrollments; Term 2 changed roll/section and repeated semester; empty/invalid/duplicate/missing values, formulas/macros/oversize, stale preview, cross-actor preview, concurrent confirmations, injected rollback, idempotent replay; missing row does not delete.
- [ ] Run synthetic 50/200/500 student tests, record timing and SQL counts separately from production performance. Check real MySQL transactions.
- [ ] Document workbook/schema version and example responses; commit.

**Gate:** entire academic term setup through a single workbook, no separate student promotion or per-student module enrollment step.

### Phase 08 — Shared assessment plan and items

**Depends on:** 06–07. **Deliverables:** assessment catalog/plan/item APIs, optional term workbook assessment sheets, allocation validation.
- [ ] Implement shared plan keyed by term and curriculum module, category totals, activate revision, offering-specific activity item dates and modes.
- [ ] Implement draft/activate plan, create/update/publish/cancel items; protect active grade evidence and prevent invalid budget changes.
- [ ] Add optional plan/item sheets to the versioned workbook, scoped assessment-only template/preview/confirm, consistent transactions.
- [ ] Tests: plan total 40 with categories 10/15/10/5, two sections share allocations; mismatched category, duplicate category/item, cross-plan item, zero/negative allocation, overspend, invalid date windows, edit conflict with marks, unauthorized lecturer, atomic assessment import.
- [ ] Verify activation/state and contract; document and commit.

**Gate:** identical category distributions across sections, valid direct mark allocations, controlled section-specific activities.

### Phase 09 — Submission and private files

**Depends on:** 08. **Deliverables:** task/submission/version/attachment/extension APIs.
- [ ] Implement available task queries, online/in-person/hybrid flow, deadline/extension enforcement, immutable version history and replay handling.
- [ ] Implement private authenticated files, content/size validation, quarantine/scanning, retention and safe download headers; forbid public attachment paths.
- [ ] Implement lecturer assigned-offering review and student own submission retrieval.
- [ ] Tests: open/not-yet-open/closed/extended activity, invalid mode, foreign student/class, duplicate retry, version ordering, disallowed and oversized file, invalid file signature, unscanned file blocked, unauthorized download, time boundary.
- [ ] Run API, storage, permission regression checks; document and commit.

**Gate:** submissions and files remain private, versioned and authorized throughout the activity lifecycle.

### Phase 10 — Direct marking, markbooks and feedback

**Depends on:** 08–09. **Deliverables:** direct mark APIs, scoped Excel markbook templates, audit, feedback release.
- [ ] Implement StudentMark/MarkRevision, one grade per enrollment/item, decimal range against item allocation, nullable mark and grading status.
- [ ] Implement single/bulk updates and markbook preview/confirm; validate every row and revision atomically.
- [ ] Implement separate mark/feedback release, student own marks, lecturer roster access and protected review/locked evidence.
- [ ] Remove weighted contribution conversion from API, tests, docs and analytics inputs; retain only direct obtained and allocated values.
- [ ] Tests: 0, maximum, fractions, excessive precision, negative/over-limit, missing vs zero, duplicate rows, wrong offering, atomic rollback, stale revision, release visibility, audit revision, reassignment, locked data. Verify 4+5+4+8+3+4+5 = 33/40.
- [ ] Verify API examples and imports; document and commit.

**Gate:** direct mark entry end to end, no weighting or hidden conversion.

### Phase 11 — Review, lock, publish and reports

**Depends on:** 08–10. **Deliverables:** result sheet state machine, frozen evidence, publication and PDF/XLSX export API.
- [ ] Generate result sheet from complete direct marks, submit, return with reason, verify, lock; enforce state/actor guards and allocated total coverage.
- [ ] Freeze per-student evidence and immutable totals. Lock/review must be transactionally consistent with grading.
- [ ] Prepare combined publication from eligible locked snapshots; reconcile program/section coverage, duplicate/missing students, compatibility and scope.
- [ ] Admin or Student Affairs manually publishes; no scheduled date/trigger. Emit notification event after commit; retry safely.
- [ ] Export only authorized official report; student reads own published result; historical reproduction and explicit correction workflow per U06.
- [ ] Tests: incomplete allocations/marks/status, direct sum of 33/40, returned/stale sheet, unauthorized state transitions, tamper/late grade write, missing/duplicate coverage, multiple sections, conflicting plan, overlapping/concurrent publish, idempotent retry, private result access, stable report after catalog changes.
- [ ] Verify Excel/PDF contents against snapshots, publication counts and regressions; document and commit.

**Gate:** official results are correct, private, manually published and historically reproducible.

### Phase 12 — Performance analytics

**Depends on:** 10–11. **Deliverables:** student progress, history, target, offering and category analytics APIs.
- [ ] Compute released/direct-mark sums, current achievement against released graded allocation, earned progress against full plan, percentage display, category metrics and completion counts.
- [ ] Implement personal targets, authorized lecturer class comparisons with comparable sample definition, and student multi-term history.
- [ ] Ensure no unpublished official result data leaks through analytics; analytics must identify live/released data vs immutable official evidence.
- [ ] Tests: 33/40 = 82.5%, 9/10 graded out of 40 gives 90% current and 22.5% earned progress, zero graded denominator returns null, zero mark, missing grade, partial category, withdrawn student, unequal denominators, historical isolation and cross-role access.
- [ ] Check query counts and benchmark representative class sizes; document calculations and commit.

**Gate:** deterministic and independently verifiable analytics without AI dependence.

### Phase 13 — Notifications and background operations

**Depends on:** 09–12 (event interfaces may be stubbed earlier). **Deliverables:** inbox APIs, background worker, device registrations and delivery records.
- [ ] Configure Redis/Celery and transactional event/outbox processing; implement assessment deadlines, submission, feedback release and result publication notices.
- [ ] Implement notification read state, private inbox, provider integrations gated by configuration, token registration/revocation and retry/backoff.
- [ ] No scheduled result publication. Avoid mark values or sensitive data in external delivery.
- [ ] Tests: rollback emits no committed event, repeated event idempotency, deadline timezone, worker retry and failure, disabled provider, revoked device, wrong recipient, no duplicate result notices.
- [ ] Verify local worker/broker using fake or approved test providers; document and commit.

**Gate:** reliable and private notifications, with publication triggered only by authorized human action.

### Phase 14 — Backend integration, security and performance

**Depends on:** 04–13. **Deliverables:** reproducible end-to-end suite, contract regression matrix, performance and security evidence.
- [ ] Run clean migration and complete API workflow for all four roles with no frontend. Create academic year/terms through Excel, assignments, assessment plan/item, submission, direct marks, release, review/lock/publish, export, analytics, next term.
- [ ] Exercise 12-student split/unsplit fixture and term replay; term 2 changes roster, program/roll/section and repeats a semester. Compare previous term marks, snapshots and export evidence.
- [ ] Run pytest against SQLite and local MySQL, Django checks, migration checks, Ruff, mypy and security scanner, dependency review, OpenAPI validation and Postman contract parity.
- [ ] Test cross-role listing/detail/bulk/file access and ID guessing, state conflicts, revision and concurrent races, transaction failure, import malicious file limits, token/recovery/rate-limits, notification retries.
- [ ] Benchmark API latency/query counts and import 50/200/500 synthetic placements; run a realistic multi-term dataset and describe hardware, DB and sample sizes. Establish targets in 00/03 and compare without inventing production throughput.
- [ ] Rehearse database + attachment backups/restoration in an isolated environment; verify restored counts and result evidence.
- [ ] Record commands, results and known limitations, resolve regression defects, repeat all failed checks, commit.

**Gate:** complete backend lifecycle passes on real MySQL plus fast test DB, all required contract operations implemented, no unresolved correctness or access-control defect.

### Phase 15 — Backend release and frontend handoff

**Depends on:** 14. **Deliverables:** backend release candidate, complete API package, operational documentation, graduation-paper technical evidence.
- [ ] Verify deployment configuration, environment secrets, HTTPS assumptions, migration/health/rollback procedures, private storage, worker and DB operation.
- [ ] Finalize ER diagrams, conceptual/logical/physical design, data dictionary, decisions log, workflow documentation and sample synthetic workbook.
- [ ] Publish accurate OpenAPI and Postman files with endpoint/schema examples, role matrix, errors, side effects and client integration notes. Check operation inventory against actual routes; document deferred features.
- [ ] Re-run release verification from a clean checkout, confirm no frontend files changed in rebuild, review test results and security findings. Resolve release-blocking issues.
- [ ] Document old-backend reference, fresh DB migration/restore and any separately approved historical transfer. Do not migrate real data or deploy to live university infrastructure without authorization.
- [ ] Mark completed phase statuses and commit release evidence. Tag backend release candidate per agreed version naming; preserve old branch.
- [ ] Deliver backend completion report and frontend integration backlog. Only then begin frontend development in a subsequent plan.

**Gate:** reproducible standalone backend API complete for agreed scope. University acceptance, real data deployment and frontend/device acceptance remain separate.

## 5. Master testing matrix

| ID | Scenario | Expected result | Phase |
| --- | --- | --- | --- |
| T01 | Same student code imported in Term 1 and Term 2 with new roll/semester/section | One permanent account, distinct placements, unchanged old academic evidence | 06–07,14 |
| T02 | Repeat semester or change CST to CS/CT in workbook | Enrolled exactly as specified, no promotion computation | 06–07 |
| T03 | CS A/B and CT unsplit, same module code | Correct independent roster and assignment; blank section never wildcard | 06–07 |
| T04 | Replay preview confirmation, then preview same workbook again | Same receipt and no duplicate rows; second preview unchanged | 07 |
| T05 | Invalid row, stale preview or mid-commit exception | No partial academic changes; clear error/conflict | 07–08 |
| T06 | Lecturer requests other program/section/term or bulk includes foreign row | Denied; no data disclosure or partial marks | 06,09–11,14 |
| T07 | Shared 40-mark plan and item budgets 10/15/10/5 across sections | Identical categories; invalid allocation rejected | 08 |
| T08 | Submit late, extension, unauthorized file access | Effective deadline and ownership enforced; private media | 09 |
| T09 | Direct mark 0, null, max, overflow, two concurrent updates | Valid grades preserved, invalid/revision conflict rejected | 10 |
| T10 | 33/40 final sum; direct marks released; 9/10 graded of 40 planned | Exact total; 82.5%, 90% current, 22.5% earned in appropriate scenarios | 10–12 |
| T11 | Verify/lock/publish combined sheets, missing student, duplicate publication | Incomplete/conflict rejected; one frozen publication; student reads own only | 11 |
| T12 | Reassign lecturer and correct imported placement with dependent grades | Revoked access; protected history; explicit conflict if unsafe | 06,10–11 |
| T13 | Notifications after failed transaction, retry and publication | No rollback notice or duplicates; manual publication only | 13 |
| T14 | Fresh migrations and restore backup | All constraints, rows and frozen evidence restored | 14–15 |
| T15 | Validate route/schema/Postman inventory and actual responses | All required operations mapped and compatible | 03,04–15 |

### Definition of done for every phase

- [ ] Implement the phase's scoped deliverables and migrations (design phases deliver documentation).
- [ ] Update schema, contract, diagrams, business rules and tests as required.
- [ ] Execute planned checks and relevant previous regressions locally with synthetic data.
- [ ] Fix failures and rerun; no unverified "pass" claims.
- [ ] Record environment, date, commands, counts, results, limitations and unresolved decisions.
- [ ] Update phase status and commit; proceed to next independent phase without PR approval.

## 6. Documentation and Git sequencing

Proposed document locations (create or update during the actual design phases):

- docs/agile/backend-rebuild-plan.md — this master plan, status and evidence.
- docs/requirements/ — scope, use cases, business rules, role matrix, university decision log.
- docs/database/ — conceptual ER, logical ER, physical schema, data dictionary, migration/reconciliation plan.
- docs/workflows/ — import, placement, teaching, assessments, submissions, marks, review/publication, analytics, notifications.
- docs/api/ — OpenAPI specification, Postman collection, API conventions and examples (align with existing repo conventions in 00).
- docs/testing/ — acceptance matrix, fixture description, commands, test results and security/performance evidence.
- docs/operations/ — setup, deployment, backup/restore and release handover.

The active `feat/backend-rebuild` branch contains the `feat/core-excel-global-entry` history through merge commit `95b23f6`. The clean-room implementation root is `assess_matrix_backend/`; existing code and docs are not implementation sources. Keep a disposable database and fresh migration history for the new backend. Use incremental commits, update this checklist at each phase exit and run applicable checks. No PR gate between phases.

| Phase | Status | Evidence / commit |
| --- | --- | --- |
| 00 Requirements | Complete | Owner approved 2026-12-24; requirements baseline and scope recorded |
| 01 Conceptual database | Complete | Domain model and synthetic scenario walkthrough reviewed 2026-12-24; commit recorded in Git history |
| 02 Logical database | Complete | Logical ER, dictionary, invariants and state machines reviewed 2026-12-24; commit recorded in Git history |
| 03 Physical DB and API | Pending | — |
| 04 Foundation | Pending | — |
| 05 Academic catalogs | Pending | — |
| 06 Enrollment and teaching | Pending | — |
| 07 Global Excel import | Pending | — |
| 08 Assessment planning | Pending | — |
| 09 Submissions | Pending | — |
| 10 Direct marking | Pending | — |
| 11 Official results | Pending | — |
| 12 Analytics | Pending | — |
| 13 Notifications | Pending | — |
| 14 Integration verification | Pending | — |
| 15 Release handoff | Pending | — |

**Next action:** Begin Phase 03 physical database and new OpenAPI contract design. No academic application behavior or API operations have been implemented. Frontend development is outside this branch plan.
