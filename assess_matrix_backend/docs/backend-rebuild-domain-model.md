# Backend rebuild conceptual domain model

**Phase:** 01 — complete  
**Authority:** [Requirements baseline](backend-rebuild-requirements.md) and [master plan](backend-rebuild-plan.md)  
**Boundary:** Business concepts, relationships and lifecycles only. Database columns, constraints, API operations and permission implementation belong to later phases.

## 1. Domain map

The model separates stable people and reusable academic definitions from term-specific records and evidence. A student remains one person while their placement changes by term. Teaching and roster membership belong to a particular term offering. Assessment evidence belongs to that offering and remains attached to its historical context.

```mermaid
flowchart LR
    Identity[Stable identity] --> Placement[Term placement]
    Calendar[Academic year and term] --> Placement
    Program[Program and semester] --> Curriculum[Curriculum membership]
    Curriculum --> Offering[Term module offering]
    Calendar --> Offering
    Placement --> Membership[Module enrollment]
    Offering --> Membership
    Lecturer[Stable lecturer identity] --> Assignment[Term offering assignment]
    Offering --> Assignment
    Offering --> Plan[Shared assessment plan]
    Plan --> Item[Offering assessment item]
    Membership --> Submission[Student submission]
    Item --> Submission
    Membership --> Mark[Direct mark and feedback]
    Item --> Mark
    Mark --> Review[Reviewed result evidence]
    Review --> Publication[Official publication]
```

## 1.1 Source mindmap alignment

The owner-provided mindmap is retained as [the Phase 01 source sketch](mind-map.png).
Its academic year
contains Term 1 and Term 2, each with its own dates. Its student roll/name/email,
program, semester and optional section are represented as stable student identity
plus a term placement. Lecturer identity stays stable, while responsibility for
a module is represented by a term offering assignment.

The sketch associates a lecturer with a module and assessment plan. The approved
rebuild direction refines those links: a lecturer is assigned to an offering,
not embedded in the reusable module or shared plan. Sections of the same
curriculum module in one term share category allocations; assignments and
scheduled items can be offering-specific within the confirmed policy. The
sketch’s “Student’s Assessment” becomes a student module enrollment plus
item-level direct mark and review evidence. Item marks are bounded by the plan’s
category allocation; no weighting conversion is implied.

The mindmap uses roll number in its student branch. The owner confirmed email
as the stable account identity and that the university has no separate student
or lecturer codes. Roll number belongs to a student’s placement in a particular
term. “Semester id” in the sketch is the configured
program-semester concept here; physical IDs and their exact meaning are deferred
to Phase 02.

## 2. Business entity catalog

| Concept | Lifetime and responsibility | Key relationship |
|---|---|---|
| User identity | Stable account and authentication identity; account lifecycle and role are managed independently of term records. | May have a student profile, lecturer profile, or both only if policy permits. |
| Student profile | Stable profile linked one-to-one to an account identified by normalized email; no separate institutional code. | Has placements in multiple terms; one profile is not recreated for a new roll number. |
| Lecturer profile | Stable profile linked one-to-one to an account identified by normalized email; no separate institutional code. | Receives time-bounded assignments to term offerings. |
| Academic year | Reusable calendar grouping for the institution’s academic cycle. | Contains its terms. |
| Term | Time-bounded academic instance within a year. Term 1 and Term 2 have their own dates. | Owns placements, offerings, imports and term-specific evidence. |
| Program | Configured academic program such as CST, CS or CT. | Defines semesters and participates in curriculum eligibility. |
| Semester | Configured study level within a program. It does not imply that a student advances automatically. | Used by a term placement and curriculum membership. |
| Module | Reusable catalog identity for a taught subject, with its university semester number. | May be included in explicit program-semester mappings whose semester matches the module. |
| Curriculum membership | States that a module is available to a program/semester combination under an explicit curriculum definition. | Can support more than one program when explicitly configured. |
| Term placement | A student’s explicit program, semester, roll number and optional section for one term. | Belongs to one student and one term; does not overwrite prior placements. |
| Module offering | A curriculum module delivered in a term to an exact section or an unsplit cohort. | Owns the offering roster, teaching assignments and assessment activities. |
| Module enrollment | A student’s membership in one offering for the term. | Connects a term placement to the offering it qualifies for. |
| Teaching assignment | A lecturer’s responsibility for an offering during an active interval. | Separate from module catalog and assessment plan; multiple lecturers may serve one offering, with write access scoped to their responsible section and read access to other sections in the same module cohort. |
| Assessment plan | Shared category allocation for a curriculum module in a term. | Shared across that module’s sections; item activities are attached to offerings. |
| Assessment category | Reusable classification for an allocated part of a plan. | A plan assigns an authorized allocation to each category. |
| Assessment item | A specific activity for one offering, with an allocated mark limit and schedule. | Belongs to one category in that offering’s shared plan. |
| Submission | A student’s response to an item, with an immutable sequence of submitted versions when versioning is needed. | Belongs to the student’s module enrollment and an item in the same offering. |
| Student mark | A lecturer’s direct obtained mark and feedback for a student and item. | Zero is a numeric mark; ungraded, absent and excused remain distinct states pending U05. |
| Result review | The human review and verification lifecycle for an offering’s completed evidence. | Locked evidence is frozen for later publication. |
| Result snapshot | Immutable evidence of identities, plan, items, marks and totals at lock time. | Referenced by an explicit publication. |
| Publication | An authorized event making selected locked results official. | Never created by a schedule or reminder. |
| Import batch and receipt | Temporary preview/confirmation context and durable evidence of a successful term workbook import. | Preview is side-effect free; confirmation is atomic and replay-safe. |
| Audit event | Trace of a meaningful authorized change or lifecycle transition. | Identifies actor, target, time and safe metadata without retaining secrets or raw workbook content. |

## 3. Conceptual relationships and cardinalities

```mermaid
erDiagram
    ACADEMIC_YEAR ||--|{ TERM : contains
    STUDENT ||--o{ TERM_PLACEMENT : has
    TERM ||--o{ TERM_PLACEMENT : records
    PROGRAM ||--|{ SEMESTER : configures
    SEMESTER ||--o{ CURRICULUM_MEMBERSHIP : includes
    MODULE ||--o{ CURRICULUM_MEMBERSHIP : appears_in
    TERM ||--o{ MODULE_OFFERING : delivers
    CURRICULUM_MEMBERSHIP ||--o{ MODULE_OFFERING : contextualizes
    TERM_PLACEMENT ||--o{ MODULE_ENROLLMENT : qualifies_for
    MODULE_OFFERING ||--o{ MODULE_ENROLLMENT : contains
    LECTURER ||--o{ TEACHING_ASSIGNMENT : receives
    MODULE_OFFERING ||--o{ TEACHING_ASSIGNMENT : assigns
    TERM ||--o{ ASSESSMENT_PLAN : scopes
    CURRICULUM_MEMBERSHIP ||--o{ ASSESSMENT_PLAN : allocates
    ASSESSMENT_PLAN ||--|{ PLAN_CATEGORY : divides
    ASSESSMENT_CATEGORY ||--o{ PLAN_CATEGORY : classifies
    MODULE_OFFERING ||--o{ ASSESSMENT_ITEM : schedules
    PLAN_CATEGORY ||--o{ ASSESSMENT_ITEM : budgets
    MODULE_ENROLLMENT ||--o{ SUBMISSION : makes
    ASSESSMENT_ITEM ||--o{ SUBMISSION : receives
    MODULE_ENROLLMENT ||--o{ STUDENT_MARK : earns
    ASSESSMENT_ITEM ||--o{ STUDENT_MARK : assesses
    MODULE_OFFERING ||--o{ RESULT_REVIEW : reviews
    RESULT_REVIEW ||--o{ RESULT_SNAPSHOT : freezes
    RESULT_SNAPSHOT ||--o{ PUBLICATION_ENTRY : appears_in
    PUBLICATION ||--|{ PUBLICATION_ENTRY : includes
```

The diagram expresses business relationships, not database nullability or required minimum counts. Exact keys, optionality, uniqueness, deletion rules and cross-entity invariants are deferred to Phase 02.

## 4. Membership and offering lifecycle

```mermaid
stateDiagram-v2
    [*] --> WorkbookPrepared
    WorkbookPrepared --> Previewed: validate scoped term workbook
    Previewed --> Rejected: validation errors
    Previewed --> Confirmed: authorized atomic confirmation
    Rejected --> WorkbookPrepared: correct source workbook
    Confirmed --> PlacementRecorded
    PlacementRecorded --> OfferingsDerived: explicit curriculum and exact section match
    OfferingsDerived --> ModuleMembershipsRecorded
    ModuleMembershipsRecorded --> Historical: term closes or later placement is recorded
    Historical --> [*]
```

Omission from a later workbook is not a removal instruction. A later term can record a repeated semester, different program, roll or section while preserving the earlier placement and its evidence. A blank section identifies an unsplit cohort and never matches a named section.

## 5. Assessment and result lifecycle

```mermaid
stateDiagram-v2
    [*] --> PlanDraft
    PlanDraft --> PlanActive: authorized allocation is complete
    PlanActive --> ItemsScheduled: offering activities are configured
    ItemsScheduled --> WorkRecorded: submissions and direct marks accrue
    WorkRecorded --> ReadyForSubmission: required grading states are resolved
    ReadyForSubmission --> LecturerSubmitted
    LecturerSubmitted --> Returned: reviewer requests correction
    Returned --> WorkRecorded: lecturer corrects evidence
    LecturerSubmitted --> Verified: Student Affairs verifies
    Verified --> Locked: evidence is frozen
    Locked --> Published: authorized person explicitly publishes
    Locked --> [*]
    Published --> [*]
```

The result model must preserve exact mark evidence and a reproducible snapshot. Schedules and notifications may inform users about work or review, but cannot perform the `Published` transition. U04 governs allocation precision and rounding; U05 governs unresolved grading states; U06 governs correction and supersession after lock or publication.

## 6. Scenario walkthroughs

### Student across two terms

In Term 1, synthetic student `STU-001` is placed in CS semester 3, roll `0031`, section A. In Term 2, the same stable profile is explicitly placed in CS semester 3 again, now roll `0044`, section B. This is a new term placement and does not mutate the earlier placement. There is no progression operation or marks-based decision in this lifecycle.

For a program-change case, synthetic student `STU-002` has a Term 1 placement
in CST semester 2 and a Term 2 placement in CS semester 3. The Term 2 placement
must be explicitly present and allowed by the institution’s configured
curriculum. The model does not derive CS from CST, decide that the student passed,
or advance the semester. U02 remains open, so this walkthrough demonstrates the
record shape and the gate rather than asserting that the transition is an
institutional rule.

### Offering and exact cohort membership

For the same module curriculum membership and term, the model can represent section A, section B, and an explicitly unsplit offering. A placement in section A can qualify only for the matching A offering; a B placement qualifies only for B. An unsplit placement qualifies for the unsplit offering. It does not match either named section, and named sections do not implicitly match an unsplit offering. A module shared by CS and CT requires explicit curriculum memberships for each applicable program/semester.

The program walkthrough uses CST semester 1, CS semester 3 and CT semester 3 as
separate configured placements. A module can be available to CS and CT only when
both curriculum memberships are explicitly recorded. Its code or title alone
does not establish common-module eligibility. A CST placement does not join a
CS/CT offering without an explicit compatible curriculum membership. Actual
semester ranges, shared modules and electives remain subject to U02.

### Lecturer changes

Lecturers are identified by normalized email and assigned to term offerings. Multiple lecturers may be concurrently assigned to one offering; each submits within their responsibility and may view students in other sections of the same module cohort. The module identity and prior assignment evidence remain intact. The model does not place a lecturer on the reusable module or shared assessment plan.

### Marks and official results

A student has one mark context per module enrollment and assessment item. A recorded zero is graded; an unresolved absence or excused state is not converted to zero. After all required states are resolved, a lecturer submits the result for review. Student Affairs verifies and locks a snapshot; an authorized actor explicitly publishes it. A later catalog rename cannot rewrite the frozen snapshot.

## 7. Phase 01 review notes and open dependencies

- Relationships separate permanent identity/catalog from term placement and offering evidence.
- The student-to-roster path is `Student → TermPlacement → ModuleEnrollment → ModuleOffering`.
- The offering-to-mark path is `ModuleOffering → AssessmentItem → StudentMark`, with the student context through `ModuleEnrollment`.
- Repeated semester, changed program/roll/section and lecturer assignment changes fit without automatic progression or overwriting history.
- Paper walkthrough covered Term 1/Term 2, same-semester repeat, explicit CST-to-CS placement, CST/CS/CT membership examples, exact A/B/unsplit roster eligibility, lecturer reassignment and frozen publication evidence. U02 and U03 decisions are now resolved by the owner.
- U01–U07 remain the requirements authority. U01–U03 decisions and U06 workbook setup permission are recorded. Mark precision/status rules, correction policy and retention details remain open where they affect later phases.
- No logical columns, API operations, OpenAPI schemas or Django models are approved by this conceptual document.

## 8. Acceptance checklist

- [x] Conceptual catalog separates stable identities/catalog from term-specific records and evidence.
- [x] Relationships cover enrollment, offerings, teaching, assessment, marks, result review and publication.
- [x] Lifecycle diagrams show workbook confirmation and human-controlled official publication.
- [x] Two-term repeated-semester, changed program/roll/section, shared module, lecturer-change, result snapshot and exact section/unsplit scenarios are walked through above.
- [x] CST/CS/CT and common-module examples keep unresolved U02 rules explicit.
- [x] Student-to-roster and offering-to-mark relationship chains were checked against the walkthroughs above.
