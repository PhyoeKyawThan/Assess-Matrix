# Current API mockup

Open [`current-api-mockup.html`](current-api-mockup.html) directly in a browser. The prototype references the repository brand asset at `../../mobile/assets/logo.png` and uses synthetic data only; it does not call the API or persist changes. It previews the implemented Phase04–06 experience and the role scopes that are currently available.

## Screen and API coverage

| Mockup area | Implemented API routes represented | Scope |
|---|---|---|
| Sign-in/session and account menu | `GET /auth/csrf-token`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout` | Shared authentication shell; password recovery is shown as disabled |
| My account and preferences | `GET /me`, `PATCH /me/preferences` | All active roles |
| Accounts | `GET/POST /users`, `GET/PATCH /users/{user_id}`, `POST /users/{user_id}/activate`, `POST /users/{user_id}/deactivate` | Administrator |
| Academic setup | `GET/POST/PATCH` for `/academic-years`, `/terms`, `/programs`, `/program-semesters`, `/modules`, `/curriculum-modules` | Administrator writes; Administrator and Student Affairs reads |
| Term placements | `GET/POST /term-placements`, `GET /term-placements/{placement_id}` | Administrator creates; Administrator and Student Affairs read |
| Teaching | `GET /module-offerings`, `GET /module-offerings/{offering_id}/roster`, `GET/POST /module-offerings/{offering_id}/assignments`, `POST /teaching-assignments/{assignment_id}/end` | Lecturers see assigned offerings and their assignment history; staff views follow contract roles |
| Audit trail | `GET /audit-events` | Administrator and Student Affairs |
| Service readiness | `GET /health/live`, `GET /health/ready` | Shown as service status in the shell |

Term placement correction is intentionally labeled as gated under U06. The import, assessment, submission, marking, publication, analytics and notification operations in OpenAPI are not presented as completed screens because those phases are not implemented yet.
