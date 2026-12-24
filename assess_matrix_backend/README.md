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

The copies under `assess_matrix_backend/docs/` are the working set for this
backend project. Repository-level copies under `docs/agile/` are retained for
repository navigation and are synchronized when a phase closes.

## Stack

- Python 3.12 or newer, below 3.15 (`.python-version` selects 3.12 locally)
- Django 5.2.20 LTS
- Django REST Framework 3.18.3
- MySQL support through `mysqlclient` 2.3.2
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

4. Run Django with the local environment:

   ```sh
   uv run --env-file .env python manage.py runserver
   ```

SQLite is the local default. MySQL can be selected with the environment
variables shown in `.env.example`.

## Current boundary

DRF is installed and registered in Django. There are no API routes yet. API
operations, authentication, permissions and error responses will be added only
after the new OpenAPI contract approves them. No application models or legacy
behavior have been ported.

## Dependency lock status

`uv.lock` has been generated. Dependency installation was attempted but could
not download packages because this environment could not resolve
`files.pythonhosted.org` (DNS failure). Run `uv sync` in an environment with
package index access before starting Django. The project accepts Python 3.12
through 3.14; `.python-version` selects the 3.12 minor series instead of
requiring one exact patch release.

