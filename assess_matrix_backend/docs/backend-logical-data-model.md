# Backend rebuild logical data model

**Phase:** 02 — complete; core assessment relationships clarified during Phase 03 alignment
**Authority:** [Requirements baseline](backend-rebuild-requirements.md), [conceptual model](backend-rebuild-domain-model.md), and [master plan](backend-rebuild-plan.md)  
**Boundary:** Logical entities, attributes, keys, relationships, invariants, provenance and lifecycle states. Physical field types, database-specific constraints/indexes, API schemas and Django models remain out of scope until their phases.

## 1. Logical modeling rules

1. Stable people and reusable academic catalog concepts are separate from term placements and term activity.
2. A student has one term placement per term. Roll number, program, semester and section describe that placement; a later placement does not edit the prior one.
3. Module enrollment is recorded for historical roster evidence, even when it is derived from placement and curriculum membership.
4. A module offering belongs to one term and one exact cohort definition. An empty section means an unsplit cohort and is distinct from every named section.
5. An assessment plan is shared by all offerings of one curriculum module in one term and carries its total, category allocations and schedule. Active teaching assignments determine which lecturers can act within that scope. Items belong to a plan category and one offering.
6. StudentAssessment directly connects a student to an item as in the mind map; the service validates the student's term enrollment in that item's offering. Marks are direct values against item allocations. No raw-maximum conversion, weighted contribution or implicit zero is represented.
7. Locked result snapshots and publication manifests are immutable evidence. Later catalog and placement changes do not rewrite them.
8. Owner decisions recorded for U01–U04 and U06 term workbook permissions guide implementation. U05 and U07 remain open only for dependent features.
9. Module records carry the university's `semester_number`; program eligibility remains an explicit CurriculumModule mapping to a matching ProgramSemester, as approved in v2.4.
10. Each Term has its own explicit program, program-semester, and curriculum-module associations. These links are not copied from another term and remain separate from reusable global Program, Module, ProgramSemester and CurriculumModule records (v2.8).

## 2. Logical ER model

```mermaid
erDiagram
    USER_ACCOUNT ||--o| STUDENT_PROFILE : may_have
    USER_ACCOUNT ||--o| LECTURER_PROFILE : may_have
    USER_ACCOUNT ||--o{ ROLE_ASSIGNMENT : receives
    USER_ACCOUNT ||--o{ DEVICE_REGISTRATION : registers
    USER_ACCOUNT ||--o{ NOTIFICATION : receives
    USER_ACCOUNT ||--o{ IMPORT_BATCH : initiates
    ACADEMIC_YEAR ||--|{ TERM : contains
    TERM ||--o{ TERM_PROGRAM : offers
    PROGRAM ||--o{ TERM_PROGRAM : selected_for
    TERM_PROGRAM ||--o{ TERM_PROGRAM_SEMESTER : offers
    PROGRAM_SEMESTER ||--o{ TERM_PROGRAM_SEMESTER : selected_for
    TERM_PROGRAM_SEMESTER ||--o{ TERM_CURRICULUM_MODULE : offers
    CURRICULUM_MODULE ||--o{ TERM_CURRICULUM_MODULE : selected_for
    STUDENT_PROFILE ||--o{ TERM_PLACEMENT : receives
    TERM ||--o{ TERM_PLACEMENT : scopes
    TERM_PLACEMENT ||--o{ PLACEMENT_REVISION : audited_by
    PROGRAM ||--|{ PROGRAM_SEMESTER : defines
    MODULE ||--o{ CURRICULUM_MODULE : mapped_as
    PROGRAM_SEMESTER ||--o{ CURRICULUM_MODULE : includes
    TERM ||--o{ MODULE_OFFERING : delivers
    CURRICULUM_MODULE ||--o{ MODULE_OFFERING : contextualizes
    TERM_PLACEMENT ||--o{ MODULE_ENROLLMENT : qualifies_for
    MODULE_OFFERING ||--o{ MODULE_ENROLLMENT : contains
    LECTURER_PROFILE ||--o{ TEACHING_ASSIGNMENT : receives
    MODULE_OFFERING ||--o{ TEACHING_ASSIGNMENT : assigns
    TERM ||--o{ ASSESSMENT_PLAN : scopes
    MODULE ||--o{ ASSESSMENT_PLAN : receives
    LECTURER_PROFILE ||--o{ ASSESSMENT_PLAN : owns
    ASSESSMENT_PLAN ||--|{ PLAN_CATEGORY : divides
    ASSESSMENT_CATEGORY ||--o{ PLAN_CATEGORY : classifies
    ASSESSMENT_PLAN ||--|{ ASSESSMENT_ITEM : contains
    PLAN_CATEGORY o|--o{ ASSESSMENT_ITEM : categorizes
    MODULE_OFFERING ||--o{ ASSESSMENT_ITEM : schedules
    STUDENT_PROFILE ||--o{ STUDENT_ASSESSMENT : earns
    ASSESSMENT_ITEM ||--o{ STUDENT_ASSESSMENT : assesses
    STUDENT_ASSESSMENT ||--o{ MARK_REVISION : records
    MODULE_ENROLLMENT ||--o{ SUBMISSION : makes
    ASSESSMENT_ITEM ||--o{ SUBMISSION : receives
    SUBMISSION ||--|{ SUBMISSION_VERSION : versions
    SUBMISSION_VERSION ||--o{ ATTACHMENT : contains
    MODULE_ENROLLMENT ||--o{ EXTENSION : receives
    ASSESSMENT_ITEM ||--o{ EXTENSION : extends
    MODULE_OFFERING ||--o{ RESULT_SHEET : reviews
    RESULT_SHEET ||--o{ RESULT_SNAPSHOT : freezes
    MODULE_ENROLLMENT ||--o{ RESULT_SNAPSHOT : identifies
    RESULT_SNAPSHOT ||--o{ PUBLICATION_ENTRY : appears_in
    PUBLICATION ||--|{ PUBLICATION_ENTRY : includes
    IMPORT_BATCH ||--o| IMPORT_RECEIPT : confirms_as
    NOTIFICATION ||--o{ DELIVERY_RECORD : delivered_as
    STUDENT_PROFILE ||--o{ PERSONAL_TARGET : sets
    USER_ACCOUNT ||--o{ AUDIT_EVENT : acts_in
```

The diagram shows logical ownership and relationship paths. Exact physical identifiers and database enforcement are finalized in Phase 03. The mind map's AssessmentPlan directly names its term, module and responsible lecturer; its schedule dates are plan attributes. A shared plan is unique by term and module under the interim rule. A reusable module may have more than one CurriculumModule mapping, but each offered cohort remains explicitly tied to its program-semester mapping. A cross-program combined offering is not inferred. StudentAssessment is directly keyed by student and item as shown in the mind map; the write operation validates the student's membership in that item's offering.

## 3. Entity and attribute dictionary

`PK`, `FK`, `UQ` and `AK` mean primary key, foreign key, unique candidate key and alternate/candidate natural key. “Stable” means the concept survives term changes; it does not prescribe a physical identifier format.

### Identity and academic catalog

| Entity | Logical attributes | Keys and meaning |
|---|---|---|
| UserAccount | account key, normalized email/login identifier, credential verifier, active state, forced-password-change state, display name, created/updated times | `PK account key`; unique normalized email/login identifier. Imports match by email and retain account/profile identity across terms. Never expose the credential verifier. |
| RoleAssignment | role-assignment key, account key, role code, active state, assigned-by, assigned-at, ended-at | `PK role-assignment key`; `FK account key`; `UQ(account key, role code)` for active assignments. Role code is Administrator, Student Affairs, Lecturer or Student. |
| StudentProfile | student profile key, account key, profile state | `PK student profile key`; `UQ account key`. Email is unique on Account; roll number is deliberately absent. |
| LecturerProfile | lecturer profile key, account key, profile state | `PK lecturer profile key`; `UQ account key`. Email is unique on Account. |
| AcademicYear | year key, display label, start date, end date, lifecycle state, revision | `PK year key`; `AK display label`. End must not precede start; revision is the API `If-Match` token. |
| Term | term key, year key, term number, start date, end date, setup revision, lifecycle state | `PK term key`; `FK year key`; `UQ(year key, term number)`. Term number is 1 or 2; date range must lie within its year and not overlap its sibling term. `setup_revision` is its API `If-Match` token. |
| TermProgram | term-program key, term key, program key, active state, revision | `PK term-program key`; `FK` to Term and Program; `UQ(term key, program key)`. It records that a global Program is offered in this term. |
| TermProgramSemester | term-program-semester key, term-program key, program-semester key, active state, revision | `PK term-program-semester key`; `FK` to TermProgram and ProgramSemester; `UQ(term-program key, program-semester key)`. The selected ProgramSemester must belong to the TermProgram's Program. |
| TermCurriculumModule | term-curriculum-module key, term-program-semester key, curriculum-module key, active state, revision | `PK term-curriculum-module key`; `FK` to TermProgramSemester and CurriculumModule; `UQ(term-program-semester key, curriculum-module key)`. The selected CurriculumModule must belong to that ProgramSemester. |
| Program | program key, stable program code, display name, active state, revision | `PK program key`; `AK program code`. CST, CS and CT are configuration values, not assumptions about duration. |
| ProgramSemester | program-semester key, program key, configured semester number, active state, revision | `PK program-semester key`; `FK program key`; `UQ(program key, semester number)`. Only explicitly configured numbers are valid. |
| Module | module key, stable module code, display name, semester number, active state, revision | `PK module key`; `AK module code`, subject to U02 if institutional code namespaces differ. |
| CurriculumModule | curriculum-module key, module key, program-semester key, active state, revision, effective-term bounds if institutionally required | `PK curriculum-module key`; `FK` to Module and ProgramSemester; `UQ(module key, program-semester key)`. One mapping represents one program-semester eligibility, and its semester must equal the Module semester. A reusable Module can map to multiple programs at that same semester; offerings/plans remain separate unless policy approves a shared cohort model. |

### Placement, delivery and teaching

| Entity | Logical attributes | Keys and meaning |
|---|---|---|
| TermPlacement | placement key, student profile key, term key, program key, semester number, roll number, canonical section, placement state, recorded-by, recorded-at, revision | `PK placement key`; `FK` to StudentProfile, Term and Program; `UQ(student profile key, term key)`. Program and semester are explicit term-specific student fields as shown in the mind map. The pair must match active `TermProgram` and `TermProgramSemester` rows for that term. Roll-number uniqueness scope is unresolved and must not be guessed. |
| PlacementRevision | revision key, placement key, prior and resulting placement values, reason, actor, event time | `PK revision key`; `FK placement key`. Append-only evidence for approved corrections. Does not create a second active placement for the same student and term. |
| ModuleOffering | offering key, term key, curriculum-module key, canonical section, offering state, created-at | `PK offering key`; `FK` to Term and CurriculumModule; `UQ(term key, curriculum-module key, canonical section)`. Empty section is a real unsplit cohort value. |
| ModuleEnrollment | module-enrollment key, offering key, term-placement key, membership state, source/reason, created-at, ended-at if applicable | `PK module-enrollment key`; `UQ(offering key, term-placement key)`. The placement and offering must agree on term, curriculum eligibility and exact section. A retained row records roster history. |
| TeachingAssignment | assignment key, offering key, lecturer profile key, assigned-at, ended-at, responsibility state, actor and reason | `PK assignment key`; `FK` to ModuleOffering and LecturerProfile. Assignment history is retained. Multiple lecturers may be active on one offering; writes are section-scoped and same-cohort cross-section roster reads are allowed. |

### Assessment and learner work

| Entity | Logical attributes | Keys and meaning |
|---|---|---|
| AssessmentCategory | category key, stable category code, display name, active state, revision | `PK category key`; `AK category code`. Category catalog is reusable and status updates use a revision guard. |
| AssessmentPlan | plan key, term key, curriculum-module key, total mark, scheduled start/end, lifecycle state, revision, actor/time | `PK plan key`; `UQ(term key, curriculum-module key)`. One plan is shared by all offerings of the curriculum module in that term. Total is at most 100.00. |
| PlanCategory | plan-category key, plan key, category key, allocated marks | `PK plan-category key`; `UQ(plan key, category key)`. Allocations are positive with at most two decimal places; their sum must equal the plan total when the plan activates. |
| AssessmentItem | item key, plan key, plan-category key, offering key, stable item code, item name, distributed mark, mode, availability interval, lifecycle state, revision | `PK item key`; `UQ(offering key, item code)`. Category and offering must match the plan. Sections share item code, name, category and allocation while dates and mode may vary. Per-offering/category allocations stay within the shared category budget. |
| Submission | submission key, module-enrollment key, item key, current state, created-at | `PK submission key`; `UQ(module-enrollment key, item key)`. Enrollment and item must belong to the same offering. |
| SubmissionVersion | version key, submission key, sequential version number, submitted-at, text/URL payload | `PK version key`; `UQ(submission key, version number)`. Request idempotency is recorded separately and resolves to the created version. Submitted versions are immutable. |
| Attachment | attachment key, version key, private storage reference, checksum, byte count, media type, scan state, created-at | `PK attachment key`; `FK version key`. Content is private and its lifecycle/retention remains subject to U07. |
| Extension | extension key, module-enrollment key, item key, revised deadline, granting actor, reason, revision and timestamps | `PK extension key`; `UQ(module-enrollment key, item key)`. The minimal audited record is retained with the term's assessment record. It must share the enrollment's offering and extend the item's original close. |
| StudentAssessment | student-assessment key, student key, item key, total mark, grading state, feedback, release time, revision | `PK student-assessment key`; `UQ(student key, item key)`. Direct student/item relationship matches the mind map. Numeric value has at most two decimal places and is within 0..item distributed mark; service validates the student is enrolled in the item's offering. Zero is graded; unresolved states are not zeros. Grading-state policy remains U05. |
| MarkRevision | mark-revision key, student-assessment key, prior/new value and state, actor, reason, event time | `PK mark-revision key`; `FK student-assessment key`. Append-only evidence for every accepted change/release. |

### Review, import and operational evidence

| Entity | Logical attributes | Keys and meaning |
|---|---|---|
| ResultSheet | result-sheet key, offering key, version, lifecycle state, submitted-by, verified-by, locked-at, revision | `PK result-sheet key`; `UQ(offering key, version)`. Exactly one current review version is permitted per offering unless an explicit returned/revision path creates a successor. |
| ResultSnapshot | snapshot key, result-sheet key, module-enrollment key, frozen identity/placement, curriculum, plan/category/item and mark evidence, exact totals, created-at | `PK snapshot key`; `UQ(result-sheet key, module-enrollment key)`. Captures display/evaluation evidence at lock time; no post-lock recomputation from mutable rows. |
| Publication | publication key, term key, selected scope, lifecycle state, revision, published-by, published-at, idempotency key | `PK publication key`; unique idempotency key in actor/scope. Official event time is the human action time. Scope and supersession rules remain U06. |
| PublicationEntry | publication-entry key, publication key, snapshot key | `PK publication-entry key`; `UQ(publication key, snapshot key)`. Prevent overlapping active publication of the same result unless U06 authorizes a supersession process. |
| ImportBatch | batch key, kind, requested term scope, actor, source digest, preview digest, base revision, expires-at, lifecycle state, normalized staged changes | `PK batch key`; actor/scope bound. Preview staging is not academic state. Raw workbook bytes are not retained by default. |
| AssessmentImportBatch | assessment batch key, term key, actor, source digest, preview digest, base assessment revision, expiry, lifecycle state, errors, warnings, proposed counts, normalized staged changes | `PK assessment batch key`; preview writes only staging and batch evidence. Confirmation rechecks the term assessment revision, category state, active mapping and offering scope, then applies draft plans/categories/items atomically. |
| ImportReceipt | receipt key, batch key, confirming actor/time, result counts, digest | `PK receipt key`; `UQ(batch key)`. One successful confirmation per batch; replay returns the same receipt. |
| AuditEvent | event key, actor, action, target type/key, event time, safe metadata | `PK event key`; append-only. Excludes credentials, raw workbook contents and private attachment bytes. |
| Notification | notification key, recipient account, event type/key, created-at, read-at | `PK notification key`; `UQ(recipient account, event key)`. Content contains no marks in external channels. |
| DeliveryRecord | delivery key, notification key, channel, delivery state, attempt count, next attempt, provider reference | `PK delivery key`; channel delivery is idempotent; provider delivery remains disabled until U07 approval/configuration. |
| DeviceRegistration | device key, account key, provider token, platform, state, created/updated-at | `PK device key`; token uniqueness scope to be chosen in Phase 03. Include only if push delivery remains in scope. |
| PersonalTarget | target key, student profile key, target scope, target value, revision, created/updated-at | `PK target key`; target scope and uniqueness need product confirmation before implementation. Targets never affect marks or official results. |

## 4. Relationship and invariant matrix

| Invariant | Logical rule | Phase 03/implementation enforcement |
|---|---|---|
| One placement per term | One student has at most one current TermPlacement for a Term. Corrections are audited, not parallel active rows. | Unique key plus transactional correction workflow. |
| Curriculum eligibility | A placement's explicit program and semester pair must have active term-specific `TermProgram` and `TermProgramSemester` rows. An offering must have an active `TermCurriculumModule` link to a global `CurriculumModule`; its Module must carry that same semester. No inferred progression, cross-program mapping or elective membership. | Catalog model validation plus service-level term-membership validation and foreign keys. |
| Exact cohort | Placement section equals offering section after canonicalization. Empty equals empty only. | Canonical section representation plus transaction validation. |
| Offering roster | A ModuleEnrollment links one placement to an eligible offering in the same term. Duplicate retries reuse the same membership. | Unique key, same-scope service checks and locking on concurrent creation. |
| Assignment responsibility | Active assignment scope is offering-specific. Multiple assigned lecturers can share an offering; duplicate active pairs for the same lecturer/offering are rejected. | Transactional uniqueness on active lecturer/offering pair; ensure MySQL-compatible enforcement. |
| Shared allocation | One active AssessmentPlan per term/curriculum module. PlanCategory rows sum exactly to a positive plan total no greater than 100.00 on activation. | Transactional aggregate validation; row checks for positive values and two-decimal precision. |
| Item budget | An item belongs to the offering and matching plan category; allocations cannot exceed category budget. Matching item code, name, category and allocation are required across sections. Before final result submission, required item allocations must equal each category budget. | Transactional aggregate checks and state transition guard. |
| Direct mark | One StudentAssessment per student/item pair; student must belong to the item's offering; direct value is within the item's distributed mark and uses at most two decimal places. Ungraded has no numeric mark; zero remains a graded number. | Row check, unique key and same-offering service validation. State details remain U05. |
| Immutable submitted work | Every submitted version is append-only; correction creates a new version rather than editing prior evidence. | Immutable service operations, audit and storage retention rule. |
| Result freeze | A locked ResultSnapshot copies the evidence needed to reproduce identity, allocation and mark totals. | Atomic lock transaction and snapshot review; no live reads for locked reports. |
| Publication uniqueness | Each publication entry references a locked snapshot; a result cannot be officially published twice within overlapping scopes without an authorized supersession rule. | Serialized scope lock and idempotency; scope/overlap policy remains U06. |
| Import atomicity | Preview has no academic writes; confirm revalidates the actor, scope, digest and revision and commits all staged changes or none. | Actor-bound expiring staging, atomic transaction, idempotent receipt. |
| Historical preservation | Referenced academic records are not hard-deleted. Catalog changes do not alter snapshots. | Restrictive deletion, archive/deactivation, append-only revisions and frozen evidence. |

Aggregate constraints (allocation sums, cross-offering scope, state transitions and publication overlap) cannot be represented as a single row-local check. They require an atomic domain operation and database locking appropriate to MySQL; SQLite-only reasoning is insufficient.

## 5. Logical state machines

### Account and assignment

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Active: authorized activation
    Active --> Deactivated: authorized deactivation
    Deactivated --> Active: authorized reactivation
    Deactivated --> [*]: only if no protected evidence requires retention
```

Import account creation follows U01: a new account starts with its email as the initial password and must change it at first login; existing profiles and names are preserved across term imports. A teaching assignment is active from `assigned_at` until an authorized end event records `ended_at`; multiple lecturers may be active for one offering under U03.

The logical model permits the same account to hold student and lecturer profiles and roles. Role context is selected independently at login and permissions remain role-specific; no implicit permission union is granted.

### Plan and item

```mermaid
stateDiagram-v2
    [*] --> PlanDraft
    PlanDraft --> PlanActive: complete, valid allocation
    PlanActive --> PlanRetired: replaced only when evidence permits
    PlanDraft --> PlanRetired: abandoned draft
```

```mermaid
stateDiagram-v2
    [*] --> ItemDraft
    ItemDraft --> ItemPublished: authorized publication
    ItemDraft --> ItemCancelled: authorized cancellation
    ItemPublished --> ItemCancelled: only when no protected work/evidence blocks it
    ItemPublished --> ItemClosed: availability window ends
```

Calendar-derived availability is not a substitute for a recorded mark/submission lifecycle. U04 requires item code, name, category and allocation to match across sections, while dates and mode may vary. Cancellation remains subject to protected-work and U05 grading-state rules.

### Import batch

```mermaid
stateDiagram-v2
    [*] --> Previewed
    Previewed --> Confirmed: valid actor, unexpired digest and current scope revision
    Previewed --> Rejected: validation failure
    Previewed --> Expired: expiry reached
    Confirmed --> Confirmed: identical retry returns original receipt
```

The confirmation transition is one atomic write. A stale revision, changed digest, changed authorization or partial row failure produces no academic changes.

### Submission, marks and result publication

```mermaid
stateDiagram-v2
    [*] --> NoSubmission
    NoSubmission --> Submitted: create immutable version
    Submitted --> Submitted: add next version under approved resubmission rule
```

Submission state details for missing, late, absent and excused work remain U05; a new version does not overwrite an old one.

```mermaid
stateDiagram-v2
    [*] --> Ungraded
    Ungraded --> Graded: direct mark or explicit resolved status
    Graded --> Graded: audited revision
    Graded --> Released: authorized feedback release
    Released --> Released: audited correction under approved policy
```

U04 now sets two fractional digits, rejects excess precision without rounding, and caps plan totals at 100.00. U05 must define valid resolved statuses and when released marks can be corrected. A numeric zero is a `Graded` value. No missing or absent state is silently converted to zero.

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted: lecturer submits complete evidence
    Submitted --> Returned: reviewer requests correction
    Returned --> Submitted: lecturer resubmits
    Submitted --> Verified: Student Affairs verifies
    Verified --> Locked: freeze snapshots
    Locked --> Published: explicit authorized publication
```

`Published` is a separate explicit action after lock. U06 must authorize correction/supersession and publication scope before those paths are implemented.

```mermaid
stateDiagram-v2
    [*] --> Prepared
    Prepared --> Published: authorized actor confirms
    Prepared --> Cancelled: authorized actor cancels
    Published --> [*]
    Cancelled --> [*]
```

## 6. Provenance, audit and deletion policy

- Keep original actor, event time and reason for placement corrections, assignment changes, mark revisions, result transitions, imports and publication.
- Store revisions/events append-only. Current-state rows may point to the latest revision, but prior evidence remains queryable for audit.
- Preserve all term placements, module enrollments, marks, submissions, locked snapshots and publication entries that have dependent evidence.
- Archive/deactivate referenced users, programs, semesters, modules, curriculum mappings and categories instead of deleting them.
- Permit cleanup only for unreferenced drafts or expired import staging, subject to retention policy U07.
- Do not store source workbooks or attachment bytes in audit metadata. Keep private file content in protected storage with checksum and scan state.
- No legacy-data transfer or import is modeled. All design fixtures remain synthetic.

## 7. Phase 02 walkthrough and review results

| Case | Logical result |
|---|---|
| Same student appears in two terms with new roll and section | One StudentProfile; two TermPlacement rows; one per term. Prior ModuleEnrollment and result evidence stay linked to the earlier placement. |
| Same student repeats a semester | New term placement explicitly stores the same program and semester. No transition or promotion object is required. |
| Student changes program/semester | New placement stores an explicitly configured program and semester pair. The system does not derive CST/CS/CT movement; U02 remains a gate. |
| Sections A, B and unsplit cohort | Three exact ModuleOffering values. A placement links only to the equal section value; empty does not wildcard. |
| Common module across CS and CT | The reusable Module may map to each program's matching-semester ProgramSemester through separate CurriculumModule rows. Under the safe interim rule, offerings and plans remain separate by CurriculumModule; one combined cross-program offering or plan is not inferred. U02/U04 may authorize a shared cohort model later, which would require an explicit eligibility join and one authoritative plan owner. |
| Lecturer reassignment | End the old TeachingAssignment and create a new one. Module, plan, roster and old assignment identity are not rewritten. |
| Mark, lock and publication | StudentAssessment stores the direct student/item mark and status, revisions append audit history, ResultSnapshot freezes evidence, and PublicationEntry references only locked snapshots. |
| Invalid import or duplicate confirmation | Preview has no academic side effects. One atomic confirmation writes rows and one receipt; identical retry returns the receipt. |

The main relationship chains remain coherent: `StudentProfile → TermPlacement → ModuleEnrollment → ModuleOffering`, and `StudentProfile → StudentAssessment → AssessmentItem → AssessmentPlan`. The enrollment chain validates the direct mind-map student/item association. Conceptual uncertainties are separated from invariants; no policy is silently promoted to confirmed.

## 8. Phase 02 acceptance checklist

- [x] Logical entities, responsibilities, attributes and natural/candidate keys are documented.
- [x] Placement, curriculum, offering, roster, assessment and result relationships are normalized and traceable.
- [x] Uniqueness and cross-entity invariants are listed with database vs transactional enforcement boundaries.
- [x] Provenance, audit history and archive/deletion rules are documented.
- [x] Import, account/assignment, plan/item, submission, mark and result lifecycle states are documented with unresolved policy gates.
- [x] Two-term, repeat, program-change, section, common-module, reassignment, frozen-result and import-retry examples were walked through on paper.
- [x] Shared-module representation has a safe logical default: separate CurriculumModule, offering and plan per ProgramSemester; a cross-program shared cohort needs explicit U02/U04 approval.
- [x] U04 assessment categories, shared-plan permissions, section item consistency and two-decimal limits are owner-approved. U05 grading-state and U06 publication-supersession policies remain open and scoped to dependent phases.

### Review evidence

- Reviewed against Phase 00 requirements and the Phase 01 conceptual model on 24 December 2026.
- Walked logical keys and invariants against the synthetic cases above; unresolved institution policy remains explicit.
- `git diff --check` passed. This design-only phase has no application runtime tests.
