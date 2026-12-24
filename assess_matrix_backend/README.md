# Assess Matrix backend

Clean-room Django REST Framework project. New backend code, migrations, API
contracts, generated types and tests for the rebuild belong here. The legacy
`backend/` directory is not an implementation source.

## Backend rebuild plans

Use the project-local documents in [`docs/`](docs/) as the planning workspace:

- [Master plan](docs/backend-rebuild-plan.md)
- [Execution backlog](docs/backend-api-rebuild-backlog.md)
- [Requirements and decisions](docs/backend-rebuild-requirements.md)
- [Phase 01 conceptual domain model](docs/backend-rebuild-domain-model.md)
- [Phase 02 logical data model](docs/backend-logical-data-model.md)
- [Phase 03 physical schema proposal](docs/backend-physical-schema.md)

The copies under `assess_matrix_backend/docs/` are the working set for this
backend project. Repository-level copies under `docs/agile/` are retained for
repository navigation and are synchronized when a phase closes.

## Stack

- Python 3.12 or newer, below 3.15 (`.python-version` selects 3.12 locally)
- Django 5.2.20 LTS
- Django REST Framework 3.18.3
- MySQL support through `mysqlclient` 2.3.2
- `.env` loading through `python-dotenv` 1.2.4
- Gunicorn 27.0.1
- `uv` for dependency resolution and environment management

Versions were selected from the official release and compatibility information
linked below. Direct dependencies are pinned in `pyproject.toml`.

## Local setup

1. Install `uv` and Python 3.12. The `.python-version` file selects the 3.12
   interpreter available on the development machine.
2. Copy `.env.example` to `.env` and replace the placeholder secret with a
   locally generated value, for example:

   ```sh
   python3 -c 'import secrets; print(secrets.token_urlsafe(64))'
   ```

3. Install dependencies and create the lockfile:

   ```sh
   uv lock
   uv sync
   ```

4. Django loads `.env` from this directory automatically. Values already set
   in the process environment take precedence. Run Django normally:

   ```sh
   uv run python manage.py runserver
   ```

SQLite is the local default. MySQL can be selected with the environment
variables shown in `.env.example`.

## Current implementation status

Phases 04–07 safe scope is implemented in Django/DRF: health checks; authentication,
account lifecycle, preferences and audit; academic year, term, program, semester,
module and curriculum mapping setup; term placements; and role-scoped offerings,
rosters and teaching assignment history. U06 term-placement corrections remain
disabled behind the documented policy gate. Phase 07 implements the versioned term setup workbook at `/api/v2/academic-imports/template`, row-level preview validation, atomic confirmation and import history under the approved v2.3 contract. Its SQLite and contract checks pass. MySQL migration and transaction verification remain pending because target cleanliness could not be confirmed; this database step needs approval before Phase07 can close. U01–U03 and the term setup role scope are recorded.

The interactive synthetic-data UI preview is in [`mockups/`](mockups/README.md).
It maps the screens and role scopes to the currently implemented API routes; it is
a design artifact and does not call the API.

Run local checks from this directory:

```sh
uv run python manage.py check
DATABASE_ENGINE=django.db.backends.sqlite3 DATABASE_NAME=:memory: uv run python manage.py test core.tests accounts.tests academics.tests
```

## Dependency lock status

`uv.lock` has been generated. The current project environment ran Django
5.2.20 and DRF 3.18.3 successfully. A clean `uv sync` still needs package-index
access because package downloads previously failed with a DNS error. The
project accepts Python 3.12 through 3.14; `.python-version` selects the 3.12
minor series instead of requiring one exact patch release.

