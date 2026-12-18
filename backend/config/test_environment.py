import os
from pathlib import Path

import pytest

from config.environment import load_environment


@pytest.fixture
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("DEBUG", "DJANGO_SETTINGS_MODULE", "DATABASE_URL", "SHARED_VALUE"):
        monkeypatch.delenv(name, raising=False)


def test_debug_selects_development_file_and_settings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, clean_environment: None
) -> None:
    (tmp_path / ".env").write_text("DEBUG=True\nSHARED_VALUE=base\n", encoding="utf-8")
    (tmp_path / ".env.development").write_text("SHARED_VALUE=development\n", encoding="utf-8")

    assert load_environment(tmp_path) == "development"
    assert os.environ["SHARED_VALUE"] == "development"
    assert os.environ["DJANGO_SETTINGS_MODULE"] == "config.settings.development"


def test_false_debug_selects_production_file_and_settings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, clean_environment: None
) -> None:
    (tmp_path / ".env").write_text("DEBUG=False\n", encoding="utf-8")
    (tmp_path / ".env.production").write_text("SHARED_VALUE=production\n", encoding="utf-8")

    assert load_environment(tmp_path) == "production"
    assert os.environ["DEBUG"] == "False"
    assert os.environ["SHARED_VALUE"] == "production"
    assert os.environ["DJANGO_SETTINGS_MODULE"] == "config.settings.production"


def test_process_environment_overrides_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, clean_environment: None
) -> None:
    (tmp_path / ".env").write_text("DEBUG=True\nDATABASE_URL=file\n", encoding="utf-8")
    (tmp_path / ".env.development").write_text("DATABASE_URL=dev-file\n", encoding="utf-8")
    monkeypatch.setenv("DATABASE_URL", "process")

    load_environment(tmp_path)

    assert os.environ["DATABASE_URL"] == "process"


def test_uv_exported_base_values_allow_specific_file_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, clean_environment: None
) -> None:
    (tmp_path / ".env").write_text("DEBUG=True\nDATABASE_URL=base\n", encoding="utf-8")
    (tmp_path / ".env.development").write_text("DATABASE_URL=dev-file\n", encoding="utf-8")
    monkeypatch.setenv("DATABASE_URL", "base")

    load_environment(tmp_path)

    assert os.environ["DATABASE_URL"] == "dev-file"


def test_explicit_test_settings_skip_environment_selection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, clean_environment: None
) -> None:
    monkeypatch.setenv("DJANGO_SETTINGS_MODULE", "config.settings.test")

    assert load_environment(tmp_path) == "test"
    assert os.environ["DJANGO_SETTINGS_MODULE"] == "config.settings.test"


def test_invalid_debug_value_fails_clearly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, clean_environment: None
) -> None:
    (tmp_path / ".env").write_text("DEBUG=sometimes\n", encoding="utf-8")

    with pytest.raises(RuntimeError, match="DEBUG must be set to true or false"):
        load_environment(tmp_path)
