# Backend physical schema proposal

**Phase:** 03 — physical schema design; B03.2 complete, subject to implementation verification  
**Status:** Identity, catalog, enrollment, academic import, approved v2.9 people import, approved v2.10 assessment schemas and Phase09 submission/version/extension tables are represented in Django. Assessment migrations 0009 and assessments.0001 and Phase09 `submissions.0001_initial`–`0002_assessmentextension` are applied on configured MySQL; model-to-migration drift is clear. The configured database account cannot create Django's isolated MySQL test database, so transaction/lock verification is outstanding. Attachment, result, publication and notification tables remain later-phase scope.
**Authority:** [Requirements](backend-rebuild-requirements.md), [logical model](backend-logical-data-model.md), and [master plan](backend-rebuild-plan.md).

## 0. Mind map alignment

The supplied mind map is the source for the core academic concepts. The first version of this proposal was too easy to read as a different model: the assessment plan omitted the map's lecturer and schedule, and the direct Student–Assessment Item relationship was not explained. This revision makes the mapping explicit.

| Mind map concept | Physical representation | Why it is split or extended |
|---|---|---|
| Academic Year and Term 1/2 dates | `am_academic_year` → `am_term` | Each term stores its own dates and number. |
| Student: roll, name, email, semester, section, program | `am_student_profile` + `am_user_account` + `am_term_placement` | Name/email belong to the account. `am_term_placement` has explicit `program_id` and `semester_number` columns with the term, roll and section, so the map's student placement fields are directly visible and historical. |
| Lecturer: lecturer ID, name, email | `am_lecturer_profile` → `am_user_account` | The university has no separate lecturer code; email identifies the account and the profile's database ID is internal. |
| Module: lecturer, semester, name, code, program | `am_module` + `am_curriculum_module` + `am_module_offering` + `am_teaching_assignment` | Catalog identity, program-semester eligibility, term/section delivery and lecturer assignment are separate rows. A lecturer change does not alter reusable module identity. |
| Module Assignment: lecturer, module, optional section, semester | `am_module_offering` + `am_teaching_assignment` | Offering carries term, curriculum module and section; assignment connects a lecturer to that delivered offering. |
| Semester | `am_program_semester` | Semester number is scoped to a program. |
| Assessment Plan: module, catalog, total mark, schedule | `am_assessment_plan` + `am_plan_category` | One term-and-curriculum-module plan is shared by all section offerings. Active teaching assignments determine which lecturers may work within its scope. Category rows record catalog allocations in the plan total. |
| Assessment Item: plan, name, distributed mark | `am_assessment_item` | Each item points directly to the plan and stores its name and distributed mark; category association is retained for category budgets. |
| Student's Assessment: student, item, total mark | `am_student_assessment` | Direct `student_profile_id`, `assessment_item_id` and `total_mark` columns match the map. The write operation validates that the student is enrolled in the item's offering. |

The map does not specify accounts, submissions, audit, result locking/publication, imports or notifications. Those supporting tables remain separate proposed scope; they do not change the core relationships above.

## 1. Naming and storage conventions

- Every table uses the `am_` prefix and lowercase `snake_case`. Django models must set `Meta.db_table` to the exact name below; implicit Django table naming is not the contract.
- Every primary key is `id BIGINT AUTO_INCREMENT` (`BigAutoField`). Foreign keys use `<singular_entity>_id` with the same type. IDs are internal and are not used as workbook identifiers or authorization proof.
- Use InnoDB and `utf8mb4`. Choose and pin a case/accent collation before the first production migration; normalize institution codes in application validation and retain their display form separately where needed.
- Use `VARCHAR` for lifecycle and role codes, with application choices and named check constraints where supported. Do not use MySQL `ENUM` for evolving business states.
- Store instants as timezone-aware Django `DateTimeField` values (`DATETIME(6)` in MySQL), with `USE_TZ=True` and UTC at rest. Academic calendar dates are `DATE`.
- Store plan totals, category allocations, item allocations, and direct marks as exact `DECIMAL(5,2)` values. U04 caps a plan total at `100.00`; reject excess precision without rounding. Item and category allocations remain positive, and direct marks remain bounded by their item allocation.
- Use `JSON` only for bounded, non-authoritative metadata and frozen structured evidence. Do not put searchable identity, permission, or relational facts only in JSON.
- Use `RESTRICT` for academic foreign keys and append-only evidence. Operational staging and unreferenced drafts may be cleaned only under an approved retention rule. Avoid cascades that erase academic history.
- New migration history belongs only to this project and a newly provisioned database. No legacy database or data migration is authorized. Initial migration must be reviewed against the disposable MySQL database before application use.

## 2. Physical table and column names

Notation: `PK` primary key, `FK` foreign key, `UQ` unique constraint, `NN` not null. `created_at` and `updated_at` are UTC timestamps unless the table is append-only (then only `created_at` is listed). Nullable values are explicitly marked `NULL`; all other listed columns are `NOT NULL`. Django-managed timestamps should use `auto_now_add` / `auto_now` only when they match the stated lifecycle semantics.

### Identity and academic catalog

| Table | Columns (`name type [key/nullability]`) |
|---|---|
| `am_user_account` | `id BIGINT PK`; `login_id VARCHAR(254) UQ NN`; `email VARCHAR(254) UQ NN`; `password VARCHAR(128) NN`; `password_change_required BOOLEAN NN`; `display_name VARCHAR(200) NN`; `is_active BOOLEAN NN`; `created_at DATETIME(6) NN`; `updated_at DATETIME(6) NN` |
| `am_role_assignment` | `id BIGINT PK`; `user_account_id BIGINT FK NN`; `role_code VARCHAR(32) NN`; `is_active BOOLEAN NN`; `assigned_by_id BIGINT FK NULL`; `assigned_at DATETIME(6) NN`; `ended_at DATETIME(6) NULL` |
| `am_student_profile` | `id BIGINT PK`; `user_account_id BIGINT FK UQ NN`; `profile_state VARCHAR(24) NN`; `created_at DATETIME(6) NN`; `updated_at DATETIME(6) NN` |
| `am_lecturer_profile` | `id BIGINT PK`; `user_account_id BIGINT FK UQ NN`; `profile_state VARCHAR(24) NN`; `created_at DATETIME(6) NN`; `updated_at DATETIME(6) NN` |
| `am_academic_year` | `id BIGINT PK`; `label VARCHAR(32) UQ NN`; `start_date DATE NN`; `end_date DATE NN`; `state VARCHAR(24) NN`; `revision INT UNSIGNED NN`; `created_at DATETIME(6) NN`; `updated_at DATETIME(6) NN` |
| `am_term` | `id BIGINT PK`; `academic_year_id BIGINT FK NN`; `term_number SMALLINT UNSIGNED NN`; `start_date DATE NN`; `end_date DATE NN`; `setup_revision INT UNSIGNED NN`; `assessment_revision INT UNSIGNED NN`; `state VARCHAR(24) NN`; `created_at DATETIME(6) NN`; `updated_at DATETIME(6) NN` |
| `am_term_program` | `id BIGINT PK`; `term_id BIGINT FK NN`; `program_id BIGINT FK NN`; `is_active BOOLEAN NN`; `revision INT UNSIGNED NN`; `created_at DATETIME(6) NN`; `updated_at DATETIME(6) NN` |
| `am_term_program_semester` | `id BIGINT PK`; `term_program_id BIGINT FK NN`; `program_semester_id BIGINT FK NN`; `is_active BOOLEAN NN`; `revision INT UNSIGNED NN`; `created_at DATETIME(6) NN`; `updated_at DATETIME(6) NN` |
| `am_term_curriculum_module` | `id BIGINT PK`; `term_program_semester_id BIGINT FK NN`; `curriculum_module_id BIGINT FK NN`; `is_active BOOLEAN NN`; `revision INT UNSIGNED NN`; `created_at DATETIME(6) NN`; `updated_at DATETIME(6) NN` |
| `am_program` | `id BIGINT PK`; `code VARCHAR(32) UQ NN`; `name VARCHAR(120) NN`; `is_active BOOLEAN NN`; `revision INT UNSIGNED NN`; `created_at DATETIME(6) NN`; `updated_at DATETIME(6) NN` |
| `am_program_semester` | `id BIGINT PK`; `program_id BIGINT FK NN`; `semester_number SMALLINT UNSIGNED NN`; `is_active BOOLEAN NN`; `revision INT UNSIGNED NN`; `created_at DATETIME(6) NN`; `updated_at DATETIME(6) NN` |
| `am_module` | `id BIGINT PK`; `code VARCHAR(64) UQ NN`; `name VARCHAR(200) NN`; `semester_number SMALLINT UNSIGNED NN`; `is_active BOOLEAN NN`; `revision INT UNSIGNED NN`; `created_at DATETIME(6) NN`; `updated_at DATETIME(6) NN` |
| `am_curriculum_module` | `id BIGINT PK`; `module_id BIGINT FK NN`; `program_semester_id BIGINT FK NN`; `is_active BOOLEAN NN`; `revision INT UNSIGNED NN`; `created_at DATETIME(6) NN`; `updated_at DATETIME(6) NN` |

### Term placement, delivery and teaching

| Table | Columns (`name type [key/nullability]`) |
|---|---|
| `am_term_placement` | `id BIGINT PK`; `student_id BIGINT FK NN`; `term_id BIGINT FK NN`; `program_id BIGINT FK NN`; `semester_number SMALLINT UNSIGNED NN`; `roll_number VARCHAR(64) NN`; `section_code VARCHAR(32) NN DEFAULT ''`; `state VARCHAR(16) NN`; `revision INT UNSIGNED NN`; `created_at DATETIME(6) NN` |
| `am_placement_revision` | `id BIGINT PK`; `term_placement_id BIGINT FK NN`; `revision_number INT UNSIGNED NN`; `before_values JSON NULL`; `after_values JSON NN`; `reason VARCHAR(1000) NN`; `actor_id BIGINT FK NN`; `created_at DATETIME(6) NN` |
| `am_module_offering` | `id BIGINT PK`; `term_id BIGINT FK NN`; `curriculum_module_id BIGINT FK NN`; `section_code VARCHAR(32) NN DEFAULT ''`; `state VARCHAR(16) NN`; `created_at DATETIME(6) NN` |
| `am_module_enrollment` | `id BIGINT PK`; `module_offering_id BIGINT FK NN`; `term_placement_id BIGINT FK NN`; `membership_state VARCHAR(16) NN`; `created_at DATETIME(6) NN`; `ended_at DATETIME(6) NULL` |
| `am_teaching_assignment` | `id BIGINT PK`; `module_offering_id BIGINT FK NN`; `lecturer_id BIGINT FK NN`; `active_pair_key VARCHAR(64) UQ NULL`; `responsibility_code VARCHAR(24) NN`; `assigned_at DATETIME(6) NN`; `ended_at DATETIME(6) NULL` |

### Assessment, submissions and marks

| Table | Columns (`name type [key/nullability]`) |
|---|---|
| `am_assessment_category` | `id BIGINT PK`; `code VARCHAR(64) UQ NN`; `name VARCHAR(120) NN`; `is_active BOOLEAN NN`; `revision INT UNSIGNED NN DEFAULT 1`; `created_at DATETIME(6) NN`; `updated_at DATETIME(6) NN` |
| `am_assessment_plan` | `id BIGINT PK`; `term_id BIGINT FK NN`; `curriculum_module_id BIGINT FK NN`; `total_mark DECIMAL(5,2) NN`; `scheduled_start_at DATETIME(6) NULL`; `scheduled_end_at DATETIME(6) NULL`; `plan_state VARCHAR(24) NN`; `revision INT UNSIGNED NN`; `created_by_id BIGINT FK NN`; `created_at DATETIME(6) NN`; `updated_at DATETIME(6) NN` |
| `am_plan_category` | `id BIGINT PK`; `assessment_plan_id BIGINT FK NN`; `assessment_category_id BIGINT FK NN`; `allocated_marks DECIMAL(5,2) NN`; `position SMALLINT UNSIGNED NN` |
| `am_assessment_item` | `id BIGINT PK`; `assessment_plan_id BIGINT FK NN`; `plan_category_id BIGINT FK NN`; `module_offering_id BIGINT FK NN`; `item_code VARCHAR(64) NN`; `item_name VARCHAR(200) NN`; `distributed_mark DECIMAL(5,2) NN`; `mode_code VARCHAR(24) NN`; `opens_at DATETIME(6) NULL`; `closes_at DATETIME(6) NULL`; `item_state VARCHAR(24) NN`; `revision INT UNSIGNED NN`; `created_at DATETIME(6) NN`; `updated_at DATETIME(6) NN` |
| `am_assessment_import_batch` | `id BIGINT PK`; `term_id BIGINT FK NN`; `actor_id BIGINT FK NN`; `state VARCHAR(24) NN`; `source_sha256 CHAR(64) NN`; `preview_digest CHAR(64) NN`; `base_revision INT UNSIGNED NN`; `expires_at DATETIME(6) NN`; `errors JSON NN`; `warnings JSON NN`; `proposed_counts JSON NN`; `staged_data JSON NN`; `confirmed_at DATETIME(6) NULL`; `created_at DATETIME(6) NN` |
| `am_submission` | `id BIGINT PK`; `module_enrollment_id BIGINT FK NN`; `assessment_item_id BIGINT FK NN`; `submission_state VARCHAR(24) NN`; `created_at DATETIME(6) NN`; `updated_at DATETIME(6) NN` |
| `am_submission_version` | `id BIGINT PK`; `submission_id BIGINT FK NN`; `version_number INT UNSIGNED NN`; `submitted_at DATETIME(6) NN`; `text_payload TEXT NULL`; `url_payload TEXT NULL` |
| `am_attachment` | `id BIGINT PK`; `submission_version_id BIGINT FK NN`; `storage_key VARCHAR(512) UQ NN`; `sha256_hex CHAR(64) NN`; `byte_count BIGINT NN`; `media_type VARCHAR(127) NN`; `scan_state VARCHAR(24) NN`; `created_at DATETIME(6) NN` |
| `am_assessment_extension` | `id BIGINT PK`; `module_enrollment_id BIGINT FK NN`; `assessment_item_id BIGINT FK NN`; `revised_deadline DATETIME(6) NN`; `reason VARCHAR(1000) NN`; `granted_by_id BIGINT FK NN`; `revision INT UNSIGNED NN`; `created_at DATETIME(6) NN`; `updated_at DATETIME(6) NN`; `UQ(module_enrollment_id, assessment_item_id)` |
| `am_student_assessment` | `id BIGINT PK`; `student_profile_id BIGINT FK NN`; `assessment_item_id BIGINT FK NN`; `total_mark DECIMAL(5,2) NULL`; `grading_state VARCHAR(24) NN`; `feedback TEXT NULL`; `released_at DATETIME(6) NULL`; `revision INT UNSIGNED NN`; `updated_by_id BIGINT FK NN`; `created_at DATETIME(6) NN`; `updated_at DATETIME(6) NN` |
| `am_mark_revision` | `id BIGINT PK`; `student_assessment_id BIGINT FK NN`; `revision_number INT UNSIGNED NN`; `before_values JSON NULL`; `after_values JSON NN`; `actor_id BIGINT FK NN`; `reason VARCHAR(1000) NN`; `created_at DATETIME(6) NN` |

### Results and operational evidence

| Table | Columns (`name type [key/nullability]`) |
|---|---|
| `am_result_sheet` | `id BIGINT PK`; `module_offering_id BIGINT FK NN`; `version INT UNSIGNED NN`; `sheet_state VARCHAR(24) NN`; `submitted_by_id BIGINT FK NULL`; `verified_by_id BIGINT FK NULL`; `locked_at DATETIME(6) NULL`; `revision INT UNSIGNED NN`; `created_at DATETIME(6) NN`; `updated_at DATETIME(6) NN` |
| `am_result_snapshot` | `id BIGINT PK`; `result_sheet_id BIGINT FK NN`; `module_enrollment_id BIGINT FK NN`; `snapshot_schema_version SMALLINT UNSIGNED NN`; `evidence JSON NN`; `evidence_sha256 CHAR(64) NN`; `created_at DATETIME(6) NN` |
| `am_publication` | `id BIGINT PK`; `term_id BIGINT FK NN`; `scope_code VARCHAR(32) NN`; `scope_key VARCHAR(128) NN`; `publication_state VARCHAR(24) NN`; `revision INT UNSIGNED NN`; `published_by_id BIGINT FK NULL`; `published_at DATETIME(6) NULL`; `idempotency_key VARCHAR(128) UQ NN`; `created_at DATETIME(6) NN` |
| `am_publication_entry` | `id BIGINT PK`; `publication_id BIGINT FK NN`; `result_snapshot_id BIGINT FK NN`; `created_at DATETIME(6) NN` |
| `am_import_batch` | `id BIGINT PK`; `kind_code VARCHAR(32) NN`; `term_id BIGINT FK NULL`; `actor_id BIGINT FK NN`; `source_sha256 CHAR(64) NN`; `preview_sha256 CHAR(64) NN`; `base_revision INT UNSIGNED NN`; `expires_at DATETIME(6) NN`; `batch_state VARCHAR(24) NN`; `staged_data JSON NN`; `created_at DATETIME(6) NN` |
| `am_academic_import_batch` | `id BIGINT PK`; `kind VARCHAR(32) NN`; `term_id BIGINT FK NULL`; `actor_id BIGINT FK NN`; `state VARCHAR(24) NN`; `source_sha256 CHAR(64) NN`; `preview_digest CHAR(64) NN`; `base_revision INT UNSIGNED NN`; `expires_at DATETIME(6) NN`; `errors JSON NN`; `warnings JSON NN`; `proposed_counts JSON NN`; `staged_data JSON NN`; `confirmed_at DATETIME(6) NULL`; `created_at DATETIME(6) NN` |
| `am_people_import_batch` | `id BIGINT PK`; `kind VARCHAR(32) NN`; `term_id BIGINT FK NULL`; `actor_id BIGINT FK NN`; `state VARCHAR(24) NN`; `source_sha256 CHAR(64) NN`; `preview_digest CHAR(64) NN`; `expires_at DATETIME(6) NN`; `errors JSON NN`; `warnings JSON NN`; `proposed_counts JSON NN`; `staged_data JSON NN`; `confirmed_at DATETIME(6) NULL`; `created_at DATETIME(6) NN` |
| `am_import_receipt` | `id BIGINT PK`; `import_batch_id BIGINT FK UQ NN`; `confirmed_by_id BIGINT FK NN`; `confirmed_at DATETIME(6) NN`; `result_counts JSON NN`; `result_sha256 CHAR(64) NN` |
| `am_audit_event` | `id BIGINT PK`; `actor_id BIGINT FK NULL`; `action_code VARCHAR(64) NN`; `target_type VARCHAR(64) NN`; `target_id BIGINT NULL`; `event_at DATETIME(6) NN`; `safe_metadata JSON NN` |
| `am_notification` | `id BIGINT PK`; `recipient_id BIGINT FK NN`; `event_type VARCHAR(64) NN`; `event_key VARCHAR(128) NN`; `created_at DATETIME(6) NN`; `read_at DATETIME(6) NULL` |
| `am_delivery_record` | `id BIGINT PK`; `notification_id BIGINT FK NN`; `channel_code VARCHAR(24) NN`; `delivery_state VARCHAR(24) NN`; `attempt_count SMALLINT UNSIGNED NN`; `next_attempt_at DATETIME(6) NULL`; `provider_reference VARCHAR(255) NULL`; `created_at DATETIME(6) NN`; `updated_at DATETIME(6) NN` |
| `am_device_registration` (optional) | `id BIGINT PK`; `user_account_id BIGINT FK NN`; `provider_token VARCHAR(512) UQ NN`; `platform_code VARCHAR(24) NN`; `device_state VARCHAR(24) NN`; `created_at DATETIME(6) NN`; `updated_at DATETIME(6) NN` |
| `am_personal_target` (optional) | `id BIGINT PK`; `student_profile_id BIGINT FK NN`; `target_scope VARCHAR(64) NN`; `target_value DECIMAL(10,2) NN`; `revision INT UNSIGNED NN`; `created_at DATETIME(6) NN`; `updated_at DATETIME(6) NN` |

Optional device registration and personal target tables are excluded from the initial migration unless their scope is confirmed. `am_user_account.password` follows Django's password-hasher storage format; it is never returned by an API.

**U01/U03/U06 decision impact:** trimmed, case-folded email is the unique cross-term identity and login ID; there are no separate student or lecturer codes. Imports reuse matching accounts and persistent profiles; new accounts start with email as password and must change it after first login. One account may hold both student and lecturer profiles/roles with separate role context. Multiple lecturers may be assigned to one offering; each may submit for their responsibility and view students in other sections of the same module cohort. Both Administrator and Student Affairs may use term workbook setup. These decisions are implemented under the approved [v2.3 contract](../contracts/v2.3-proposal.md).

## 3. Constraints and indexes

### Unique constraints

| Table | Constraint |
|---|---|
| `am_role_assignment` | Unique `(user_id, role)` assignment row; activation is explicit and role permissions remain separate. An account may hold student and lecturer roles concurrently. |
| `am_term` | `UQ(academic_year_id, term_number)` |
| `am_term_program` | `UQ(term_id, program_id)` |
| `am_term_program_semester` | `UQ(term_program_id, program_semester_id)`; selected semester must belong to selected program |
| `am_term_curriculum_module` | `UQ(term_program_semester_id, curriculum_module_id)`; selected mapping must belong to selected program semester |
| `am_program_semester` | `UQ(program_id, semester_number)` |
| `am_module` | `UQ(code)`; `CHECK(semester_number >= 1)` |
| `am_curriculum_module` | `UQ(module_id, program_semester_id)` |
| `am_term_placement` | `UQ(student_profile_id, term_id)` |
| `am_placement_revision` | `UQ(term_placement_id, revision_number)` |
| `am_module_offering` | `UQ(term_id, curriculum_module_id, section_code)` |
| `am_module_enrollment` | `UQ(module_offering_id, term_placement_id)` |
| `am_assessment_plan` | `UQ(term_id, curriculum_module_id)` and `CHECK(total_mark > 0 AND total_mark <= 100.00)`; one shared plan applies to all offerings of that curriculum module in the term. |
| `am_assessment_category` | `UQ(code)`; positive revision |
| `am_plan_category` | `UQ(assessment_plan_id, assessment_category_id)` and `UQ(assessment_plan_id, position)`; positive allocation with two fractional digits maximum |
| `am_assessment_item` | `UQ(module_offering_id, item_code)`; positive allocation; `plan_category_id` is required; open and close times are both null or both present with open before close; positive revision |
| `am_submission` | `UQ(module_enrollment_id, assessment_item_id)` |
| `am_submission_version` | `UQ(submission_id, version_number)`. Request idempotency is stored in `am_idempotency_record` and points to the created submission/version in its response reference. |
| `am_extension` | `UQ(module_enrollment_id, assessment_item_id)` for one current approved extension; append-only history needs a successor policy before multiple rows are allowed. |
| `am_student_assessment` | `UQ(student_profile_id, assessment_item_id)` |
| `am_mark_revision` | `UQ(student_assessment_id, revision_number)` |
| `am_result_sheet` | `UQ(module_offering_id, version)` |
| `am_result_snapshot` | `UQ(result_sheet_id, module_enrollment_id)` |
| `am_publication_entry` | `UQ(publication_id, result_snapshot_id)` |
| `am_notification` | `UQ(recipient_id, event_type, event_key)` |
| `am_delivery_record` | `UQ(notification_id, channel_code)` for one logical delivery record per channel. |

### Row checks and required indexes

- Row checks: `end_date >= start_date`; term number in `(1,2)`; academic/term date bounds; positive configured semester; assessment allocations are positive and at most `100.00`; assessment plan/item schedules are paired and ordered; category/item/term assessment revisions are positive; `grading_state='graded'` requires a non-null mark while unresolved/non-numeric states require null; revision/version/attempt counts are positive. Names should be stable constraint IDs such as `ck_am_term_date_order`.
- Index every FK unless a composite index beginning with that FK covers the expected access path. Add `(term_id, curriculum_module_id, section_code)` unique on offering; `(module_offering_id, membership_state)` and `(term_placement_id, membership_state)` on enrollment; `(module_offering_id, ended_at)` on teaching assignment; `(assessment_item_id, grading_state)` on student assessment; `(module_offering_id, sheet_state)` on result sheets; `(recipient_id, created_at)` on notifications; `(actor_id, created_at)` and `(target_type, target_id, event_at)` on audit events; `(batch_state, expires_at)` on import batches.
- Add indexes only for known scoped list/detail queries and verify query plans against MySQL. Avoid duplicate standalone indexes already covered by unique/composite indexes.
- Code uniqueness and comparisons depend on the selected collation. U01/U02 must confirm code namespaces and case rules before those unique constraints are finalized.

### Transactional constraints (not row checks)

MySQL foreign keys and row checks cannot establish these cross-row/domain invariants on their own. Enforce them in atomic service operations with deterministic lock ordering and revision checks:

1. `am_term_placement.program_id` plus `semester_number` must match active term-scoped program and semester associations. Enrollment derivation uses only active term curriculum module links. Placement section must exactly equal offering section, including `''` for unsplit cohorts.
2. A plan's category allocations must sum to its total on activation; item allocations cannot exceed their category allocation. Plan module, lecturer and term must be authorized for the target offering; its scheduled interval must be ordered when both endpoints are present.
3. Every active `am_curriculum_module` must link a module and program semester with the same `semester_number`; API validation rejects mismatches. Enrollment and item must reference the same offering. A lecturer may submit only for their responsibility; roster reads may span sections within the same term/program/semester/module cohort.
4. A student assessment must reference a student enrolled in the item's offering and its `total_mark` must not exceed the item's `distributed_mark`; scale and status behavior are gated by U04/U05. Lock result snapshots atomically with the evidence and revisions they freeze.
5. Publication entries may reference only locked snapshots. Prevent overlapping active publication until U06 defines scope and supersession.
6. Imports revalidate actor, digest, scope and base revision at confirmation, then write all changes and receipt in one transaction or none.

## 4. Migration and rollout boundary

1. Provision a new disposable MySQL database with a name and credentials distinct from the legacy environment.
2. Generate the initial Django migration only after OpenAPI/schema naming review; apply it to the disposable DB, inspect generated SQL and constraints, and record schema output.
3. Keep optional tables out until confirmed. Do not add seed rows from institutional data; fixtures must be generated synthetic records.
4. No legacy data import is included. Any future historical transfer needs its own approved mapping, rehearsal, reconciliation totals, privacy/retention review and rollback plan.
5. A schema change after initial migration is a forward migration with explicit data-preservation handling. Do not edit an applied migration or reuse this migration history against the legacy database.

## 5. Open decisions and design verification

| Gate | Physical design consequence |
|---|---|
| U01 | Resolved for account identity: normalized unique email is the login and import match key; no institutional student/lecturer code exists; profiles persist across terms; imported first-time accounts must change the email-valued initial password. |
| U02 | Code namespaces, exact curriculum mappings, elective/common-module rules and roll-number uniqueness scope remain open. No guessed unique constraint for roll numbers is added. |
| U03 | Co-teaching is allowed. Active assignment uniqueness is per `(module_offering_id, lecturer_id)`; assignment history is retained after ending. |
| U04 | `DECIMAL(10,2)` is a placeholder proposal only. Precision, maximum totals, rounding and cross-section item consistency must be decided before mark or result implementation. |
| U05 | Grading and submission status vocabularies and which states resolve a result remain open. Keep distinct states; never translate missing/absent/excused to zero. |
| U06 | Publication scope, overlap and correction/supersession remain open. No post-lock correction or overlapping publication path is enabled by this schema. |
| U07 | Account contact fields, attachment lifecycle, audit retention and external delivery policy remain open. Private file storage and disabled external delivery remain defaults. |

The account, catalog, enrollment and import tables have Django models and migrations, with schema drift checked locally. `am_module.semester_number` follows the approved v2.4 API amendment; active curriculum mappings must use that same semester. Migration `academics.0007` adds the three term-scoped association tables. The migration is applied in SQLite-backed test databases; applying it and checking lock/concurrency behavior on the configured MySQL database remain pending. The remaining assessment, submission, result and publication tables are design proposals until their implementation phases.
