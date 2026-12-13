# Assess-Matrix backend

Django REST Framework foundation for Assess-Matrix. Configuration is split by
environment under `config/settings/`; development media is stored in `media/`
and private files must be returned through authorized API views.

```bash
cp .env.example .env
uv sync --all-groups
uv run --env-file .env python manage.py migrate
uv run --env-file .env python manage.py runserver 0.0.0.0:8000
```

MySQL 8.4 is the default database. CI exercises migrations and tests on MySQL.
For a first local administrator, run
`uv run --env-file .env python manage.py createsuperuser` and enter `ADMIN`
as the role.
