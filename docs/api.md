# Assess-Matrix API contract
Base /api/v1/; UUID, snake_case, UTC ISO timestamps, Asia/Yangon display, decimal strings, JSON/multipart, page size 20 max 100. Error {code,detail,fields,request_id}; 400 validation, 401 unauthenticated, 403 denied, 404 hidden/missing, 409 state conflict, 413 size, 415 type, 429 rate, 503 unavailable. Explicit transition actions, atomic bulk operations, idempotency for retries and concurrency control. Native bearer vs browser cookie/CSRF documented separately.
Resource inventory (relative paths; CRUD only where lifecycle permits):
- auth/login, refresh, logout, password-reset, password-reset/confirm; me; users.
- academic-years, academic-periods, programs, curricula (editor), curriculum-semesters, modules, semester-modules, curriculum-semester-modules, sections.
- semester-enrollments (bulk), progression-decisions (apply), module-offerings, teaching-assignments, module-enrollments.
- assessment-plans (publish, revise), assessment-categories, assessment-items (publish, close, complete, attachments).
- assessment-items/{id}/submissions, submissions/{id}/versions, assessment-extensions, files/{id}/download.
- assessment-items/{id}/markbook, marks/bulk, release-marks; assessment-marks/{id}/feedback.
- module-offerings/{id}/result-sheet; result-sheets/{id}/submit, return, verify, lock; announcements (publish, export).
- me/enrollments, assessments, progress, academic-history, results, performance-targets; analytics/module-offerings/{id}, analytics/sections/{id}; dashboard.
- notifications (read, read-all), me/notification-preferences, me/devices; ai/performance-insights (async status), me/ai-insights.
Before implementation, author OpenAPI 3.1 operation IDs, exact methods, request/response schemas, examples, status codes, security, object scope, state constraints and pagination/filtering. Canonical spec under postman/specs; generated TS types and Postman collection derived from it. Validate schema and contract tests in CI, reject drift. Inventory is not a complete contract and must not be treated as one.

S02 approval: OpenAPI 0.6.0 approves only login, refresh, logout, CSRF,
current-user and administrator user-management operations. See
`engineering-foundation.md` for transport, permission and session decisions.
S03 extends the canonical catalog with academic years, periods, programs,
curriculum versions, stages, modules, stage-to-module mappings, and sections.
Administrators manage the catalog. Student Affairs can read it for placement.
Curriculum freeze is irreversible, and section creation requires a frozen
curriculum stage with a matching term. Later-sprint operations remain feature
gates.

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
