from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from evalforge.cli import app

pytestmark = pytest.mark.integration

EXAMPLES = Path(__file__).parents[2] / "examples"


def run(*arguments: str) -> Result:
    return CliRunner().invoke(app, ["dataset", *arguments])


@pytest.fixture
def configured(database_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EVALFORGE_DATABASE_URL", database_url)


@pytest.mark.usefixtures("configured")
def test_import_list_and_show() -> None:
    file = str(EXAMPLES / "support-questions.jsonl")

    assert run("list").output == "No datasets yet.\n"
    assert run("import", "support", file).output == "Created support version 1 (5 cases)\n"
    assert run("import", "support", file).output == (
        "Unchanged: content already stored as support version 1 (5 cases)\n"
    )
    listing = run("list").output.splitlines()
    assert listing[1].split()[:3] == ["support", "1", "5"]

    shown = run("show", "support", "--limit", "1")
    assert shown.exit_code == 0
    assert '"id":"refund-time"' in shown.output
    assert "refund-used" not in shown.output
    assert "... 4 more" in shown.output


@pytest.mark.usefixtures("configured")
def test_invalid_file_exits_with_code_2_and_lists_problems() -> None:
    result = run("import", "support", str(EXAMPLES / "invalid-dataset.jsonl"))

    assert result.exit_code == 2
    assert "4 problems found" in result.stderr
    assert "line 4: expected: unknown field" in result.stderr


@pytest.mark.usefixtures("configured")
def test_unknown_dataset_exits_with_code_2() -> None:
    assert run("show", "missing").exit_code == 2


def test_missing_tables_explain_how_to_set_up(
    empty_database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("EVALFORGE_DATABASE_URL", empty_database_url)

    result = run("list")

    assert result.exit_code == 2
    assert "alembic upgrade head" in result.stderr


def test_unreachable_database_does_not_expose_the_password(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("EVALFORGE_DATABASE_URL", "postgresql://user:top-secret@127.0.0.1:1/x")

    result = run("list")

    assert result.exit_code == 2
    assert "Cannot use the database" in result.stderr
    assert "top-secret" not in result.output


@pytest.mark.usefixtures("configured")
def test_run_uses_a_stored_dataset(tmp_path: Path) -> None:
    example = EXAMPLES / "support-bot"
    run("import", "questions", str(example / "questions.jsonl"))
    config = (example / "good.toml").read_text()
    config = config.replace('dataset_file = "questions.jsonl"', 'dataset = "questions"')
    (tmp_path / "run.toml").write_text(config)
    (tmp_path / "support_bot.py").write_text((example / "support_bot.py").read_text())

    result = CliRunner().invoke(app, ["run", "--config", str(tmp_path / "run.toml")])

    assert result.exit_code == 0
    assert "questions version 1 (5 cases)" in result.output
