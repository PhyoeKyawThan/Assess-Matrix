# Academic setup implementation log

Branch `feat/core-excel-global-entry` starts from `v1.0.0` at `af40e5d`. The scope is local Excel import. Google Sheets is deferred. Existing manual entry and the enrollment importer remain available.

| Phase | Scope | Local evidence |
| --- | --- | --- |
| 1 | Workbook structure | Passed. Eight sheets, exact headers read back by Calamine, layout and formula checks passed. Baseline backend suite passed 42 tests. |
| 2 | Cross-sheet links and identity | Passed. Four workbook tests cover global ID collisions, cohort rolls, module assignments, Myanmar names, typed dates and term selection. OpenAPI and Postman agree on 122 operations. |
| 3 | Validation and repeat imports | Passed. Eleven reader and plan tests cover repeat imports, proposed corrections, missing references, roster protection and automatic roster creation. Strict typing and lint passed for this module. |
| 4 | Backend preview, confirmation and audit | Passed. Eighteen tests including DRF contract checks, access control, expiry, stale previews, replay and late rollback. Django system check passed. |
| 5 | Academic Setup screen | Passed. Seven frontend tests, TypeScript, ESLint and the Expo web export passed. The admin route includes preview, confirmation, local template download and recent receipts. |
| 6 | Full year and term transition tests | Passed. Filled the downloadable template, imported both terms with locked Term 1 results, tested corrections, missing rows and 500 students across five shared modules. Local Chromium checked sign-in, download, row errors, term switching, no-op replay, history and Burmese at 390 px. |
| 7 | Integration checks and handoff | Local implementation complete. 67 backend tests passed including 25 workbook tests. Web export, Android JavaScript export, wheel packaging and migration checks passed. See verification limits below. |

## Verification limits

- Ran the backend on SQLite with synthetic records. The local environment lacked MySQL and its development headers. Android was bundled without a physical device test.
- Ruff and Bandit passed on academics. Strict mypy passed on the importer, models and routes. Running the repository-wide commands on a clean export of `af40e5d` reproduced all existing findings. The comparison showed one Ruff import-order finding, 12 mypy errors in four existing files and 11 Bandit warnings about assertions in `config/test_environment.py`.
- The implementation includes no production data migration beyond creating the receipt table. No deployment, pull request, institutional acceptance or Google Sheets integration is part of this work.

See the [operator guide](../academic-workbook.md) for the template, field definitions, confirmation flow and local verification commands.
