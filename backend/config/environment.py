"""Load shared and environment-specific variables before Django initializes."""

import os
from pathlib import Path


def _read_env_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        if entry.startswith("export "):
            entry = entry[7:].lstrip()
        if "=" not in entry:
            continue
        name, value = entry.split("=", 1)
        name = name.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if name:
            values[name] = value
    return values


def _as_bool(value: str) -> bool:
    normalized = value.strip().lower()
    if normalized in {"true", "1", "yes", "on"}:
        return True
    if normalized in {"false", "0", "no", "off"}:
        return False
    raise RuntimeError("DEBUG must be set to true or false.")


def load_environment(project_root: Path | None = None) -> str:
    """Load .env and the selected .env.development or .env.production file."""
    root = project_root or Path(__file__).resolve().parents[1]
    base = _read_env_file(root / ".env")
    original = dict(os.environ)

    explicit_settings = original.get("DJANGO_SETTINGS_MODULE")
    if explicit_settings and explicit_settings.endswith(".test"):
        return "test"

    debug_value = original.get("DEBUG") or base.get("DEBUG")
    if debug_value is None:
        legacy_settings = explicit_settings or base.get("DJANGO_SETTINGS_MODULE", "")
        debug_value = "false" if legacy_settings.endswith(".production") else "true"
    debug = _as_bool(debug_value)
    environment = "development" if debug else "production"
    specific = _read_env_file(root / f".env.{environment}")

    resolved = {**base, **specific}
    for name, value in original.items():
        # `uv run --env-file .env` exports base values into the process. Let
        # the more specific file override those values while preserving actual
        # shell or service environment overrides.
        if name in base and value == base[name] and name in specific:
            continue
        resolved[name] = value

    resolved["DEBUG"] = "True" if debug else "False"
    if not explicit_settings or explicit_settings == base.get("DJANGO_SETTINGS_MODULE"):
        resolved["DJANGO_SETTINGS_MODULE"] = (
            "config.settings.development" if debug else "config.settings.production"
        )
    os.environ.update(resolved)
    return environment
