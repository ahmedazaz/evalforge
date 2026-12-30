import traceback
from pathlib import Path

import pytest

from evalforge.config import ConfigurationError, load_settings

VARIABLE = "EVALFORGE_DATABASE_URL"


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Keep the developer's own variables and .env file out of these tests."""
    monkeypatch.delenv(VARIABLE, raising=False)
    monkeypatch.chdir(tmp_path)


def test_reads_environment_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VARIABLE, "postgresql://user:pw@db.example:5433/app")

    assert str(load_settings().database_url) == "postgresql://user:pw@db.example:5433/app"


def test_environment_takes_priority_over_env_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / ".env").write_text(f"{VARIABLE}=postgresql://localhost/from_file\n")
    assert load_settings().database_url.path == "/from_file"

    monkeypatch.setenv(VARIABLE, "postgresql://localhost/from_environment")
    assert load_settings().database_url.path == "/from_environment"


def test_missing_value_names_the_variable() -> None:
    with pytest.raises(ConfigurationError, match=f"{VARIABLE}: Field required"):
        load_settings()


def test_invalid_value_is_reported_without_exposing_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VARIABLE, "mysql://user:top-secret@localhost/app")

    with pytest.raises(ConfigurationError, match=VARIABLE) as caught:
        load_settings()

    assert "top-secret" not in "".join(traceback.format_exception(caught.value))
