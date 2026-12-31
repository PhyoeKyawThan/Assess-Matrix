# API v2.13 route and role inventory

Generated with `contracts/generate_handoff.py`. Paths are relative to `/api/v2`. A registered handler still enforces object scope, password changes and state checks. See the [handoff](backend-release-handoff.md) for restrictions.

| Method | Path | Allowed roles | Handler | Availability |
| --- | --- | --- | --- | --- |
| GET | `/auth/csrf-token` | public | `accounts.api.csrf_token` | Registered |
| POST | `/auth/login` | public | `accounts.api.auth_login` | Registered |
| POST | `/me/password` | administrator, student_affairs, lecturer, student | `accounts.api.change_password` | Registered |
| POST | `/auth/refresh` | public | `accounts.api.auth_refresh` | Registered |
| POST | `/auth/logout` | public | `accounts.api.auth_logout` | Registered |
| POST | `/auth/password-reset-requests` | public | `accounts.api.recovery_disabled` | U07 · 503 |
| POST | `/auth/password-reset-confirmations` | public | `accounts.api.recovery_disabled` | U07 · 503 |
| GET | `/me` | administrator, student_affairs, lecturer, student | `accounts.api.me` | Registered |
| PATCH | `/me/preferences` | administrator, student_affairs, lecturer, student | `accounts.api.preferences` | Registered |
| GET | `/users` | administrator | `accounts.api.list_users` | Registered |
| POST | `/users` | administrator | `accounts.api.list_users` | Registered |
| GET | `/users/{user_id}` | administrator | `accounts.api.user_detail` | Registered |
| PATCH | `/users/{user_id}` | administrator | `accounts.api.user_detail` | Registered |
| POST | `/users/{user_id}/activate` | administrator | `accounts.api.activate_user` | Registered |
| POST | `/users/{user_id}/deactivate` | administrator | `accounts.api.deactivate_user` | Registered |
| GET | `/academic-years` | administrator, student_affairs | `academics.api.catalog_collection` | Registered |
| POST | `/academic-years` | administrator | `academics.api.catalog_collection` | Registered |
| GET | `/academic-years/{resource_id}` | administrator, student_affairs | `academics.api.catalog_detail` | Registered |
| PATCH | `/academic-years/{resource_id}` | administrator | `academics.api.catalog_detail` | Registered |
| GET | `/programs` | administrator, student_affairs | `academics.api.catalog_collection` | Registered |
| POST | `/programs` | administrator | `academics.api.catalog_collection` | Registered |
| GET | `/programs/{resource_id}` | administrator, student_affairs | `academics.api.catalog_detail` | Registered |
| PATCH | `/programs/{resource_id}` | administrator | `academics.api.catalog_detail` | Registered |
| GET | `/program-semesters` | administrator, student_affairs | `academics.api.catalog_collection` | Registered |
| POST | `/program-semesters` | administrator | `academics.api.catalog_collection` | Registered |
| GET | `/program-semesters/{resource_id}` | administrator, student_affairs | `academics.api.catalog_detail` | Registered |
| PATCH | `/program-semesters/{resource_id}` | administrator | `academics.api.catalog_detail` | Registered |
| GET | `/modules` | administrator, student_affairs | `academics.api.catalog_collection` | Registered |
| POST | `/modules` | administrator | `academics.api.catalog_collection` | Registered |
| GET | `/modules/{resource_id}` | administrator, student_affairs | `academics.api.catalog_detail` | Registered |
| PATCH | `/modules/{resource_id}` | administrator | `academics.api.catalog_detail` | Registered |
| GET | `/curriculum-modules` | administrator, student_affairs | `academics.api.catalog_collection` | Registered |
| POST | `/curriculum-modules` | administrator | `academics.api.catalog_collection` | Registered |
| GET | `/curriculum-modules/{resource_id}` | administrator, student_affairs | `academics.api.catalog_detail` | Registered |
| PATCH | `/curriculum-modules/{resource_id}` | administrator | `academics.api.catalog_detail` | Registered |
| GET | `/terms` | administrator, student_affairs | `academics.api.catalog_collection` | Registered |
| POST | `/terms` | administrator | `academics.api.catalog_collection` | Registered |
| GET | `/terms/{term_id}` | administrator, student_affairs | `academics.api.catalog_detail` | Registered |
| PATCH | `/terms/{term_id}` | administrator | `academics.api.catalog_detail` | Registered |
| POST | `/program-semesters/bulk` | administrator | `academics.api.bulk_program_semesters` | Registered |
| GET | `/term-programs` | administrator, student_affairs | `academics.term_setup_api.term_programs` | Registered |
| POST | `/term-programs` | administrator | `academics.term_setup_api.term_programs` | Registered |
| PATCH | `/term-programs/{resource_id}` | administrator | `academics.term_setup_api.term_setup_detail` | Registered |
| GET | `/term-program-semesters` | administrator, student_affairs | `academics.term_setup_api.term_program_semesters` | Registered |
| POST | `/term-program-semesters` | administrator | `academics.term_setup_api.term_program_semesters` | Registered |
| PATCH | `/term-program-semesters/{resource_id}` | administrator | `academics.term_setup_api.term_setup_detail` | Registered |
| GET | `/term-curriculum-modules` | administrator, student_affairs | `academics.term_setup_api.term_curriculum_modules` | Registered |
| POST | `/term-curriculum-modules` | administrator | `academics.term_setup_api.term_curriculum_modules` | Registered |
| PATCH | `/term-curriculum-modules/{resource_id}` | administrator | `academics.term_setup_api.term_setup_detail` | Registered |
| POST | `/term-curriculum-modules/bulk` | administrator | `academics.term_setup_api.term_curriculum_modules_bulk` | Registered |
| GET | `/students` | administrator, student_affairs | `academics.enrollment_api.directory` | Registered |
| GET | `/lecturers` | administrator, student_affairs | `academics.enrollment_api.directory` | Registered |
| GET | `/term-placements` | administrator, student_affairs | `academics.enrollment_api.term_placements` | Registered |
| POST | `/term-placements` | administrator | `academics.enrollment_api.term_placements` | Registered |
| GET | `/term-placements/{placement_id}` | administrator, student_affairs | `academics.enrollment_api.term_placement_detail` | Registered |
| POST | `/term-placements/{placement_id}/corrections` | administrator | `academics.enrollment_api.placement_correction` | U06 · 409 |
| GET | `/module-offerings` | administrator, student_affairs, lecturer | `academics.enrollment_api.module_offerings` | Registered |
| GET | `/me/offerings` | lecturer | `academics.enrollment_api.module_offerings` | Registered |
| GET | `/module-offerings/{offering_id}/roster` | administrator, student_affairs, lecturer | `academics.enrollment_api.offering_roster` | Registered |
| POST | `/module-offerings/{offering_id}/assignments` | administrator | `academics.enrollment_api.assignments` | Registered |
| GET | `/module-offerings/{offering_id}/assignments` | administrator, student_affairs, lecturer | `academics.enrollment_api.assignments` | Registered |
| POST | `/teaching-assignments/{assignment_id}/end` | administrator | `academics.enrollment_api.end_assignment` | Registered |
| GET | `/academic-imports/template` | administrator, student_affairs | `academics.import_template.academic_template` | Registered |
| POST | `/academic-imports/previews` | administrator, student_affairs | `academics.import_api.preview_academic_import` | Registered |
| GET | `/academic-imports/{batch_id}` | administrator, student_affairs | `academics.import_api.get_academic_import` | Registered |
| POST | `/academic-imports/{batch_id}/confirm` | administrator, student_affairs | `academics.import_api.confirm_academic_import` | Registered |
| GET | `/terms/{term_id}/import-history` | administrator, student_affairs | `academics.import_api.list_term_import_history` | Registered |
| POST | `/module-import-previews` | administrator | `academics.module_import_api.module_import_collection` | Registered |
| GET | `/module-import-previews` | administrator | `academics.module_import_api.module_import_collection` | Registered |
| GET | `/module-import-previews/{batch_id}` | administrator | `academics.module_import_api.get_module_import` | Registered |
| POST | `/module-import-previews/{batch_id}/confirm` | administrator | `academics.module_import_api.confirm_module_import` | Registered |
| POST | `/people-import-previews` | administrator | `academics.people_import_api.people_import_collection` | Registered |
| GET | `/people-import-previews` | administrator | `academics.people_import_api.people_import_collection` | Registered |
| GET | `/people-import-previews/{batch_id}` | administrator | `academics.people_import_api.get_people_import` | Registered |
| POST | `/people-import-previews/{batch_id}/confirm` | administrator | `academics.people_import_api.confirm_people_import` | Registered |
| GET | `/assessment-categories` | administrator, student_affairs, lecturer | `assessments.api.assessment_categories` | Registered |
| POST | `/assessment-categories` | administrator | `assessments.api.assessment_categories` | Registered |
| PATCH | `/assessment-categories/{category_id}` | administrator | `assessments.api.assessment_category_detail` | Registered |
| GET | `/assessment-plans` | administrator, student_affairs, lecturer | `assessments.api.assessment_plans` | Registered |
| POST | `/assessment-plans` | administrator, lecturer | `assessments.api.assessment_plans` | Registered |
| GET | `/assessment-plans/{plan_id}` | administrator, student_affairs, lecturer | `assessments.api.assessment_plan_detail` | Registered |
| PATCH | `/assessment-plans/{plan_id}` | administrator, lecturer | `assessments.api.assessment_plan_detail` | Registered |
| PUT | `/assessment-plans/{plan_id}/categories` | administrator, lecturer | `assessments.api.assessment_plan_categories` | Registered |
| GET | `/assessment-plans/{plan_id}/categories` | administrator, student_affairs, lecturer | `assessments.api.assessment_plan_categories` | Registered |
| POST | `/assessment-plans/{plan_id}/activate` | administrator | `assessments.api.activate_assessment_plan` | Registered |
| GET | `/module-offerings/{offering_id}/assessment-items` | administrator, student_affairs, lecturer, student | `assessments.api.offering_assessment_items` | Registered |
| POST | `/module-offerings/{offering_id}/assessment-items` | administrator, lecturer | `assessments.api.offering_assessment_items` | Registered |
| GET | `/assessment-items/{item_id}` | administrator, student_affairs, lecturer, student | `assessments.api.assessment_item_detail` | Registered |
| PATCH | `/assessment-items/{item_id}` | administrator, lecturer | `assessments.api.assessment_item_detail` | Registered |
| POST | `/assessment-items/{item_id}/publish` | administrator, lecturer | `assessments.api.publish_assessment_item` | Registered |
| POST | `/assessment-items/{item_id}/cancel` | administrator, lecturer | `assessments.api.cancel_assessment_item` | Registered |
| GET | `/terms/{term_id}/assessment-import-template` | administrator, student_affairs | `assessments.import_api.assessment_import_template` | Registered |
| POST | `/assessment-import-previews` | administrator, student_affairs | `assessments.import_api.preview_assessment_import` | Registered |
| POST | `/assessment-import-previews/{batch_id}/confirm` | administrator, student_affairs | `assessments.import_api.confirm_assessment_import` | Registered |
| GET | `/me/tasks` | student | `submissions.api.my_tasks` | Registered |
| GET | `/me/submissions` | student | `submissions.api.my_submissions` | Registered |
| GET | `/assessment-items/{item_id}/submissions` | administrator, student_affairs, lecturer | `submissions.api.item_submissions` | Registered |
| POST | `/assessment-items/{item_id}/submissions` | student | `submissions.api.item_submissions` | Registered |
| GET | `/submissions/{submission_id}/versions` | administrator, student_affairs, lecturer, student | `submissions.api.submission_versions` | Registered |
| POST | `/submission-versions/{version_id}/attachments` | student | `submissions.api.attachment_upload` | U07 · 503 |
| GET | `/attachments/{attachment_id}/download` | administrator, student_affairs, lecturer, student | `submissions.api.attachment_download` | U07 · 503 |
| GET | `/assessment-items/{item_id}/extensions` | administrator, student_affairs, lecturer | `submissions.api.create_extension` | Registered |
| POST | `/assessment-items/{item_id}/extensions` | administrator, student_affairs, lecturer | `submissions.api.create_extension` | Registered |
| PATCH | `/assessment-extensions/{extension_id}` | administrator, student_affairs, lecturer | `submissions.api.update_extension` | Registered |
| GET | `/assessment-items/{item_id}/markbook` | administrator, student_affairs, lecturer | `marking.api.markbook` | Registered |
| PUT | `/assessment-items/{item_id}/marks` | lecturer | `marking.api.update_marks` | Registered |
| POST | `/assessment-items/{item_id}/marks/release` | lecturer | `marking.api.release` | Registered |
| GET | `/module-offerings/{offering_id}/markbook-template` | lecturer | `marking.imports.template` | Registered |
| POST | `/mark-import-previews` | lecturer | `marking.imports.preview` | Registered |
| POST | `/mark-import-previews/{batch_id}/confirm` | lecturer | `marking.imports.confirm` | Registered |
| GET | `/me/marks` | student | `marking.api.my_marks` | Registered |
| GET | `/module-offerings/{offering_id}/result-sheets` | administrator, student_affairs, lecturer | `results.api.sheets` | Registered |
| POST | `/module-offerings/{offering_id}/result-sheets` | lecturer | `results.api.sheets` | Registered |
| POST | `/result-sheets/{sheet_id}/submit` | lecturer | `results.api.transition` | Registered |
| POST | `/result-sheets/{sheet_id}/return` | administrator, student_affairs | `results.api.transition` | Registered |
| POST | `/result-sheets/{sheet_id}/verify` | administrator, student_affairs | `results.api.transition` | Registered |
| POST | `/result-sheets/{sheet_id}/lock` | administrator, student_affairs | `results.api.transition` | Registered |
| GET | `/publications` | administrator, student_affairs | `results.api.publications` | Registered |
| POST | `/publications/previews` | administrator, student_affairs | `results.api.prepare` | Registered |
| GET | `/publications/{publication_id}` | administrator, student_affairs | `results.api.detail` | Registered |
| POST | `/publications/{publication_id}/publish` | administrator, student_affairs | `results.api.publish` | Registered |
| GET | `/publications/{publication_id}/exports` | administrator, student_affairs | `results.reports.export` | Registered |
| GET | `/me/results` | student | `results.api.my_results` | Registered |
| GET | `/me/progress` | student | `insights.api.progress` | Registered |
| GET | `/me/history` | student | `insights.api.history` | Registered |
| GET | `/module-offerings/{offering_id}/analytics` | administrator, student_affairs, lecturer | `insights.api.analytics` | Registered |
| GET | `/me/targets` | student | `insights.api.targets` | Registered |
| POST | `/me/targets` | student | `insights.api.targets` | Registered |
| PATCH | `/me/targets/{target_id}` | student | `insights.api.update_target` | Registered |
| GET | `/me/notifications` | administrator, student_affairs, lecturer, student | `notifications.api.inbox` | Registered |
| POST | `/notifications/{notification_id}/read` | administrator, student_affairs, lecturer, student | `notifications.api.read` | Registered |
| POST | `/me/notifications/read-all` | administrator, student_affairs, lecturer, student | `notifications.api.read` | Registered |
| POST | `/me/devices` | administrator, student_affairs, lecturer, student | `notifications.api.register` | Registered |
| DELETE | `/me/devices/{device_id}` | administrator, student_affairs, lecturer, student | `notifications.api.revoke` | Registered |
| GET | `/audit-events` | administrator, student_affairs | `accounts.api.audit_events` | Registered |
| GET | `/health/live` | public | `core.health.live` | Registered |
| GET | `/health/ready` | public | `core.health.ready` | Registered |
