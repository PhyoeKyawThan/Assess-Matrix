# Semester-only academic workflow

> Superseded on 2026-12-18: UCSH confirmed that module program classification is unnecessary. The current module catalog uses only code, name, and semester; student program identity remains on placements. Roster matching is semester-only. See [API 0.31.0](../api.md).

Simplify academic setup to match the university’s source data and the agreed direct module catalog. Remove curriculum versioning and legacy workflow where it no longer serves that model; plan the changes so they can be checked against the empty local database without treating it as permission to discard shared or production data.

## In scope

- Use modules classified by program and semester as the academic catalog. CST applies to semesters 1–2; CS or CT applies from semester 3 onward.
- Place students in a program, academic period, and semester. Student Affairs or an administrator decides each placement; progression remains configurable and never automatic.
- Identify and retire curriculum version, curriculum semester, and module-mapping workflows that duplicate the direct catalog.
- Update API contracts, generated client types, navigation, tests, and handover documentation together.

## Agreed direction

- Retain academic years and periods/calendar, the direct module catalog, semester placements and history, teaching offerings, and yearly lecturer assignments.
- Replace curriculum-stage lookups in those retained workflows with the program and semester already stored on modules and placements.
- When staff places a student, enroll them in all modules matching the chosen program and semester for that academic period.
- When a module is added, update matching student rosters in the current academic period as well as later placements. Do not rewrite closed historical periods.
- Identify the current period by its configured start and end timestamps in Asia/Yangon time.
- Keep progression decisions under staff control; a next semester being available does not automatically move a student.
- Use one roster per academic period, program, and semester. Do not create named sections or split lecturer access and reports by classroom cohort.
- Offer only semesters present in the direct module catalog as placement choices; staff still confirms each student's placement.
- Remove curriculum versions, curriculum stages, module mappings, their APIs, and their database fields/tables. Keep Program identities and the direct Module catalog.
- Retain migration history and add forward migrations for the schema change rather than rewriting already-applied migrations.

## Current dependencies

- Curriculum stages currently key sections and remain an optional legacy field on placements. Progression, roster setup, lecturer filters, and reports contain stage-aware paths that must be removed or rewritten.
- Academic periods and yearly lecturer assignments can stand without curriculum versions. Module offerings already support sectionless delivery, which fits the one-roster-per-semester decision.
- Program identity (CS, CT, CST) is still needed by modules and enrollment history even when curriculum versions and stage mappings are removed.
- The direct catalog contains enough information to identify the modules for a program and semester. Placement will enroll students in all matching modules for that academic period.
- Mid-period catalog changes must synchronize only the current academic period; historical placements and released results remain unchanged.
- Academic periods have start and end timestamps. The current period is the one whose range contains the current Asia/Yangon time.
- If more than one configured period contains the current time, roster synchronization must stop with a clear conflict rather than changing multiple periods.
- The empty local database helps local verification. It does not remove committed migration history or establish that shared data can be dropped.
- The canonical OpenAPI spec, Postman collection, generated TypeScript types, mobile routes, and project docs still describe curriculum setup and need coordinated updates.

## Success checks

- Admins can manage the academic year/calendar, program-and-semester module catalog, and yearly lecturer assignments without a curriculum editor or section setup.
- Student Affairs can place a student in a catalog-available semester and the student receives all matching module enrollments for that period.
- Adding a module updates matching rosters in the current period while preserving closed-period history and published results.
- Lecturer access, class analytics, reports, and student history continue to work with one roster per semester and no curriculum-stage references.
- OpenAPI, Postman, generated TypeScript types, translations, docs, migrations, and tests describe the same flow; local checks pass against the empty development database.

## Implementation sequence

1. **Update the contract first.** Remove curriculum editor, version, stage, mapping, and section operations. Keep the direct module catalog, academic calendar, student placement/history, module offerings, and yearly lecturer assignments. Require program and semester for placements and document that semesters available in the module catalog drive placement choices.
2. **Decouple the backend model.** Keep Program and Module catalog identities. Remove curriculum versions, stages, mappings, sections, and their foreign keys or compatibility branches through new forward migrations. Preserve old migration files. Keep academic periods and use the date range in Asia/Yangon to find the current period; stop roster sync if calendar ranges make that period ambiguous.
3. **Implement roster synchronization.** Placement creates offerings and roster entries for every matching module in its period. Creating a module also creates its offering in the current period and enrolls all matching existing placements. Keep writes transactional and idempotent; do not change closed periods or released results. Yearly lecturer assignments continue to populate offerings.
4. **Simplify the app and documentation.** Remove curriculum and section navigation and screens. Keep the direct module form for Admin and Student Affairs, the academic calendar, semester placement/history, and yearly lecturer assignments. Regenerate API types and update both language files, Postman, product/architecture/roadmap/handover docs.
5. **Verify locally.** Apply migrations to the empty local database. Run backend and contract tests, mobile type checks/lint/tests, and a local end-to-end check covering module creation, placement, mid-period roster update, lecturer access, and unchanged historical results. Resolve failures before considering the change ready.

## Open questions

- None about the agreed product behavior or implementation order.

## Implementation status — December 18, 2026

- [x] Contract-first removal of curriculum and section operations; OpenAPI 0.30.0, Postman, generated TS types, and DRF response checks updated.
- [x] Direct program-semester catalog, one placement per student per period, all-matching-module roster creation, current-period module synchronization, and overlap conflict handling implemented.
- [x] Forward migrations backfill old classifications and placements, remove curriculum and section tables, collapse empty duplicate offerings, and stop when existing records need reconciliation.
- [x] Curriculum and section screens/routes removed; calendar, modules, placements, history, reports, and yearly lecturer filters use semester-only fields.
- [x] Documentation and English/Myanmar translations updated.
- [x] Local checks: 30 backend tests, Django checks, Ruff, migration consistency, OpenAPI validation, mobile typecheck/lint, 10 Vitest tests, and Expo web export passed.
- [ ] Apply the forward migrations to the user's local MySQL database. The local MySQL service could not be reached during this run (`Can't create TCP/IP socket`); the migration chain did apply in the isolated SQLite test database.
- [ ] User's manual end-to-end acceptance after local MySQL is available.
