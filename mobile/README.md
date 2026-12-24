# Assess-Matrix mobile and web client

Expo SDK 58 client for Android and responsive web. Role-gated route shells live
under `src/app`; current v2 API screens and the shared API client live under
`src/features/current-api`.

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

The app currently includes implemented API surfaces only: account sign-in and
password change, account administration, academic catalog and its term setup
Excel template/import workflow, term placements, teaching offerings and
rosters, import history, audit events, and account profile. Student access is limited to the account APIs until the
backend publishes student-facing endpoints. Assessment, marks, results, and
analytics routes are intentionally absent because those backend slices are not
implemented yet.
