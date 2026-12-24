# Codex handover
S02 merged into main. The local continuation implements the academic catalog,
enrollment, assessment planning, private submissions, markbook, result evidence
review, progress, inbox, and account recovery. OpenAPI 0.40.0 identifies
implemented operations. Development uses synthetic fixtures and the production
configuration stages the preserved Django and Expo architecture.

University decisions still gate official rounding, treatment of non-graded
statuses, general late windows, shared offerings, published announcements,
official Excel templates, post-lock corrections, and AI data processing and
retention. Verify the production host, Android Firebase registration,
Resend delivery, university UAT, and backup recovery before release.
See [API contracts](api.md), [deployment](deployment.md), and the
[policy register](traceability.md).

Local verification passed 18 backend tests on both MySQL 8.4 and SQLite,
OpenAPI validation and the matching Postman operation inventory, mobile unit
tests and type checking, the web export, and an Android JavaScript bundle.
The browser smoke test covered active navigation, the student progress empty
state, cross-role route protection, and the inbox at 320 CSS pixels. An isolated
Nginx smoke test confirmed direct private-media denial, upstream authorization,
internal redirects, and private caching headers. Compose configuration and Django
deployment checks passed. Push-enabled APK testing and live delivery require the
school's Firebase and Resend setup.

A local recovery drill restored a MySQL 8.4 dump and its private media into
isolated destinations. Verification checked backup checksums, migrations,
enrollment history, exact locked result evidence, and file integrity and access.
The production image build retry timed out while downloading base layers.
The staging drill and live service checks are still pending.

Scheduled assessment reminders now honor individual extensions, skip students
with an existing submission, and deduplicate each student's deadline. The
18-test suite verified these behaviors on MySQL 8.4 and SQLite.

The native local acceptance run used MySQL, Redis, Celery, Django, Nginx, and
the Expo web export. It verified web routes and cookie authentication for all
four roles, admin directory access, anonymous denial, a student's released
mark, and a Celery worker response through Redis. The native MySQL suite passed
all 18 tests. See [local setup](../backend/README.md#native-local-testing).

## Current academic setup

Admin and Student Affairs add modules with code, name, semester and program mapping: CST for semesters 1–2; CS, CT or both for semesters 3–10. Each student placement automatically enrolls in all mapped modules for that semester and program. Backend offerings and section rosters are synchronized from placements and mappings; staff assign lecturers per term and section. See the [workbook guide](academic-workbook.md) and [API contract](api.md).

The UCSH spreadsheet importer is `backend/curriculum/management/commands/import_ucsh_rosters.py`. It reads the first worksheet of the supplied timetable and `All*.xlsx` workbooks per cohort. Run it without `--commit` to review redacted counts. For 2CS and 3CS, use worksheets identifying A or B. An optional `All` sheet must agree with the combined membership. Supply `--lecturer-column N` with the one-based timetable column to flag multiple lecturer names. Verify each login against the official directory. To import accounts and modules use `uv run python manage.py import_ucsh_rosters --commit`; add `--academic-period-id <UUID>` to create semester placements and rosters. New students use username `<roll-prefix>-<three-digit-seat>`, have blank email for later UCSH addresses, and receive the default password `P@ssw0rd` (override with `ASSESS_MATRIX_SEED_PASSWORD`). Existing passwords are not changed. Keep the real roll-call spreadsheets out of Git.
Run `uv run --python 3.12 --env-file .env python manage.py migrate` from
`backend/` to apply all pending migrations on an existing local database.
Run `npm ci` from `mobile/` before restarting Expo.

The local verification passed 26 backend tests on SQLite and MySQL 8.4, 11
frontend tests, type checking, lint, and the web export. The browser test verified
that crossing the Semester 2–3 boundary clears an incompatible program and that
a valid Semester 3 module saves.

## S11 web acceptance

With synthetic accounts and a local Django and SQLite backend, all four roles
signed in, opened a role page using the keyboard, were redirected away from
another role's page, and signed out in Chromium. The Modules, Assessments,
Verification, and Progress pages were tested at 320, 768, and 1280 CSS pixels.
The navigation fits at each width, and axe reported no WCAG A or AA violations
on those pages after navigation. This pass covered sign-in and navigation.

### Historical four-role coursework walkthrough (December 14)

On December 14, 2026, the browser workflow passed on `main` at `c5b29f1`.
The Expo web export used real browser sessions against a local Django server
and a fresh SQLite database with synthetic accounts.

| Role | Observed result |
|---|---|
| Administrator | Created a Semester 1 CST module, filled and froze an eight-semester curriculum, and created the academic period and section. Offered the standalone module and assigned the lecturer. |
| Student Affairs | Enrolled the student and assigned a roll number. Returned the submitted result sheet with a reason, verified the lecturer's resubmission, and locked the evidence. A fresh read still showed the locked state and the exact total of 15/2. |
| Lecturer | Saw the enrolled student on the roster. Published a plan and online assessment, reviewed both submission versions, closed the assessment, and saved 15/20 with feedback. Completed the assessment, released marks and feedback, and submitted the result sheet for verification. Saw the return reason and resubmitted the sheet. |
| Student | Submitted text and saved a revision. Both versions remained visible. The saved mark was hidden until release, then the student saw 15/20, the lecturer's feedback, and 75% progress. Access to the staff result sheet was denied. |

Each role was redirected away from another role's home page and signed out
successfully. This walkthrough covered text submissions and internal result
review. Native Android acceptance and official publication and reporting
remain open.

### Native feature coverage update — December 16, 2026

The native app now includes an Admin user directory with server-side search,
role and status filters, pagination, and account create/edit flows. Admin and
Student Affairs can search students and review recorded placements and released
marks. Admin can create academic years, search and filter yearly module
assignments, find active lecturers, review a default assignment, and save it.
Student Affairs can choose source and target terms, review students, set
promotion or repeat decisions and destinations, and confirm enrollments. These
screens use the existing authenticated endpoints and generated API types; no
API contract or backend changes were needed. Type checking and lint pass. Device
acceptance is still pending and should be done by the user with the EAS build.

The curriculum and section models have been removed from the active workflow and schema by forward migrations. The December 18 publication update below supersedes the previous implementation status.

### Browser uploads with live ClamAV

On December 14, 2026, Chromium exercised the browser file picker and private
downloads against local Django, SQLite, and ClamAV 1.4.7 with signature database
28210. Django sent file bytes to the daemon over a Unix socket.

- The lecturer uploaded a clean PDF while the plan was a draft. The student
  could download it only after the assessment was published. The attachment
  control appears only after the app confirms that the plan is a draft.
  Existing attachments stay visible after plan publication.
- The daemon detected the harmless EICAR signature embedded in a test PDF.
  The lecturer's attachment and the student's mixed batch were both rejected.
  The rejected student batch created neither a submission nor a stored file.
  The browser displayed the screening error on both forms.
- A clean coursework PDF downloaded byte-for-byte for its author and assigned
  lecturer. A classmate and Student Affairs were denied access.
- With the scanner socket unavailable, a revision returned HTTP 503 without
  creating a file or version. Retrying after restoring the socket saved the
  next version.

## Lecturer web workspaces

**Assessments** provides searchable plan, category, item, and extension lists
with module offering filters. Open a published item to review submissions or
jump to its roster. **Markbook** provides separate controls for grades,
feedback, completion, and release. Its **Result sheets** view still submits
module evidence to Student Affairs. The web screens use the existing assessment
and marking endpoints.

## Student Affairs web workspaces

**Verification** provides a searchable result-sheet queue, status filters,
and a student totals table with exact values. Return, verify, and lock each
require confirmation against the reviewed revision. Locked sheets remain
available for read-only review.

**Reports** lists module offerings by academic period and displays mean and median based on comparable released marks.

## Student web workspaces

**Tasks** provides assessment search and status filters, Myanmar-time
deadlines, submission receipts, and version history. The submission form
supports the text, link, and file types enabled for each assessment.

**Progress** provides module and term filters, personal targets, and a table
of released graded contributions. It displays released raw marks and feedback
alongside those contributions and links back to the corresponding task.

## Semester-only enrollment and term placement

OpenAPI 0.31.0 is implemented with program-and-semester placements and a semester-only module catalog, with no curriculum or section links. Admin and Student Affairs can use the
semester enrollment directory and manually prepare a later term. The server
offers promotion only when that next semester has a module catalog entry;
CST semester 2 requires an explicit CS or CT choice. Decisions are audited and
never inferred from marks or dates. Semester-only module offerings create roster
entries for every placement in the module semester, regardless of program.

The supplied live roster was not copied into fixtures or source control. See the dated implementation status below for the latest local verification and database availability.

## Next phases

1. **S11 local acceptance and hardening.** Verify native Android navigation and
   pickers with the EAS build when it is available.
2. **Institutional policy review.** Confirm rounding, non-graded statuses, late
   windows, shared offerings, report acceptance, and the post-lock
   correction workflow with UCSH. Finish policy-dependent work against the
   approved rules. AI data use and retention require separate approval.
3. **S12 release readiness.** After local acceptance and approval to stage, verify
   Firebase and Resend using university test accounts, repeat the backup and restore
   drill on staging, and record deployment and rollback evidence.


## Semester-only workflow implementation — December 18, 2026

The semester-only workflow is implemented in the active API contract, backend services, Expo screens, and documentation. Forward migrations remove the curriculum version/stage/mapping tables and Section model, backfill placement semesters from old links, enforce one module offering per period, and prevent ambiguous semester history from being silently discarded. Module creation synchronizes current-period rosters by semester; closed periods and released results remain unchanged. The current academic period is determined by calendar timestamps, and overlapping periods stop synchronization with a conflict. OpenAPI 0.31.0 removes the module-level program field. The runtime spreadsheet importer lives at `backend/curriculum/management/commands/import_ucsh_rosters.py`.

Local verification for the roster import and semester-only catalog: 34 backend tests passed on SQLite; Ruff passed; migration consistency reported no model drift; OpenAPI validator passed; mobile typecheck, ESLint, and 5 Vitest tests passed. The provided workbook files parsed into 42 modules and 334 accounts. An in-memory SQLite commit and rerun verified password hashing and idempotency. Local MySQL was unavailable during migration history checks (`Can't create TCP/IP socket`), so the migrations have not been applied to the user's MySQL database.

## Academic term reports and assignment hardening — December 18, 2026

OpenAPI 0.33.0 adds an operational academic term report for Student Affairs. The report uses the selected academic period and includes enrolled students, offering count, lecturer assignment coverage, locked result-sheet count, and searchable, paginated module analytics. The web view uses a responsive table and the native view uses cards. The same report calculations and permission checks serve both platforms. Mean and median reuse the existing comparable released-mark calculation; unavailable values remain null. University approval is still needed for official results publication, report templates and assessment policies, and AI processing.

The term assignment workflow now populates the matching semester roster when the assignment creates an offering, reuses existing assignment IDs on repeat requests, and clears the selected term when the year changes. Module semester editing no longer refers to the removed yearly-assignment model. The assignment receipt example and Postman descriptions now match the active term endpoint.

Verification: 35 backend tests passed on SQLite, including term isolation, empty-term reports, report pagination/search, role denial, unpublished mark exclusion, exact released-mark analytics, locked-sheet counts, and term assignment roster creation and retry. Ruff passed, Django system checks and the migration drift check passed, and mypy passed for the changed API modules. The OpenAPI validator passed and all 117 operations matched the Postman inventory. Mobile type checking, ESLint, five Vitest tests and the Expo web export passed. Live MySQL migration application and manual Android/device acceptance remain outstanding.

## Official cohort result publication and reports — December 18, 2026

OpenAPI 0.34.0 implements the previously drafted publication, export and own-result operations. Student Affairs selects an academic term, semester, explicit program (or all programs), and locked module sheets. The placement program selects CS, CT or CST students independently of the semester-only module catalog. Preparing a publication freezes the reviewed evidence, and explicit confirmation creates one official result per module enrollment and an inbox event for the eligible students. A student sees only their published results. Duplicate selections and publish retries reuse the existing publication; overlapping publications return 409. The existing locked mark and progression rules continue to apply.

Nine supplied UCSH assessment workbook structures informed the output layout: a cohort summary plus a module worksheet with assessment category contributions and totals. Both XLSX and PDF follow this structure, including exact totals captured by the backend. Workbook mark values are written as literal decimal strings to prevent Excel from losing snapshot precision, and text cells cannot become formulas. No live student data or original assessment workbook was copied into the repository. PDF uses WeasyPrint and installed Myanmar-capable fonts, XLSX uses XlsxWriter. The new dependencies are pinned and locked; native Linux setup and CI install the necessary Pango runtime and fonts.

Local verification: 36 backend tests passed on SQLite, including a full review-to-publication workflow, XLSX content checks, PDF generation, CS/CT cohort isolation, cross-role denial, overlapping publication rollback and idempotency. Ruff and mypy for the changed backend modules, Django checks, migration drift check, OpenAPI validation, and the matching 117-operation Postman inventory passed. Mobile type checking, ESLint, five Vitest tests, and Expo web export passed. A synthetic two-page A4 PDF was rendered and visually inspected, including Burmese student text and module details. The configured MySQL account was denied CREATE DATABASE, so an independent MySQL 8.4.13 instance was initialized in a temporary directory with a private Unix socket. All 36 backend tests passed on that instance, including the full migration chain, and it was stopped after verification. The live academic database was not migrated or used for tests. Apply the new `results.0002` migration with the preceding academic migrations when ready to run against local data. Native Android acceptance and official institutional rounding/non-graded status policies remain open.

## Optional teaching sections · local handover · 18 December 2026

The [seven-phase record](agile/section-aware-teaching-plan.md#local-implementation-record) covers the changes on `feat/core-excel-global-entry`. The [annual workbook guide](academic-workbook.md) and OpenAPI 0.40.0 supersede earlier descriptions of shared semester rosters. No real workbook, account credentials or database backup belongs in Git.

### Migration and recovery

1. Back up the database and private media together. Test the restoration on a separate database. Record counts of placements, offering IDs, rosters, assignments and locked sheets before upgrading.
2. Apply the enrollment and teaching migrations together with `python manage.py migrate`. An offering with a single roster program takes that program and a blank section. An empty semester 1 or 2 offering is CST. A mixed roster or an empty upper-year offering is marked `LEGACY`. The migration preserves primary keys and existing academic evidence.
3. Compare the saved counts and IDs. Review the affected offering IDs privately with `ModuleOffering.objects.filter(program_code="LEGACY").values_list("id", flat=True)` in a Django shell after importing the model from `teaching.models`. Mixed classes retain their original assignment and evidence. Reconcile them with the registrar before changing their structure. The importer and assignment forms block automatic splits. Use separate offerings for a new term.
4. If the release must be rolled back after split data has been written, stop writes and restore the matching application, database and media backup. A reverse migration refuses to collapse named sections or multiple offerings for one module in a period. Preserve any post-upgrade records for separate reconciliation. Never combine locked rows to bypass this guard.

### Readiness and outstanding checks

- Start with a private copy of the current template. Confirm the official student and lecturer login IDs, compare each class against its roll call and check term assignments against the timetable. Do not turn a list of lecturer names into one account. The local parser can flag multiple names for review. Co-teaching policy remains open.
- Preview each term separately. Resolve every row error before confirming. A changed assignment, roster or section can invalidate the preview. Preview again after a correction. An identical confirmation retry returns the original receipt within the token lifetime.
- A protected plan, result sheet or related student target blocks an unsafe move. Changes to official evidence require an institutional decision. Matching categories, allocations and exactly one locked row per student and module are required for a combined report.
- The private source workbooks were unavailable. The local web exercise used a filled copy of the shipped template and synthetic accounts. The Android JavaScript bundle exported successfully. Repeat the enrollment, lecturer, review and student workflows on a device before mobile release.

## Term 1 acceptance on 2026-12-23

Apply teaching 0007 and results 0003 together. Use the [V3 workbook instructions](academic-workbook.md). Private files stay outside source control. The isolated import matched 334 students, 42 modules, 87 offerings, 103 assignments and 2,111 roster links. The two web programming options split 20 and 47. Confirm provisional lecturer identities, calendar boundaries and the unsplit fifth-year CS assumption with UCSH before operational use. First-year placements and second-term placements remain blank. No official marks were imported.

The calendar uses Myanmar local time. Term 1 includes December 1, 2026 through May 21, 2027. Term 2 includes June 7 through November 12, 2027. End timestamps are exclusive at midnight the next day.

Local checks used a private MySQL 8.4 socket and separate databases for the import, synthetic regressions and browser smoke test. The 90 backend tests cover concurrent lecturer approval, stale markbook revisions, correction, role restrictions and elective publication. Ten frontend tests cover class filtering and existing workflows. Headless Chromium checked the Administrator verification filters and enrollment review at 1366 and 390 pixels, including saving a synthetic placement at 390 pixels. Native Android still needs a device check.

Security follow-up remains open for [Pillow GHSA-rr9w-vmjp-9cg9](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9). OSV reported Pillow 13.0.0 via the PDF dependency tree. No patched version was listed on December 23. The backend has no direct ImageMath calls. Keep the audit enabled and retest the PDF export after a patched release.

## Current semester mapping implementation

The 0.42.0 contract and implementation use program mappings on each module. Enrollment, progression and workbook import attach all matching modules for the student's term, semester and program. Staff create term-scoped lecturer assignments; the service maintains offerings and section rosters. Elective selection and manual offering creation are removed from the user workflow.

The plain eight-sheet workbook is `backend/academics/workbooks/academic-setup.xlsx`; the [guide](academic-workbook.md) documents its columns and lookup fields. Backend verification completed with 92 synthetic SQLite tests. Mobile typecheck, lint and 9 tests passed; Expo web export passed. Django checks and migration model consistency passed, but the MySQL migration-history check could not connect because the local MySQL socket was unavailable. The existing local database was not modified during these checks.

The live Google Sheet was not edited: this workspace has no Google Sheets write connector. Import the updated local template into Google Sheets to apply the new eight-sheet layout.
