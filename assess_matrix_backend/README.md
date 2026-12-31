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

Phases 00–14 are implemented and locally verified for the approved ungated
scope. The v2.13 contract comprises 137 operations, including versioned
workbooks and roster reconciliation, shared assessment planning, direct marks,
versioned submissions, explicit feedback release, reviewed and locked results,
manual publication, PDF/XLSX, analytics, and private notifications. The Expo
client exercises the main four-role lifecycle through Chrome. Original
academic records are not migrated automatically. U05/U06/U07 policy-dependent
grading, corrections, files/recovery and external delivery remain gated.

See [release handoff](docs/backend-release-handoff.md) for exact evidence and
remaining device, institution and deployment acceptance. Check the [mobile
README](../mobile/README.md) for the independent synthetic Chrome test and
recording harness.

Run local checks from this directory:

```sh
uv run python manage.py check
uv run pytest -q
uv run python contracts/validate_contract.py
```

## Dependency lock status

`uv.lock` has been generated. The current project environment ran Django
5.2.20 and DRF 3.18.3 successfully. Use `uv sync --locked --all-groups` for a reproducible local environment; the isolated Docker build and regression checks have been verified. The
project accepts Python 3.12 through 3.14; `.python-version` selects the 3.12
minor series instead of requiring one exact patch release.

## Isolated Compose stack

From the repository root use `compose.rebuild.yml` (not `compose.production.yml`).
It uses fresh project-scoped MySQL/Redis volumes, a one-shot migration job,
private non-root/read-only API/worker/scheduler containers, and an Expo/Nginx TLS
frontend. Only the web proxy exposes ports. Private media/file requests remain
blocked. Do not point this stack to the current academic or legacy database.

Supply a separate private environment file **outside the Git checkout**, for
example these variable names with real values supplied securely:

```dotenv
REBUILD_DOMAIN=localhost
REBUILD_ORIGIN=https://localhost:8443
REBUILD_TLS_DIR=/private/path/to/certificate-directory
REBUILD_DJANGO_SECRET_KEY=replace-with-fresh-generated-secret
REBUILD_DB_PASSWORD=replace-with-fresh-application-password
REBUILD_DB_ROOT_PASSWORD=replace-with-different-root-password
REBUILD_BIND_ADDRESS=127.0.0.1
REBUILD_HTTP_PORT=8089
REBUILD_HTTPS_PORT=8443
```

The cert directory must contain `fullchain.pem` and `privkey.pem`. Use a
trusted certificate for production, never bypass certificate warnings.
The exact HTTPS origin must match the browser URL. With the private backend
network, the configured reverse proxy overwrites the forwarded scheme;
Django trusts that header only with the explicit deployment setting. The
default host binding is loopback-only. Local smoke with fresh credentials:

```sh
docker compose -p assess-rebuild-smoke --env-file /private/path/to/rebuild.env   -f compose.rebuild.yml config --quiet
docker compose -p assess-rebuild-smoke --env-file /private/path/to/rebuild.env   -f compose.rebuild.yml up --build -d
```

Check HTTPS liveness/readiness, sign-in/CSRF, role-based routes and worker
health before any separately approved institutional deployment. Keep DB
backups, protected certificates and rollback plan separate from Git. A prior
development dotenv example contained a password-like literal; replace any
matching local credential if it was used and do not reuse it for deployment.
