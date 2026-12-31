# Assess-Matrix mobile and web client

Expo SDK 58 client for Android and responsive web. The active mobile baseline
uses thin role-gated routes under `src/app` and the implemented v2 API screens,
session handling, and API client under `src/features/current-api`. Shared theme
and date-picker components live under `src/shared`.

```bash
npm ci
npm run typecheck
npm run lint
npm run export:web
```

Run the Django development server on port 8000. The Expo web server forwards
same-origin `/api/v2/` requests to Django. Add `http://localhost:8081` to
`DJANGO_CSRF_TRUSTED_ORIGINS` for local browser writes (shown in the backend
`.env.example`). Android emulators use the host bridge
at `10.0.2.2`; a physical device should set `EXPO_PUBLIC_API_URL` to a reachable
backend URL.

The app includes account sign-in, password change, account administration,
academic catalogs and term setup, term placements, workbook imports, teaching
rosters, assessment allocations and activities, text/link submissions, individual
extensions, direct mark entry and markbook workbook workflows, explicit feedback
release, result review, lock and manual publication, PDF/XLSX exports, student
progress, marks, results, history, targets, and private inbox. The v2.13
read-only integration adds persistent own submission history, staff publication
and assigned extension directories, and the student’s own published, immutable
result totals and assessment breakdown. Production acceptance remains separate.

Password recovery, private attachment processing, correction of frozen results,
and external notification delivery remain policy-gated. See the backend handoff.

The earlier domain-screen implementation and standalone design prototype have
been removed. Add future screens against the approved v2 OpenAPI contract and
keep each Expo route as a thin wrapper around the active feature code.

## Repeatable synthetic Chrome acceptance

Use a disposable **empty** local MySQL schema named `assess_ui_*` (never am_db
or any current/legacy institution database). Export the web build, then from
the backend folder with explicit local MySQL environment variables:

```sh
# Mobile folder
npm ci
npm run export:web -- --output-dir /tmp/assess-web

# Backend folder; configure DATABASE_ENGINE, DATABASE_NAME, DATABASE_USER,
# DATABASE_PASSWORD (if needed), DATABASE_HOST and DATABASE_PORT externally.
uv run python contracts/serve_browser_fixture.py --web-root /tmp/assess-web --seed

# Mobile folder, in a second terminal, with Google Chrome installed
ASSESS_BROWSER_SYNTHETIC=1 ASSESS_BROWSER_BASE=http://127.0.0.1:8769   ASSESS_BROWSER_RECORD_DIR=/tmp/assess-browser-evidence npm run test:browser
```

The helper refuses a nonlocal or non-test-named database and verifies that
every account belongs to the example.invalid fixture. The browser test
launches its own Chrome profile and rejects external-origin requests. It
performs a student text submission, assigned lecturer review and direct
grading/release, Student Affairs verify/lock/export and manual publication,
then student progress, published frozen totals and persistent history. It
produces an actual viewport recording, two screenshots and synthetic reports.
The workflow is intentionally not a test against the live application; each
complete rehearsal requires a new empty disposable schema.
