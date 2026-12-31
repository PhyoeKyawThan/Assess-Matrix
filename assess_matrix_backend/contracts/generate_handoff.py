"""Generate the route/role inventory and physical dictionary without opening a database."""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.test_settings"
os.environ["PYTHON_DOTENV_DISABLED"] = "1"

GATES = {
    "/term-placements/{placement_id}/corrections": "U06 · 409",
    "/auth/password-reset-requests": "U07 · 503",
    "/auth/password-reset-confirmations": "U07 · 503",
    "/submission-versions/{version_id}/attachments": "U07 · 503",
    "/attachments/{attachment_id}/download": "U07 · 503",
}


def main():
    import django
    from django.apps import apps
    from django.urls import resolve

    django.setup()
    document = json.loads((ROOT / "contracts/openapi.json").read_text())
    matrix = ["# API v2.13 route and role inventory", "",
              "Generated with `contracts/generate_handoff.py`. Paths are relative to `/api/v2`. "
              "A registered handler still enforces object scope, password changes and state checks. "
              "See the [handoff](backend-release-handoff.md) for restrictions.", "",
              "| Method | Path | Allowed roles | Handler | Availability |",
              "| --- | --- | --- | --- | --- |"]
    for path, operations in document["paths"].items():
        view = resolve("/api/v2" + re.sub(r"{[^}]+}", "1", path)).func
        actual = set(view.cls.http_method_names) - {"head", "options"}
        if actual != set(operations):
            raise ValueError(f"Method mismatch at {path}")
        for method, operation in operations.items():
            roles = ", ".join(operation["x-allowed-roles"]) or "public"
            matrix.append(f"| {method.upper()} | `{path}` | {roles} | `{view.cls.__module__}.{view.cls.__name__}` | "
                          f"{GATES.get(path, 'Registered')} |")
    (ROOT / "docs/backend-route-matrix.md").write_text("\n".join(matrix) + "\n")
    dictionary = ["# Implemented application tables", "",
                  "Generated from Django models. Only rebuild-owned tables appear here. "
                  "Types are Django field types. Each migration specifies its indexes, defaults and checks. "
                  "The database adapter selects the exact SQL types.", ""]
    models = [m for m in apps.get_models(include_auto_created=True) if m._meta.db_table.startswith("am_")]
    for model in sorted(models, key=lambda m: m._meta.db_table):
        meta = model._meta
        dictionary.extend([f"## `{meta.db_table}`", "", "| Column | Field | Constraints | Reference |",
                           "| --- | --- | --- | --- |"])
        for field in meta.local_fields:
            target = field.target_field if field.is_relation else field
            kind = target.get_internal_type()
            if kind == "DecimalField":
                kind += f"({target.max_digits},{target.decimal_places})"
            elif target.max_length:
                kind += f"({target.max_length})"
            keys = ["NULL" if field.null else "NOT NULL"]
            if field.primary_key:
                keys.append("PK")
            elif field.unique:
                keys.append("UNIQUE")
            ref = f"`{target.model._meta.db_table}.{target.column}`" if field.is_relation else ""
            dictionary.append(f"| `{field.column}` | {kind} | {', '.join(keys)} | {ref} |")
        dictionary.append("")
        for constraint in meta.constraints:
            fields = getattr(constraint, "fields", ())
            if fields:
                cols = ", ".join(meta.get_field(name).column for name in fields)
                dictionary.extend([f"Unique together `({cols})`", ""])
    (ROOT / "docs/backend-implemented-tables.md").write_text("\n".join(dictionary).rstrip() + "\n")
    print(f"Verified {sum(map(len, document['paths'].values()))} operations, {len(GATES)} gated routes, {len(models)} tables.")


if __name__ == "__main__":
    main()
