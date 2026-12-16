# Codex handover
S02 merged into main. The local continuation implements the academic catalog,
enrollment, assessment planning, private submissions, markbook, result evidence
review, progress, inbox, and account recovery. OpenAPI 0.19.0 identifies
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

Admin and Student Affairs can add standalone modules from **Modules** with a
code, name, semester, and program. The form and API require CST in Semesters
1–2 and CS or CT in Semesters 3–10. Earlier entries retain their data, including
unassigned programs. Teaching can use a standalone module in a section with the
same semester number. See [API contracts](api.md) for the request and role rules.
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

### Four-role coursework walkthrough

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

**Reports** lists sections by academic term and displays module coverage,
mean, and median based on comparable released marks.

## Student web workspaces

**Tasks** provides assessment search and status filters, Myanmar-time
deadlines, submission receipts, and version history. The submission form
supports the text, link, and file types enabled for each assessment.

**Progress** provides module and term filters, personal targets, and a table
of released graded contributions. It displays released raw marks and feedback
alongside those contributions and links back to the corresponding task.

## Next phases

1. **S11 local acceptance and hardening.** Verify native Android navigation and
   pickers with the EAS build when it is available.
2. **Institutional policy review.** Confirm rounding, non-graded statuses, late
   windows, shared offerings, publication, Excel templates, and the post-lock
   correction workflow with UCSH. Finish policy-dependent work against the
   approved rules. AI data use and retention require separate approval.
3. **S12 release readiness.** After local acceptance and approval to stage, verify
   Firebase and Resend using university test accounts, repeat the backup and restore
   drill on staging, and record deployment and rollback evidence.
