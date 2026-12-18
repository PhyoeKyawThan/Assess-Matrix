# Assess-Matrix backend

Django REST Framework foundation for Assess-Matrix. Configuration is split by
environment under `config/settings/`; development media is stored in `media/`
and private files must be returned through authorized API views.

## Native local development

Start a local MySQL 8.4 server and create a disposable database with a dedicated
local account. Copy `.env.example` to `.env` and configure `DB_HOST`, `DB_PORT`,
`DB_NAME`, `DB_USER`, and `DB_PASSWORD` for that instance. The example port is
3307; use 3306 if your native server listens on the MySQL default.

Set `DEBUG=True` in `.env` for local development. The startup scripts load
`.env.development` when `DEBUG=True` and `.env.production` when `DEBUG=False`.
Keep shared settings in `.env`; place environment-specific values in the
corresponding file. Shell environment variables take precedence over both.

```bash
uv sync --all-groups --locked
uv run python manage.py migrate
uv run python manage.py runserver 127.0.0.1:8000
```

Run the tests on SQLite with `uv run pytest`, or use
`TEST_DATABASE=mysql DJANGO_SETTINGS_MODULE=config.settings.test uv run pytest`
to exercise MySQL. The local test account needs permission to create and remove
the separate Django test database. Use synthetic records for manual tests.

For queued tasks, start native Redis and run
`uv run celery -A config.celery worker --loglevel=INFO` and
`uv run celery -A config.celery beat --loglevel=INFO` in separate terminals.
Actual uploads require a local ClamAV daemon reachable at
`MEDIA_SCANNER_SOCKET`. Provider delivery starts disabled in the example
environment.

For a first local administrator, run `uv run python manage.py createsuperuser`
and enter `ADMIN` as the role.

### Official assessment results

The backend uses locked `xlsxwriter` and `weasyprint` dependencies for official cohort reports. On Debian/Ubuntu, install the Pango runtime and Myanmar-capable fonts if they are missing (`sudo apt install libpango-1.0-0 libpangoft2-1.0-0 fonts-noto-core`). Verify `uv sync --all-groups --locked` and run `uv run python manage.py migrate` to create the publication tables. Student Affairs can prepare, publish and export a selected cohort in the app. Reports contain private academic records and downloads require an active authorized session.
