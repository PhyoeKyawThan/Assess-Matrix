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
