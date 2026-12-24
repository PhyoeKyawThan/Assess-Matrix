# Assess-Matrix API contract
Base /api/v1/; UUID, snake_case, UTC ISO timestamps, Asia/Yangon display, decimal strings, JSON/multipart, page size 20 max 100. Error {code,detail,fields,request_id}; 400 validation, 401 unauthenticated, 403 denied, 404 hidden/missing, 409 state conflict, 413 size, 415 type, 429 rate, 503 unavailable. Explicit transition actions, atomic bulk operations, idempotency for retries and concurrency control. Native bearer vs browser cookie/CSRF documented separately.
Resource inventory (relative paths; CRUD only where lifecycle permits):
- auth/login, refresh, logout, password-reset, password-reset/confirm; me; users.
- academic-years, academic-periods, modules (code, title, semester, compatible program mappings).
- semester-enrollments (bulk), progression-decisions (apply), module-offerings, teaching-assignments, module-enrollments.
- assessment-plans (publish, revise), assessment-categories, assessment-items (publish, close, complete, attachments).
- assessment-items/{id}/submissions, submissions/{id}/versions, assessment-extensions, files/{id}/download.
- assessment-items/{id}/markbook, marks/bulk, release-marks; assessment-marks/{id}/feedback.
- module-offerings/{id}/result-sheet; result-sheets/{id}/submit, return, verify, lock; announcements (publish, export).
- me/enrollments, assessments, progress, academic-history, results, performance-targets; analytics/module-offerings/{id}; dashboard.
- notifications (read, read-all), me/notification-preferences, me/devices; ai/performance-insights (async status), me/ai-insights.
Current canonical contract is OpenAPI 0.42.0 in `postman/specs/assess-matrix-v1.json`. Modules are mapped to compatible programs and semesters. Placement automatically enrolls students in all matching modules; term offerings and section rosters are generated internally. TypeScript types are generated from this contract and contract tests validate actual DRF responses. The Postman collection mirrors active operations. Inventory is not a complete contract and must not be treated as one.

S02 approval: OpenAPI 0.6.0 approves only login, refresh, logout, CSRF,
current-user and administrator user-management operations. See
`engineering-foundation.md` for transport, permission and session decisions.
The historical OpenAPI change log below records the contract as it evolved. Curriculum versions, stages, mappings, and section operations described in older entries are superseded by OpenAPI 0.30.0 and are removed from the current schema and API. Module program classification described in 0.18.0–0.30.0 is superseded by OpenAPI 0.31.0.

S04 adds semester placements, atomic bulk enrollment, external progression
decisions, offerings, lecturer assignments, and roster creation. Student
Affairs can apply an eligible external decision once. Lecturer reads are scoped
to assigned offerings. Shared-section offerings remain pending university policy.

S05 adds lecturer-owned plans, categories, and assessment items. Publication
requires exact allocation totals at each level. Revisions preserve the previous
plan and can replace it before a published item opens. An item's state is
derived from the server clock and recorded transitions.

S06 adds the student assessment list, scanned private attachments, submissions,
immutable version history, and audited individual extensions. Upload
submissions use a UUID in `Idempotency-Key`, with a new key per version and
the same key on retry. Files are limited to 10 MiB each and accepted in PDF,
JPEG, or PNG format. File uploads require a running ClamAV daemon at
`MEDIA_SCANNER_SOCKET` (defaults to `/run/clamav/clamd.ctl`). Set ClamAV's
stream size limit to at least 10 MiB. The scanner must approve the file before
it enters private media storage. Development downloads pass through Django
authorization. Production requires an internal Nginx alias for
`/_protected_media/` pointing to the backend's media directory.

OpenAPI 0.15.0 includes the markbook and its conditional writes, exact result
evidence, released-only progress, private inbox, optional provider delivery,
and account recovery. Markbook and result transitions require the current
`If-Match` revision from the item's markbook or the result sheet. Recovery
returns the same empty receipt for every valid email and revokes existing
sessions on successful reset. Recovery mail is available once a UCSH HTTPS reset
page and verified Resend sender are configured.

OpenAPI 0.16.0 adds a curriculum editor read at `GET /curricula/{id}/editor/`.
For programs with a duration of four or five years, creating a curriculum
version generates eight or ten semesters in study order. Assigning a duration
to an existing program fills missing semesters in draft versions and keeps
existing IDs and frozen versions intact. A duration can be set once.
Administrators can submit an existing module ID or a new module's code and
title to `POST /curriculum-semester-modules/`. New modules and their semester
assignments are saved together. Student Affairs can read the editor data.

OpenAPI 0.17.0 adds `GET /semester-modules/` and `POST /semester-modules/` for
Administrators and Student Affairs. A standalone module is created with its
code, title and semester number (1–10). Codes remain unique across the catalog.
Teaching can offer it in sections at that semester. Existing modules retain
their curriculum associations and their teaching eligibility.

OpenAPI 0.18.0 requires `program_name` when standalone modules are created.
The accepted values are `CS`, `CT`, and `CST` (common first year). Older
standalone modules can return a null program. Program names classify modules
in the catalog and do not assign students to programs.

OpenAPI 0.19.0 validates new module programs by semester. Semesters 1–2 require
CST. Semesters 3–10 require CS or CT. Invalid combinations return 400 with a
`program_name` field error. Existing module records are still readable.

OpenAPI 0.20.0 extends the administrator user directory. The list accepts
`search` (username or email substring), `role`, and `is_active` filters,
combined before pagination. Directory responses include activation and password
setup status. Administrators can supply an initial or replacement password.
Django validates passwords and API responses omit them. Password replacement
revokes existing sessions. Omitting the initial password preserves the existing
account creation behavior.

OpenAPI 0.21.0 adds `GET /semester-enrollments/student-options/` for Student
Affairs. The required `search` parameter matches active students by username or
full name before pagination. Each option returns only its account ID, username
and name. The web enrollment form submits the selected account ID through the
existing semester placement endpoint.

OpenAPI 0.22.0 uses the frozen curriculum semester for module assignment in
CST, CS and CT. CST covers semesters 1 and 2. CS and CT cover semester 3 onward.
Enrollment creates or reuses delivery offerings and roster entries for the
mapped modules. A shared module can be mapped to both the CS and CT lists.
A verified progression decision from CST semester 2 can target CS or CT
semester 3. Section rosters and lecturer permissions remain scoped to their
delivery offerings. Existing records and other program codes retain their
historical assignments.

Administrators and Student Affairs can search student accounts (including
inactive accounts) at `GET /students/history-options/` and read a student's
paginated placements at `GET /students/{id}/academic-history/`. Placements
include the modules actually assigned, released assessment marks and feedback,
and the student's locked module totals. History reads existing records.
Approved progression for CST, CS and CT advances one semester at a time.

OpenAPI 0.23.0 adds `GET /term-preparation/` and `POST /term-preparation/` for
Student Affairs. Preview compares a source and a later term. An eligible
external progression decision is required to promote. A repeat can be placed
in a compatible term, or recorded without enrollment for later review.
Pending reviews do not create placements. Each reviewed page is confirmed
atomically and history remains linked to the original enrollments.

OpenAPI 0.24.0 adds `GET /academic-years/{id}/module-lecturers/` and
`POST /academic-years/{id}/module-lecturers/` for administrators. Each
academic year and module can have one default lecturer. Eligible existing
offerings and new offerings inherit that lecturer. Changes preserve manual
offering assignments, ended terms, and offerings with an assessment plan or
result sheet. Changing a lecturer in Teaching creates an offering-specific
assignment. Lecturer access continues to be scoped to assigned offerings.

OpenAPI 0.25.0 adds term and text filters to the enrollment directory and
returns student, curriculum, and section labels on the list. The term
preparation preview supports student search and saved-review filters. Filters
apply server-side before pagination. Enrollment and promotion still use the
existing placement and confirmation endpoints.

OpenAPI 0.26.0 adds the optional `curriculum_semester_id` filter to the yearly
module lecturer directory. It uses curriculum mappings and combines with module
search before pagination. A filter does not change the scope of the assignment,
which remains one default lecturer per module and academic year.

OpenAPI 0.27.0 adds `PATCH /semester-modules/{id}/` for Administrators and
Student Affairs. Requests can update the module name, semester, or program.
Semester and program edits validate the resulting pair and return HTTP 409 if
the module has a curriculum mapping, teaching offering, or yearly lecturer.
Title changes return HTTP 409 if the module appears in a frozen curriculum.


OpenAPI 0.28.0 adds `DELETE /semester-modules/{id}/` for Administrators and
Student Affairs. A standalone module can be deleted only while it has no
curriculum mappings, teaching offerings, or yearly lecturer assignments. A
referenced module returns HTTP 409; a successful delete returns HTTP 204.

OpenAPI 0.29.0 allows semester placements without section assignment. The
request supplies `program_code` and semester number (1–10); a curriculum-stage
ID remains optional for legacy callers and existing history. Student Affairs
and Administrators can place one student or submit an atomic batch of up to 100.
The server ensures the matching module offerings and roster entries for the
semester, regardless of program. A delivery offering can have no section; existing
section-linked offerings and placements remain readable. Directory and history
responses return nullable section and curriculum-stage IDs where a placement
was created without them.

The term-preparation preview and confirmation operations are available to
Student Affairs and Administrators. Promotion is a manual per-student action;
the server derives the next semester and does not use marks, pass/fail rules,
or calendar dates to advance students. A promotion option is available only
when the next semester has modules in the standalone module catalog. CST
semester 2 requires an explicit CS or CT destination. Pending decisions create
no placement. Confirmation keeps the source and actor in the audit record and
accepts an identical retry. Enrollment directory filters include program and
semester; legacy section filtering remains available for existing placements.

Module offerings can omit `section_ids` or send an empty list for delivery to a
whole program-semester cohort. An offering can be unsectioned only while its
roster and assessment state permit the change. Section assignment remains
available for later institution-approved class structures.


## OpenAPI 0.31.0 — semester-only module catalog and roster import

- Modules contain only `code`, `title`, and `semester`; module program classification has been removed. Students retain CS/CT/CST on placement records.
- Placement creates/reuses every module offering for the selected semester, independent of student program. Adding a module synchronizes current-period students in that semester.
- `python manage.py import_ucsh_rosters` reads the first timetable worksheet and each cohort's `All*.xlsx` workbook. It creates modules and student accounts with a hashed default password (`P@ssw0rd` unless `ASSESS_MATRIX_SEED_PASSWORD` is set). Emails are left blank. Dry-run is the default; `--commit` writes, and `--academic-period-id` additionally creates semester placements and module rosters.
- The importer prints counts only and does not include student names in output. It does not reset passwords on existing accounts. Student workbooks remain runtime inputs and are not part of application fixtures.

## OpenAPI 0.30.0 — semester-only academic setup (superseded module classification)

- Modules are created and maintained directly with `code`, `title`, `semester`, and `program_name`; no curriculum version or academic-year input is used. CST is valid for semesters 1–2, while CS and CT are valid for semesters 3–10.
- A semester placement stores academic period, program code, semester, roll number, and student. A student has one placement per academic period. There are no section or curriculum-stage fields.
- Placement creates/reuses all module offerings matching its program and semester in that period, then creates the corresponding roster entries. Adding a module synchronizes currently active period placements only.
- Current period uses the Asia/Yangon-aware instant within `starts_at <= now < ends_at`; overlapping active periods return 409 and stop synchronization. Closed periods and result history are not changed by catalog edits.
- Promotions remain explicit staff decisions. The target period is selected; semester advances one step, and CST semester 2 requires a staff choice of CS or CT. The system does not use marks or dates to make progression decisions.
- Module offerings are unique by academic period and module. Module roster writes are read-only through the API; enrollment synchronization is backend-owned.
- Module assignments are selected by academic year and term, then filter modules by semester. Student Affairs can view offering analytics; lecturers remain scoped to assigned offerings.

Forward migrations remove curriculum and section schema while backfilling placement semesters from the old links. Conflicting semester assignments, missing placement stages, or duplicate offerings with dependent history stop the migration with a reconciliation error. Older migration files remain unchanged.


## OpenAPI 0.32.0 — term-specific module assignments

- Administrators select an academic year and one of its terms, then assign a lecturer to each module for that term. The same lecturer can receive multiple modules, and a module can have a different lecturer in another term.
- The former `/academic-years/{id}/module-lecturers/` endpoint and `AcademicYearLecturer` model are removed. The migration drops only the obsolete year-level default records and reference. Per-term `TeachingAssignment` rows attached to module offerings are preserved.

## OpenAPI 0.33.0 — academic term operational report

`GET /analytics/academic-periods/{id}/` provides Student Affairs with a paginated, searchable report for the selected academic period. Summary counts cover all enrollments and offerings in that period, including assigned offerings and locked result sheets. Module rows include assignment presence, result-sheet state and existing comparable released-mark analytics. Search matches only module code or title. Missing result sheets and unavailable statistics are represented by null values. No cross-module grade or official publication rule is introduced.

The term assignment endpoint populates the matching semester roster when it creates a new offering. Retrying a successful assignment reuses the offering and teaching assignment IDs.

## OpenAPI 0.34.0 — official result publication and report export

Student Affairs prepares an announcement with `POST /announcements/` using one academic period, semester, explicit student program (`CS`, `CT`, `CST`, or null for the entire semester), and selected locked `result_sheet_ids`. The server validates term/semester compatibility and requires a locked snapshot record for every selected student in each chosen module. A retry of the same selection returns the original announcement. Program filtering uses the student's recorded placement, not an inferred module classification.

`GET /result-sheets/` supports `academic_period_id`, `semester`, and `status` filters. The prepared announcement records immutable cohort, module, category and grade evidence. Staff review its metadata and explicitly confirm using `POST /announcements/{id}/publish/`. The action is atomic and idempotent; one module enrollment may have only one published result. An overlapping publication returns 409 without adding any records. Students receive an inbox notice without marks and read their own paginated official results at `GET /me/results/`.

`GET /announcements/{id}/export/?file_format=xlsx` or `pdf` returns the published report to Student Affairs only. Excel is the default. Both formats contain the UCSH-inspired cohort summary and module-level category allocations and contributions, exact total, and locked decimal totals. Excel uses literal decimal text to preserve values beyond its numeric precision; PDF paginates and repeats identity columns for wide tables. Values are derived from the frozen assessment snapshot. No new rounding or non-graded status policy is inferred, and no final examination marks, GPA or automatic progression are introduced.

## OpenAPI 0.35.0 — semester placement Excel import

`POST /semester-enrollments/import/` accepts multipart fields `academic_period_id`
and `file`. Staff select one academic period, then upload an `.xlsx` or `.xls`
workbook (maximum 5 MiB). The first worksheet's first non-empty row must contain
`username`, `program_code`, `semester`, and `roll_number`. Each username is
resolved to an existing active student account; workbook users never need to
enter internal account UUIDs. The import accepts up to 100 data rows and applies
the full batch atomically. Workbook or row validation errors identify the
worksheet row, and no placement is written when any row is invalid.

## OpenAPI 0.38.0 — editable account names

The institution's available student identifier is the username, which may be
the student's roll number. Account records can contain first and last names,
returned as `name` in user-management responses and searchable in the directory.
Administrators can optionally submit `full_name` when creating an account and
update it later; institutional email can remain blank until supplied by the
university.

## Local academic workbook in 0.39.0

Administrators download `GET /academic-imports/template/` and submit multipart
`file` and `term` (1 or 2) to `POST /academic-imports/preview/`. The preview
returns counts, changes and sheet, row and field errors. Any error prevents
confirmation. Send the identical file, term and the signed `preview_token`
to `POST /academic-imports/commit/` within 15 minutes. A stale or mismatched
preview returns 409. A confirmed import returns its receipt. The latest 20
receipts are available from `GET /academic-imports/`. See the OpenAPI examples
and [workbook guide](academic-workbook.md).

## 0.40.0 · Optional teaching sections

- Administrator and Student Affairs placements accept an optional section. Trim outer space, uppercase ASCII, then match `[A-Z0-9][A-Z0-9_-]{0,11}` or use the empty string. Within a period, program and semester, use either named sections or an unsplit cohort. Roll numbers stay unique across sections. Filter omission includes all sections. An empty section filter matches only unsplit rows.
- PATCH /semester-enrollments/{id}/ accepts only expected_section and section. An identical retry is safe. Stale changes, incompatible cohort modes or existing plans, results and related work block a transfer with 409. The correction moves every applicable module together. Term preparation and progression take target_section independently. Pending choices have no destination.
- Administrators assign by module_id, program_code, section and lecturer_id within one period. CST is implicit only for semesters 1–2. A legacy offering retains its own ID, assignment and history. No new mixed offerings or automatic splits. Keep unresolved co-teachers for review outside the account list. Neither manual nor Excel changes may replace lecturers after plans or results.
- A semester 3 module with CS A, CS B and CT unsplit has three offerings. A lecturer assigned CS A and CT sees only those two classes. Two different program cohorts may both use A. Filters and counts apply after authorization.
- The annual workbook retains eight tabs. New enrollment rows append section. Assignment rows append program_code and section to module_code and lecturer_id. Old assignments require exactly one unambiguous unsplit cohort. An ambiguous preview returns a row issue and no token. The enrollment-only upload also accepts section.
- Student Affairs selects locked sheets. Each selected module must cover every chosen placement exactly once across all its sheets. Preserve per-row offering and snapshot provenance. The API lists result_sheet_ids per module. Identical category titles, allocations and plan totals can share one report. Return 409 for incompatible structures until a reporting rule is agreed. Existing exports retain their original schema.

## OpenAPI 0.41.0

This contract version is superseded by 0.42.0 below. The elective fields described here are no longer accepted.

## OpenAPI 0.42.0 · Semester module mappings

Module writes require `program_codes`: `CST` for semesters 1–2, and `CS`, `CT`, or both for semesters 3–10. Placement, progression and workbook import automatically enroll each student in all modules matching the target semester and program. Staff cannot create module offerings directly; term offerings and rosters are synchronized from module mappings, placements and lecturer assignments. Module assignments accept a complete `lecturer_ids` team and optional section. The markbook returns `graded_count` across all pages.

POST to `result-sheets/{id}/submit/` with the current quoted revision in `If-Match` and an empty object to approve or `{"withdraw":true}` to withdraw. Read `my_ready`, `ready_by`, `lecturers`, `history` and the returned status. The last approval submits the sheet. A stale revision or incomplete evidence returns 409. Both reviewing roles can filter by `academic_year`, `term`, `semester`, `program_code`, `section`, `module_code` and `status`. Return requires a nonblank reason. Student Affairs alone controls publication and export.
