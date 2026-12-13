# API contract baseline (inventory, not yet executable OpenAPI)
Base /api/v1/; UUID, snake_case, UTC ISO timestamps, Asia/Yangon display, decimal strings, JSON/multipart, page size 20 max 100. Error {code,detail,fields,request_id}; 400 validation, 401 unauthenticated, 403 denied, 404 hidden/missing, 409 state conflict, 413 size, 415 type, 429 rate, 503 unavailable. Explicit transition actions, atomic bulk operations, idempotency for retries and concurrency control. Native bearer vs browser cookie/CSRF documented separately.
Resource inventory (relative paths; CRUD only where lifecycle permits):
- auth/login, refresh, logout, password-reset, password-reset/confirm; me; users.
- academic-years, academic-periods, programs, curricula, curriculum-semesters, modules, sections.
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
All other operations remain feature gates.
