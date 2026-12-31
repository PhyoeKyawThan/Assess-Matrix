# Implemented application tables

Generated from Django models. Only rebuild-owned tables appear here. Types are Django field types. Each migration specifies its indexes, defaults and checks. The database adapter selects the exact SQL types.

## `am_academic_import_batch`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `kind` | CharField(32) | NOT NULL |  |
| `term_id` | BigAutoField | NULL | `am_term.id` |
| `actor_id` | BigAutoField | NOT NULL | `am_user_account.id` |
| `state` | CharField(24) | NOT NULL |  |
| `source_sha256` | CharField(64) | NOT NULL |  |
| `preview_digest` | CharField(64) | NOT NULL |  |
| `base_revision` | PositiveIntegerField | NOT NULL |  |
| `expires_at` | DateTimeField | NOT NULL |  |
| `errors` | JSONField | NOT NULL |  |
| `warnings` | JSONField | NOT NULL |  |
| `proposed_counts` | JSONField | NOT NULL |  |
| `staged_data` | JSONField | NOT NULL |  |
| `confirmed_at` | DateTimeField | NULL |  |
| `created_at` | DateTimeField | NOT NULL |  |

## `am_academic_year`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `created_at` | DateTimeField | NOT NULL |  |
| `updated_at` | DateTimeField | NOT NULL |  |
| `revision` | PositiveIntegerField | NOT NULL |  |
| `label` | CharField(32) | NOT NULL, UNIQUE |  |
| `start_date` | DateField | NOT NULL |  |
| `end_date` | DateField | NOT NULL |  |
| `state` | CharField(24) | NOT NULL |  |

## `am_account_preference`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `user_id` | BigAutoField | NOT NULL, UNIQUE | `am_user_account.id` |
| `locale` | CharField(8) | NOT NULL |  |
| `timezone` | CharField(64) | NOT NULL |  |

## `am_assessment_category`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `code` | CharField(64) | NOT NULL, UNIQUE |  |
| `name` | CharField(120) | NOT NULL |  |
| `is_active` | BooleanField | NOT NULL |  |
| `revision` | PositiveIntegerField | NOT NULL |  |
| `created_at` | DateTimeField | NOT NULL |  |
| `updated_at` | DateTimeField | NOT NULL |  |

## `am_assessment_extension`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `module_enrollment_id` | BigAutoField | NOT NULL | `am_module_enrollment.id` |
| `assessment_item_id` | BigAutoField | NOT NULL | `am_assessment_item.id` |
| `revised_deadline` | DateTimeField | NOT NULL |  |
| `reason` | CharField(1000) | NOT NULL |  |
| `granted_by_id` | BigAutoField | NOT NULL | `am_user_account.id` |
| `revision` | PositiveIntegerField | NOT NULL |  |
| `created_at` | DateTimeField | NOT NULL |  |
| `updated_at` | DateTimeField | NOT NULL |  |

Unique together `(module_enrollment_id, assessment_item_id)`

## `am_assessment_import_batch`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `term_id` | BigAutoField | NOT NULL | `am_term.id` |
| `actor_id` | BigAutoField | NOT NULL | `am_user_account.id` |
| `state` | CharField(24) | NOT NULL |  |
| `source_sha256` | CharField(64) | NOT NULL |  |
| `preview_digest` | CharField(64) | NOT NULL |  |
| `base_revision` | PositiveIntegerField | NOT NULL |  |
| `expires_at` | DateTimeField | NOT NULL |  |
| `errors` | JSONField | NOT NULL |  |
| `warnings` | JSONField | NOT NULL |  |
| `proposed_counts` | JSONField | NOT NULL |  |
| `staged_data` | JSONField | NOT NULL |  |
| `confirmed_at` | DateTimeField | NULL |  |
| `created_at` | DateTimeField | NOT NULL |  |

## `am_assessment_item`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `assessment_plan_id` | BigAutoField | NOT NULL | `am_assessment_plan.id` |
| `plan_category_id` | BigAutoField | NOT NULL | `am_plan_category.id` |
| `module_offering_id` | BigAutoField | NOT NULL | `am_module_offering.id` |
| `item_code` | CharField(64) | NOT NULL |  |
| `item_name` | CharField(200) | NOT NULL |  |
| `distributed_mark` | DecimalField(5,2) | NOT NULL |  |
| `mode_code` | CharField(24) | NOT NULL |  |
| `opens_at` | DateTimeField | NULL |  |
| `closes_at` | DateTimeField | NULL |  |
| `state` | CharField(24) | NOT NULL |  |
| `revision` | PositiveIntegerField | NOT NULL |  |
| `created_at` | DateTimeField | NOT NULL |  |
| `updated_at` | DateTimeField | NOT NULL |  |

Unique together `(module_offering_id, item_code)`

## `am_assessment_plan`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `term_id` | BigAutoField | NOT NULL | `am_term.id` |
| `curriculum_module_id` | BigAutoField | NOT NULL | `am_curriculum_module.id` |
| `total_mark` | DecimalField(5,2) | NOT NULL |  |
| `scheduled_start_at` | DateTimeField | NULL |  |
| `scheduled_end_at` | DateTimeField | NULL |  |
| `state` | CharField(24) | NOT NULL |  |
| `revision` | PositiveIntegerField | NOT NULL |  |
| `created_by_id` | BigAutoField | NOT NULL | `am_user_account.id` |
| `created_at` | DateTimeField | NOT NULL |  |
| `updated_at` | DateTimeField | NOT NULL |  |

Unique together `(term_id, curriculum_module_id)`

## `am_audit_event`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `actor_id` | BigAutoField | NULL | `am_user_account.id` |
| `action_code` | CharField(80) | NOT NULL |  |
| `target_type` | CharField(80) | NOT NULL |  |
| `target_id` | CharField(64) | NULL |  |
| `event_at` | DateTimeField | NOT NULL |  |
| `metadata` | JSONField | NOT NULL |  |

## `am_auth_session`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | UUIDField(32) | NOT NULL, PK |  |
| `user_id` | BigAutoField | NOT NULL | `am_user_account.id` |
| `active_role` | CharField(32) | NOT NULL |  |
| `refresh_jti` | CharField(64) | NOT NULL |  |
| `expires_at` | DateTimeField | NOT NULL |  |
| `revoked_at` | DateTimeField | NULL |  |
| `created_at` | DateTimeField | NOT NULL |  |

## `am_curriculum_module`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `created_at` | DateTimeField | NOT NULL |  |
| `updated_at` | DateTimeField | NOT NULL |  |
| `revision` | PositiveIntegerField | NOT NULL |  |
| `module_id` | BigAutoField | NOT NULL | `am_module.id` |
| `program_semester_id` | BigAutoField | NOT NULL | `am_program_semester.id` |
| `is_active` | BooleanField | NOT NULL |  |

Unique together `(module_id, program_semester_id)`

## `am_device_registration`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `owner_id` | BigAutoField | NOT NULL | `am_user_account.id` |
| `token_digest` | CharField(64) | NOT NULL, UNIQUE |  |
| `platform_code` | CharField(12) | NOT NULL |  |
| `revoked_at` | DateTimeField | NULL |  |

## `am_idempotency_record`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `actor_id` | BigAutoField | NOT NULL | `am_user_account.id` |
| `endpoint` | CharField(160) | NOT NULL |  |
| `key` | CharField(128) | NOT NULL |  |
| `request_hash` | CharField(64) | NOT NULL |  |
| `status_code` | PositiveSmallIntegerField | NOT NULL |  |
| `response_body` | JSONField | NOT NULL |  |
| `created_at` | DateTimeField | NOT NULL |  |

Unique together `(actor_id, endpoint, key)`

## `am_lecturer_profile`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `user_id` | BigAutoField | NOT NULL, UNIQUE | `am_user_account.id` |
| `profile_state` | CharField(24) | NOT NULL |  |
| `created_at` | DateTimeField | NOT NULL |  |
| `updated_at` | DateTimeField | NOT NULL |  |

## `am_mark_import_batch`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `actor_id` | BigAutoField | NOT NULL | `am_user_account.id` |
| `item_id` | BigAutoField | NOT NULL | `am_assessment_item.id` |
| `base_revision` | PositiveIntegerField | NOT NULL |  |
| `preview_digest` | CharField(64) | NOT NULL |  |
| `expires_at` | DateTimeField | NOT NULL |  |
| `errors` | JSONField | NOT NULL |  |
| `staged` | JSONField | NOT NULL |  |
| `confirmed_at` | DateTimeField | NULL |  |

## `am_mark_revision`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `mark_id` | BigAutoField | NOT NULL | `am_student_mark.id` |
| `revision` | PositiveIntegerField | NOT NULL |  |
| `actor_id` | BigAutoField | NOT NULL | `am_user_account.id` |
| `evidence` | JSONField | NOT NULL |  |
| `created_at` | DateTimeField | NOT NULL |  |

Unique together `(mark_id, revision)`

## `am_module`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `created_at` | DateTimeField | NOT NULL |  |
| `updated_at` | DateTimeField | NOT NULL |  |
| `revision` | PositiveIntegerField | NOT NULL |  |
| `code` | CharField(64) | NOT NULL, UNIQUE |  |
| `name` | CharField(200) | NOT NULL |  |
| `semester_number` | PositiveSmallIntegerField | NOT NULL |  |
| `is_active` | BooleanField | NOT NULL |  |

## `am_module_enrollment`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `module_offering_id` | BigAutoField | NOT NULL | `am_module_offering.id` |
| `term_placement_id` | BigAutoField | NOT NULL | `am_term_placement.id` |
| `membership_state` | CharField(16) | NOT NULL |  |
| `created_at` | DateTimeField | NOT NULL |  |
| `ended_at` | DateTimeField | NULL |  |

Unique together `(module_offering_id, term_placement_id)`

## `am_module_import_batch`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `actor_id` | BigAutoField | NOT NULL | `am_user_account.id` |
| `state` | CharField(24) | NOT NULL |  |
| `source_sha256` | CharField(64) | NOT NULL |  |
| `preview_digest` | CharField(64) | NOT NULL |  |
| `expires_at` | DateTimeField | NOT NULL |  |
| `errors` | JSONField | NOT NULL |  |
| `proposed_counts` | JSONField | NOT NULL |  |
| `staged_data` | JSONField | NOT NULL |  |
| `confirmed_at` | DateTimeField | NULL |  |
| `created_at` | DateTimeField | NOT NULL |  |

## `am_module_offering`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `term_id` | BigAutoField | NOT NULL | `am_term.id` |
| `curriculum_module_id` | BigAutoField | NOT NULL | `am_curriculum_module.id` |
| `section_code` | CharField(32) | NOT NULL |  |
| `state` | CharField(16) | NOT NULL |  |
| `created_at` | DateTimeField | NOT NULL |  |

Unique together `(term_id, curriculum_module_id, section_code)`

## `am_notification`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `event_id` | BigAutoField | NOT NULL, UNIQUE | `am_notification_outbox.id` |
| `recipient_id` | BigAutoField | NOT NULL | `am_user_account.id` |
| `title` | CharField(160) | NOT NULL |  |
| `body` | TextField | NOT NULL |  |
| `created_at` | DateTimeField | NOT NULL |  |
| `read_at` | DateTimeField | NULL |  |

## `am_notification_outbox`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `recipient_id` | BigAutoField | NOT NULL | `am_user_account.id` |
| `event_type` | CharField(64) | NOT NULL |  |
| `event_key` | CharField(128) | NOT NULL |  |
| `created_at` | DateTimeField | NOT NULL |  |
| `delivered_at` | DateTimeField | NULL |  |
| `attempts` | PositiveSmallIntegerField | NOT NULL |  |
| `next_attempt_at` | DateTimeField | NOT NULL |  |

Unique together `(recipient_id, event_type, event_key)`

## `am_people_import_batch`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `kind` | CharField(32) | NOT NULL |  |
| `term_id` | BigAutoField | NULL | `am_term.id` |
| `actor_id` | BigAutoField | NOT NULL | `am_user_account.id` |
| `state` | CharField(24) | NOT NULL |  |
| `source_sha256` | CharField(64) | NOT NULL |  |
| `preview_digest` | CharField(64) | NOT NULL |  |
| `expires_at` | DateTimeField | NOT NULL |  |
| `errors` | JSONField | NOT NULL |  |
| `warnings` | JSONField | NOT NULL |  |
| `proposed_counts` | JSONField | NOT NULL |  |
| `staged_data` | JSONField | NOT NULL |  |
| `confirmed_at` | DateTimeField | NULL |  |
| `created_at` | DateTimeField | NOT NULL |  |

## `am_personal_target`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `student_id` | BigAutoField | NOT NULL | `am_student_profile.id` |
| `scope` | TextField | NOT NULL |  |
| `target_value` | TextField | NOT NULL |  |
| `revision` | PositiveIntegerField | NOT NULL |  |

## `am_plan_category`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `assessment_plan_id` | BigAutoField | NOT NULL | `am_assessment_plan.id` |
| `assessment_category_id` | BigAutoField | NOT NULL | `am_assessment_category.id` |
| `allocated_marks` | DecimalField(5,2) | NOT NULL |  |
| `position` | PositiveSmallIntegerField | NOT NULL |  |

Unique together `(assessment_plan_id, assessment_category_id)`

Unique together `(assessment_plan_id, position)`

## `am_program`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `created_at` | DateTimeField | NOT NULL |  |
| `updated_at` | DateTimeField | NOT NULL |  |
| `revision` | PositiveIntegerField | NOT NULL |  |
| `code` | CharField(32) | NOT NULL, UNIQUE |  |
| `name` | CharField(120) | NOT NULL |  |
| `is_active` | BooleanField | NOT NULL |  |

## `am_program_semester`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `created_at` | DateTimeField | NOT NULL |  |
| `updated_at` | DateTimeField | NOT NULL |  |
| `revision` | PositiveIntegerField | NOT NULL |  |
| `program_id` | BigAutoField | NOT NULL | `am_program.id` |
| `semester_number` | PositiveSmallIntegerField | NOT NULL |  |
| `is_active` | BooleanField | NOT NULL |  |

Unique together `(program_id, semester_number)`

## `am_publication`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `term_id` | BigAutoField | NOT NULL | `am_term.id` |
| `scope_code` | CharField(24) | NOT NULL |  |
| `scope_id` | PositiveBigIntegerField | NOT NULL |  |
| `manifest_digest` | CharField(64) | NOT NULL |  |
| `state` | CharField(12) | NOT NULL |  |
| `revision` | PositiveIntegerField | NOT NULL |  |
| `published_at` | DateTimeField | NULL |  |
| `published_by_id` | BigAutoField | NULL | `am_user_account.id` |

## `am_publication_entry`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `publication_id` | BigAutoField | NOT NULL | `am_publication.id` |
| `snapshot_id` | BigAutoField | NOT NULL, UNIQUE | `am_result_snapshot.id` |

## `am_publication_sheet`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `publication_id` | BigAutoField | NOT NULL | `am_publication.id` |
| `resultsheet_id` | BigAutoField | NOT NULL | `am_result_sheet.id` |

## `am_result_sheet`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `module_offering_id` | BigAutoField | NOT NULL, UNIQUE | `am_module_offering.id` |
| `version` | PositiveIntegerField | NOT NULL |  |
| `revision` | PositiveIntegerField | NOT NULL |  |
| `state` | CharField(12) | NOT NULL |  |
| `review_digest` | CharField(64) | NOT NULL |  |
| `locked_at` | DateTimeField | NULL |  |

## `am_result_snapshot`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `result_sheet_id` | BigAutoField | NOT NULL | `am_result_sheet.id` |
| `module_enrollment_id` | BigAutoField | NOT NULL | `am_module_enrollment.id` |
| `student_id` | BigAutoField | NOT NULL | `am_student_profile.id` |
| `evidence` | JSONField | NOT NULL |  |
| `evidence_digest` | CharField(64) | NOT NULL |  |
| `created_at` | DateTimeField | NOT NULL |  |

Unique together `(result_sheet_id, student_id)`

Unique together `(result_sheet_id, module_enrollment_id)`

## `am_role_assignment`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `user_id` | BigAutoField | NOT NULL | `am_user_account.id` |
| `role` | CharField(32) | NOT NULL |  |
| `active` | BooleanField | NOT NULL |  |
| `created_at` | DateTimeField | NOT NULL |  |

Unique together `(user_id, role)`

## `am_student_mark`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `enrollment_id` | BigAutoField | NOT NULL | `am_module_enrollment.id` |
| `item_id` | BigAutoField | NOT NULL | `am_assessment_item.id` |
| `total_mark` | DecimalField(5,2) | NULL |  |
| `grading_state` | CharField(12) | NOT NULL |  |
| `feedback` | TextField | NULL |  |
| `released_at` | DateTimeField | NULL |  |
| `revision` | PositiveIntegerField | NOT NULL |  |

Unique together `(enrollment_id, item_id)`

## `am_student_profile`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `user_id` | BigAutoField | NOT NULL, UNIQUE | `am_user_account.id` |
| `profile_state` | CharField(24) | NOT NULL |  |
| `created_at` | DateTimeField | NOT NULL |  |
| `updated_at` | DateTimeField | NOT NULL |  |

## `am_submission`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `module_enrollment_id` | BigAutoField | NOT NULL | `am_module_enrollment.id` |
| `assessment_item_id` | BigAutoField | NOT NULL | `am_assessment_item.id` |
| `state` | CharField(24) | NOT NULL |  |
| `created_at` | DateTimeField | NOT NULL |  |
| `updated_at` | DateTimeField | NOT NULL |  |

Unique together `(module_enrollment_id, assessment_item_id)`

## `am_submission_version`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `submission_id` | BigAutoField | NOT NULL | `am_submission.id` |
| `version_number` | PositiveIntegerField | NOT NULL |  |
| `submitted_at` | DateTimeField | NOT NULL |  |
| `text_payload` | TextField | NULL |  |
| `url_payload` | TextField | NULL |  |

Unique together `(submission_id, version_number)`

## `am_teaching_assignment`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `module_offering_id` | BigAutoField | NOT NULL | `am_module_offering.id` |
| `lecturer_id` | BigAutoField | NOT NULL | `am_lecturer_profile.id` |
| `active_pair_key` | CharField(64) | NULL, UNIQUE |  |
| `responsibility_code` | CharField(24) | NOT NULL |  |
| `assigned_at` | DateTimeField | NOT NULL |  |
| `ended_at` | DateTimeField | NULL |  |

## `am_term`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `created_at` | DateTimeField | NOT NULL |  |
| `updated_at` | DateTimeField | NOT NULL |  |
| `academic_year_id` | BigAutoField | NOT NULL | `am_academic_year.id` |
| `term_number` | PositiveSmallIntegerField | NOT NULL |  |
| `start_date` | DateField | NOT NULL |  |
| `end_date` | DateField | NOT NULL |  |
| `setup_revision` | PositiveIntegerField | NOT NULL |  |
| `assessment_revision` | PositiveIntegerField | NOT NULL |  |
| `state` | CharField(24) | NOT NULL |  |

Unique together `(academic_year_id, term_number)`

## `am_term_curriculum_module`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `created_at` | DateTimeField | NOT NULL |  |
| `updated_at` | DateTimeField | NOT NULL |  |
| `revision` | PositiveIntegerField | NOT NULL |  |
| `term_program_semester_id` | BigAutoField | NOT NULL | `am_term_program_semester.id` |
| `curriculum_module_id` | BigAutoField | NOT NULL | `am_curriculum_module.id` |
| `is_active` | BooleanField | NOT NULL |  |

Unique together `(term_program_semester_id, curriculum_module_id)`

## `am_term_placement`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `student_id` | BigAutoField | NOT NULL | `am_student_profile.id` |
| `term_id` | BigAutoField | NOT NULL | `am_term.id` |
| `program_id` | BigAutoField | NOT NULL | `am_program.id` |
| `semester_number` | PositiveSmallIntegerField | NOT NULL |  |
| `roll_number` | CharField(64) | NOT NULL |  |
| `section_code` | CharField(32) | NOT NULL |  |
| `state` | CharField(16) | NOT NULL |  |
| `revision` | PositiveIntegerField | NOT NULL |  |
| `created_at` | DateTimeField | NOT NULL |  |

Unique together `(student_id, term_id)`

## `am_term_program`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `created_at` | DateTimeField | NOT NULL |  |
| `updated_at` | DateTimeField | NOT NULL |  |
| `revision` | PositiveIntegerField | NOT NULL |  |
| `term_id` | BigAutoField | NOT NULL | `am_term.id` |
| `program_id` | BigAutoField | NOT NULL | `am_program.id` |
| `is_active` | BooleanField | NOT NULL |  |

Unique together `(term_id, program_id)`

## `am_term_program_semester`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `created_at` | DateTimeField | NOT NULL |  |
| `updated_at` | DateTimeField | NOT NULL |  |
| `revision` | PositiveIntegerField | NOT NULL |  |
| `term_program_id` | BigAutoField | NOT NULL | `am_term_program.id` |
| `program_semester_id` | BigAutoField | NOT NULL | `am_program_semester.id` |
| `is_active` | BooleanField | NOT NULL |  |

Unique together `(term_program_id, program_semester_id)`

## `am_user_account`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `password` | CharField(128) | NOT NULL |  |
| `last_login` | DateTimeField | NULL |  |
| `is_superuser` | BooleanField | NOT NULL |  |
| `login_id` | CharField(254) | NOT NULL, UNIQUE |  |
| `display_name` | CharField(200) | NOT NULL |  |
| `email` | CharField(254) | NOT NULL, UNIQUE |  |
| `password_change_required` | BooleanField | NOT NULL |  |
| `is_active` | BooleanField | NOT NULL |  |
| `is_staff` | BooleanField | NOT NULL |  |
| `revision` | PositiveIntegerField | NOT NULL |  |
| `created_at` | DateTimeField | NOT NULL |  |
| `updated_at` | DateTimeField | NOT NULL |  |

## `am_user_account_groups`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `useraccount_id` | BigAutoField | NOT NULL | `am_user_account.id` |
| `group_id` | AutoField | NOT NULL | `auth_group.id` |

## `am_user_account_user_permissions`

| Column | Field | Constraints | Reference |
| --- | --- | --- | --- |
| `id` | BigAutoField | NOT NULL, PK |  |
| `useraccount_id` | BigAutoField | NOT NULL | `am_user_account.id` |
| `permission_id` | AutoField | NOT NULL | `auth_permission.id` |
