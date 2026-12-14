# Assess-Matrix backend

Django REST Framework foundation for Assess-Matrix. Configuration is split by
environment under `config/settings/`; development media is stored in `media/`
and private files must be returned through authorized API views.

## Native local testing

Start a local MySQL 8.4 server and create a disposable database with a dedicated
local account. Set `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and
`DB_PASSWORD` in `.env` to match that instance. The example port is 3307.
Use port 3306 if your native server listens on the MySQL default.
The commands below select Python 3.12 explicitly for local testing. The repository
pins Python 3.14.11 by default.

```bash
test -f .env || cp .env.example .env
# Edit .env using your local MySQL settings and a development secret.
uv sync --python 3.12 --all-groups --locked
uv run --python 3.12 --env-file .env python manage.py migrate
uv run --python 3.12 --env-file .env python manage.py runserver 127.0.0.1:8000
```

Run the tests on SQLite with `uv run --python 3.12 pytest`, or use
`TEST_DATABASE=mysql DJANGO_SETTINGS_MODULE=config.settings.test uv run --python 3.12 --env-file .env pytest`
to exercise MySQL. The local test account needs permission to create and remove
the separate Django test database. Use synthetic records for manual tests.

For scheduled and queued tasks, start native Redis and run
`uv run --python 3.12 --env-file .env celery -A config.celery worker --loglevel=INFO` and
`uv run --python 3.12 --env-file .env celery -A config.celery beat --loglevel=INFO` in separate terminals.
Actual uploads require a local ClamAV daemon reachable at `MEDIA_SCANNER_SOCKET`.
Provider delivery starts disabled in the example environment.

For a first local administrator, run
`uv run --python 3.12 --env-file .env python manage.py createsuperuser` and enter `ADMIN`
as the role.
