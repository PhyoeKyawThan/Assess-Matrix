# Backend rebuild logical data model

**Phase:** 02 — in progress  
**Authority:** [Requirements baseline](backend-rebuild-requirements.md), [conceptual model](backend-rebuild-domain-model.md), and [master plan](backend-rebuild-plan.md)  
**Boundary:** Logical entities, attributes, keys, relationships, invariants, provenance and lifecycle states. Physical field types, database-specific constraints/indexes, API schemas and Django models remain out of scope until their phases.

## 1. Logical modeling rules

1. Stable people and reusable academic catalog concepts are separate from term placements and term activity.
2. A student has one term placement per term. Roll number, program, semester and section describe that placement; a later placement does not edit the prior one.
3. Module enrollment is recorded for historical roster evidence, even when it is derived from placement and curriculum membership.
4. A module offering belongs to one term and one exact cohort definition. An empty section means an unsplit cohort and is distinct from every named section.
5. A shared assessment plan is scoped to a term and curriculum module. Lecturer assignments attach to offerings, not to the reusable module or plan.
6. Marks are direct values against item allocations. No raw-maximum conversion, weighted contribution or implicit zero is represented.
7. Locked result snapshots and publication manifests are immutable evidence. Later catalog and placement changes do not rewrite them.
8. A policy marked open under U01–U07 stays open in this model. The interim behavior is modeled only as a guard, not as an institution-confirmed rule.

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
    CURRICULUM_MODULE ||--o{ ASSESSMENT_PLAN : allocates
    ASSESSMENT_PLAN ||--|{ PLAN_CATEGORY : divides
    ASSESSMENT_CATEGORY ||--o{ PLAN_CATEGORY : classifies
    PLAN_CATEGORY ||--o{ ASSESSMENT_ITEM : bounds
    MODULE_OFFERING ||--o{ ASSESSMENT_ITEM : schedules
    MODULE_ENROLLMENT ||--o{ STUDENT_MARK : earns
    ASSESSMENT_ITEM ||--o{ STUDENT_MARK : assesses
    STUDENT_MARK ||--o{ MARK_REVISION : records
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

The diagram shows logical ownership and relationship paths. Exact minimum counts, physical identifiers and database enforcement are finalized in Phase 03. A shared plan is unique by the term and curriculum module pair; its categories are independent of lecturer assignment. A reusable module may have more than one CurriculumModule mapping, but under the safe U02 interim rule each CurriculumModule belongs to exactly one ProgramSemester. A cross-program combined offering is not inferred.

## 3. Entity and attribute dictionary

`PK`, `FK`, `UQ` and `AK` mean primary key, foreign key, unique candidate key and alternate/candidate natural key. “Stable” means the concept survives term changes; it does not prescribe a physical identifier format.

### Identity and academic catalog

| Entity | Logical attributes | Keys and meaning |
|---|---|---|
| UserAccount | account key, normalized login identifier, credential verifier, active state, display name, contact email, created/updated times | `PK account key`; `AK normalized login identifier`. Login identifier source and profile creation/activation remain U01. Never expose the credential verifier. |
| RoleAssignment | role-assignment key, account key, role code, active state, assigned-by, assigned-at, ended-at | `PK role-assignment key`; `FK account key`; `UQ(account key, role code)` for active assignments. Role code is Administrator, Student Affairs, Lecturer or Student. |
| StudentProfile | student profile key, account key, institution-issued student code, profile state | `PK student profile key`; `UQ account key`; `AK student code`. Roll number is deliberately absent. |
| LecturerProfile | lecturer profile key, account key, institution-issued lecturer code, profile state | `PK lecturer profile key`; `UQ account key`; `AK lecturer code`. |
| AcademicYear | year key, display label, start date, end date, lifecycle state | `PK year key`; `AK display label`. End must not precede start. |
| Term | term key, year key, term number, start date, end date, setup revision, lifecycle state | `PK term key`; `FK year key`; `UQ(year key, term number)`. Term number is 1 or 2; date range must lie within its year and not overlap its sibling term. |
| Program | program key, stable program code, display name, active state | `PK program key`; `AK program code`. CST, CS and CT are configuration values, not assumptions about duration. |
| ProgramSemester | program-semester key, program key, configured semester number, active state | `PK program-semester key`; `FK program key`; `UQ(program key, semester number)`. Only explicitly configured numbers are valid. |
| Module | module key, stable module code, display name, active state | `PK module key`; `AK module code`, subject to U02 if institutional code namespaces differ. |
| CurriculumModule | curriculum-module key, module key, program-semester key, active state, effective-term bounds if institutionally required | `PK curriculum-module key`; `FK` to Module and ProgramSemester; `UQ(module key, program-semester key)`. One mapping represents one program-semester eligibility. A reusable Module can map to several program-semesters, but those mappings have separate offerings/plans unless policy explicitly approves a shared cohort model. |

### Placement, delivery and teaching

| Entity | Logical attributes | Keys and meaning |
|---|---|---|
| TermPlacement | placement key, student profile key, term key, program-semester key, roll number, canonical section, placement state, recorded-by, recorded-at, revision | `PK placement key`; `FK` to StudentProfile, Term and ProgramSemester; `UQ(student profile key, term key)`. Program is derived through ProgramSemester. Roll-number uniqueness scope is unresolved and must not be guessed. |
| PlacementRevision | revision key, placement key, prior and resulting placement values, reason, actor, event time | `PK revision key`; `FK placement key`. Append-only evidence for approved corrections. Does not create a second active placement for the same student and term. |
| ModuleOffering | offering key, term key, curriculum-module key, canonical section, offering state, created-at | `PK offering key`; `FK` to Term and CurriculumModule; `UQ(term key, curriculum-module key, canonical section)`. Empty section is a real unsplit cohort value. |
| ModuleEnrollment | module-enrollment key, offering key, term-placement key, membership state, source/reason, created-at, ended-at if applicable | `PK module-enrollment key`; `UQ(offering key, term-placement key)`. The placement and offering must agree on term, curriculum eligibility and exact section. A retained row records roster history. |
| TeachingAssignment | assignment key, offering key, lecturer profile key, assigned-at, ended-at, responsibility state, actor and reason | `PK assignment key`; `FK` to ModuleOffering and LecturerProfile. Assignment history is retained. Interim behavior allows one active responsible assignment per offering; co-teaching and edit/submit authority remain U03. |

### Assessment and learner work

| Entity | Logical attributes | Keys and meaning |
|---|---|---|
| AssessmentCategory | category key, stable category code, display name, active state | `PK category key`; `AK category code`. Category catalog is reusable. |
| AssessmentPlan | plan key, term key, curriculum-module key, total allocated marks, lifecycle state, revision, actor/time | `PK plan key`; `UQ(term key, curriculum-module key)`. Shared by the exact curriculum module’s offerings in that term. |
| PlanCategory | plan-category key, plan key, category key, allocated marks | `PK plan-category key`; `UQ(plan key, category key)`. Allocations are positive; their sum must equal the plan total when the plan activates. |
| AssessmentItem | item key, plan-category key, offering key, stable item code, name, allocated marks, mode, availability interval, lifecycle state, revision | `PK item key`; `UQ(offering key, item code)`. Its category plan and offering must match. Allocation is positive and cannot exceed the category budget in aggregate. |
| Submission | submission key, module-enrollment key, item key, current state, created-at | `PK submission key`; `UQ(module-enrollment key, item key)`. Enrollment and item must belong to the same offering. |
| SubmissionVersion | version key, submission key, sequential version number, submitted-at, text/URL payload, request replay key | `PK version key`; `UQ(submission key, version number)` and unique replay key within its defined scope. Submitted versions are immutable. |
| Attachment | attachment key, version key, private storage reference, checksum, byte count, media type, scan state, created-at | `PK attachment key`; `FK version key`. Content is private and its lifecycle/retention remains subject to U07. |
| Extension | extension key, module-enrollment key, item key, revised deadline, actor, reason, created-at | `PK extension key`; `UQ(module-enrollment key, item key)` for the current approved extension. Same-offering and deadline rules apply. |
| StudentMark | mark key, module-enrollment key, item key, obtained marks, grading state, feedback, release time, revision | `PK mark key`; `UQ(module-enrollment key, item key)`. Numeric value is within 0..item allocation. A zero is graded; unresolved states are not zeros. Precision and state vocabulary remain U04/U05. |
| MarkRevision | mark-revision key, mark key, prior/new value and state, actor, reason, event time | `PK mark-revision key`; `FK mark key`. Append-only evidence for every accepted change/release. |

### Review, import and operational evidence

| Entity | Logical attributes | Keys and meaning |
|---|---|---|
| ResultSheet | result-sheet key, offering key, version, lifecycle state, submitted-by, verified-by, locked-at, revision | `PK result-sheet key`; `UQ(offering key, version)`. Exactly one current review version is permitted per offering unless an explicit returned/revision path creates a successor. |
| ResultSnapshot | snapshot key, result-sheet key, module-enrollment key, frozen identity/placement, curriculum, plan/category/item and mark evidence, exact totals, created-at | `PK snapshot key`; `UQ(result-sheet key, module-enrollment key)`. Captures display/evaluation evidence at lock time; no post-lock recomputation from mutable rows. |
| Publication | publication key, term key, selected scope, lifecycle state, revision, published-by, published-at, idempotency key | `PK publication key`; unique idempotency key in actor/scope. Official event time is the human action time. Scope and supersession rules remain U06. |
| PublicationEntry | publication-entry key, publication key, snapshot key | `PK publication-entry key`; `UQ(publication key, snapshot key)`. Prevent overlapping active publication of the same result unless U06 authorizes a supersession process. |
| ImportBatch | batch key, kind, requested term scope, actor, source digest, preview digest, base revision, expires-at, lifecycle state, normalized staged changes | `PK batch key`; actor/scope bound. Preview staging is not academic state. Raw workbook bytes are not retained by default. |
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
| Curriculum eligibility | A placement’s ProgramSemester must have the CurriculumModule that backs an offering. No inferred progression, cross-program mapping or elective membership. | Service-level membership validation plus foreign keys. |
| Exact cohort | Placement section equals offering section after canonicalization. Empty equals empty only. | Canonical section representation plus transaction validation. |
| Offering roster | A ModuleEnrollment links one placement to an eligible offering in the same term. Duplicate retries reuse the same membership. | Unique key, same-scope service checks and locking on concurrent creation. |
| Assignment responsibility | Active assignment scope is offering-specific. Provision one active responsible lecturer until U03 resolves co-teaching. | Conditional uniqueness or locked service invariant, selected after MySQL review. |
| Shared allocation | One active AssessmentPlan per term/curriculum-module. PlanCategory rows sum exactly to the plan total on activation. | Transactional aggregate validation; row checks for positive values. |
| Item budget | An item belongs to the offering and matching plan category; allocations cannot exceed category budget. Before final result submission, required item allocations must satisfy the approved completeness rule. | Transactional aggregate checks and state transition guard; exact policy remains U04. |
| Direct mark | One StudentMark per enrollment/item pair, same offering, direct value within allocation. Ungraded has no numeric mark; zero remains a graded number. | Row check, unique key and same-offering service validation. Precision/state details remain U04/U05. |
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

Account creation and permanent deletion policy remain subject to U01/U07. A teaching assignment is active from `assigned_at` until an authorized end event records `ended_at`; a reassignment ends one record and creates another. Co-teaching stays gated by U03.

The logical model permits recorded role assignments but does not grant an
implicit union of role permissions. Whether one account may hold multiple active
roles remains unresolved under U01 and must be confirmed before
account/permission implementation.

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

Calendar-derived availability is not a substitute for a recorded mark/submission lifecycle. Exact item consistency across sections and cancellation behavior remain U04/U05 dependencies.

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

U04/U05 must define valid resolved statuses, precision, rounding and when released marks can be corrected. A numeric zero is a `Graded` value. No missing or absent state is silently converted to zero.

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
| Same student repeats a semester | New term placement explicitly selects the same ProgramSemester. No transition or promotion object is required. |
| Student changes program/semester | New placement references an explicitly configured ProgramSemester. The system does not derive CST/CS/CT movement; U02 remains a gate. |
| Sections A, B and unsplit cohort | Three exact ModuleOffering values. A placement links only to the equal section value; empty does not wildcard. |
| Common module across CS and CT | The reusable Module may map to each ProgramSemester through a separate CurriculumModule. Under the safe interim rule, offerings and plans remain separate by CurriculumModule; one combined cross-program offering or plan is not inferred. U02/U04 may authorize a shared cohort model later, which would require an explicit eligibility join and one authoritative plan owner. |
| Lecturer reassignment | End the old TeachingAssignment and create a new one. Module, plan, roster and old assignment identity are not rewritten. |
| Mark, lock and publication | StudentMark stores the direct mark and status, revisions append audit history, ResultSnapshot freezes evidence, and PublicationEntry references only locked snapshots. |
| Invalid import or duplicate confirmation | Preview has no academic side effects. One atomic confirmation writes rows and one receipt; identical retry returns the receipt. |

The main relationship chains remain coherent: `StudentProfile → TermPlacement → ModuleEnrollment → ModuleOffering`, and `ModuleOffering → AssessmentItem → StudentMark` with the student context supplied by ModuleEnrollment. Conceptual uncertainties are separated from invariants; no policy is silently promoted to confirmed.

## 8. Phase 02 acceptance checklist

- [x] Logical entities, responsibilities, attributes and natural/candidate keys are documented.
- [x] Placement, curriculum, offering, roster, assessment and result relationships are normalized and traceable.
- [x] Uniqueness and cross-entity invariants are listed with database vs transactional enforcement boundaries.
- [x] Provenance, audit history and archive/deletion rules are documented.
- [x] Import, account/assignment, plan/item, submission, mark and result lifecycle states are documented with unresolved policy gates.
- [x] Two-term, repeat, program-change, section, common-module, reassignment, frozen-result and import-retry examples were walked through on paper.
- [x] Shared-module representation has a safe logical default: separate CurriculumModule, offering and plan per ProgramSemester; a cross-program shared cohort needs explicit U02/U04 approval.
- [x] U04/U05/U06 precision, grading-state and publication-supersession policies remain open and are carried into Phase 03 as scoped contract/schema decisions.

### Review evidence

- Reviewed against Phase 00 requirements and the Phase 01 conceptual model on 24 December 2026.
- Walked logical keys and invariants against the synthetic cases above; unresolved institution policy remains explicit.
- `git diff --check` passed. This design-only phase has no application runtime tests.
