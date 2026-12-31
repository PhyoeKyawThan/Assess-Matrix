"""Serve a separate, synthetic-only browser acceptance fixture on loopback.

Never point this helper at a current/legacy/production database.
"""
from __future__ import annotations

import argparse
import os
import secrets
import sys
from mimetypes import guess_type
from pathlib import Path
from wsgiref.simple_server import make_server


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--web-root", required=True, type=Path)
    parser.add_argument("--port", type=int, default=8769)
    parser.add_argument("--seed", action="store_true", help="Migrate and seed an EMPTY disposable schema")
    args = parser.parse_args()
    # Disable dotenv before importing Django, so a real .env can never be used.
    os.environ["PYTHON_DOTENV_DISABLED"] = "1"
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
    os.environ["DJANGO_DEBUG"] = "1"
    os.environ["DJANGO_ALLOWED_HOSTS"] = "127.0.0.1,localhost,testserver"
    os.environ["DJANGO_CSRF_TRUSTED_ORIGINS"] = f"http://127.0.0.1:{args.port}"
    os.environ["DJANGO_SECRET_KEY"] = secrets.token_urlsafe(48)
    os.environ["CELERY_BROKER_URL"] = "memory://"
    name, host = os.environ.get("DATABASE_NAME", ""), os.environ.get("DATABASE_HOST", "")
    if (os.environ.get("DATABASE_ENGINE") != "django.db.backends.mysql"
            or not name.startswith("assess_ui_") or not (host.startswith("/") or host in {"127.0.0.1", "localhost"})):
        raise SystemExit("Explicitly select a fresh local MySQL schema named assess_ui_*; no real database permitted.")
    root = args.web_root.resolve()
    if not (root / "sign-in.html").is_file():
        raise SystemExit("Pass the freshly exported Expo static web directory.")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import django
    django.setup()
    from django.core.management import call_command
    from django.db import connection

    from accounts.models import UserAccount
    from config.wsgi import application

    if args.seed:
        if connection.introspection.table_names():
            raise SystemExit("--seed requires a completely empty disposable schema.")
        call_command("migrate", interactive=False)
        from results.tests import Review
        Review().setUp()
    if (UserAccount.objects.count() != 6
            or UserAccount.objects.filter(email__endswith="@example.invalid").count() != 6):
        raise SystemExit("Refusing to serve a database other than the six-account synthetic fixture.")

    def app(env, start_response):
        request_path = env.get("PATH_INFO", "/")
        if request_path.startswith("/api/"):
            return application(env, start_response)
        p = (root / request_path.lstrip("/")).resolve()
        if p.is_relative_to(root):
            candidates = [p, Path(str(p) + ".html"), p / "index.html"]
            if any(request_path.startswith("/" + role + "/") for role in ["admin", "lecturer", "student", "student-affairs"]):
                candidates.append(root / request_path.split("/")[1] / "[section].html")
            selected = next((f for f in candidates if f.is_file()), None)
            if selected:
                start_response("200 OK", [("Content-Type", guess_type(str(selected))[0] or "application/octet-stream"),
                                          ("Cache-Control", "no-cache")])
                return [selected.read_bytes()]
        start_response("404 Not Found", [("Content-Type", "text/plain")])
        return [b"Not found"]

    print(f"Synthetic browser acceptance: http://127.0.0.1:{args.port}", flush=True)
    make_server("127.0.0.1", args.port, app).serve_forever()


if __name__ == "__main__":
    main()
