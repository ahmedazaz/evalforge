"""`evalforge run`, from the configuration file to the printed summary."""

import threading
from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from evalforge.cli import app
from evalforge.targets.python import load_function

EXAMPLE = Path(__file__).parents[2] / "examples" / "support-bot"
VALID = """
dataset_file = "data.jsonl"
application = "demo"
[target]
type = "python"
function = "demo_app_for_run_test:answer"
[[metrics]]
name = "exact_match"
"""


def run(config: Path) -> Result:
    return CliRunner().invoke(app, ["run", "--config", str(config)])


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """A project whose application records every call in a file."""
    (tmp_path / "data.jsonl").write_text('{"id": "a", "input": "x", "expected_output": "x"}')
    (tmp_path / "demo_app_for_run_test.py").write_text(
        "from pathlib import Path\n"
        "def answer(request):\n"
        "    Path(__file__).with_name('called').touch()\n"
        "    return {'output': request['input']}\n"
    )
    return tmp_path


def run_text(project: Path, text: str) -> Result:
    (project / "run.toml").write_text(text)
    return run(project / "run.toml")


def test_good_and_degraded_versions_get_different_scores() -> None:
    good = run(EXAMPLE / "good.toml")
    degraded = run(EXAMPLE / "degraded.toml")

    assert (good.exit_code, degraded.exit_code) == (0, 0)
    assert good.output.count("5/5     100.0%") == 2
    assert "Cases with problems" not in good.output
    assert degraded.output.count("3/5      60.0%") == 2
    assert "Error rate:  20.0% (1 errors)" in degraded.output
    assert "- refund-time: exact_match: expected 'Refunds take 5 days.'" in degraded.output
    assert "- opening-hours: application error: RuntimeError" in degraded.output


def test_http_application_is_evaluated_over_a_real_connection(tmp_path: Path) -> None:
    create_server = load_function("support_bot:create_server", EXAMPLE)
    server = create_server(0)  # type: ignore[arg-type]
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
    thread.start()
    try:
        text = (EXAMPLE / "http.toml").read_text().replace(":9000", f":{server.server_port}")
        (tmp_path / "http.toml").write_text(text)
        (tmp_path / "questions.jsonl").write_bytes((EXAMPLE / "questions.jsonl").read_bytes())
        result = run(tmp_path / "http.toml")
    finally:
        server.shutdown()
        server.server_close()
        thread.join()

    assert result.exit_code == 0
    assert result.output.count("5/5     100.0%") == 2


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ('"exact_match"', '"exact"', "name must be one of: exact_match, json_schema, keyword"),
        ('"exact_match"', '"exact_match"\ncase = 1', "exact_match.case: Extra inputs"),
        ('"exact_match"', '"exact_match"\n[[metrics]]\nname = "exact_match"', "already configured"),
        ('"exact_match"', '"json_schema"\nschema_file = "no.json"', "cannot read schema_file"),
        ('"exact_match"', '"keyword"', "case 'a': keyword needs keywords"),
        ('"data.jsonl"', '"no.jsonl"', "Cannot read dataset_file"),
        ('"data.jsonl"', '"data.jsonl"\ndataset = "x"', "set either dataset or dataset_file"),
        ('"data.jsonl"', '"data.jsonl"\ndataset_version = 1', "dataset_version needs dataset"),
        ('"demo"', '"demo"\nthresholds = 1', "thresholds: Extra inputs"),
        ("[target]", "[engine]\nconcurrency = 0\n[target]", "engine.concurrency"),
        ("[target]", "[target", "Cannot read"),
        ('"python"', '"other"', "target"),
    ],
)
def test_invalid_configuration_is_rejected_before_any_case_runs(
    project: Path, old: str, new: str, message: str
) -> None:
    assert VALID.count(old) == 1

    result = run_text(project, VALID.replace(old, new))

    assert result.exit_code == 2
    assert message in result.stderr
    assert not (project / "called").exists()


def test_valid_configuration_calls_the_application(project: Path) -> None:
    assert run_text(project, VALID).exit_code == 0
    assert (project / "called").exists()


def http_config(target: str) -> str:
    return VALID.replace(
        'type = "python"\nfunction = "demo_app_for_run_test:answer"', f'type = "http"\n{target}'
    )


def test_secrets_are_kept_out_of_the_configuration(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    result = run_text(project, http_config('url = "http://user:top-secret@localhost/"'))
    assert result.exit_code == 2
    assert "use auth_token_env" in result.stderr
    assert "top-secret" not in result.output

    monkeypatch.delenv("DEMO_TOKEN", raising=False)
    config = http_config('url = "http://localhost/"\nauth_token_env = "DEMO_TOKEN"')
    assert "DEMO_TOKEN is not set" in run_text(project, config).stderr


def test_unreachable_application_exits_with_code_2(project: Path) -> None:
    result = run_text(project, http_config('url = "http://127.0.0.1:1/"'))

    assert result.exit_code == 2
    assert "Error rate:  100.0%" in result.stdout
    assert "did not answer any case" in result.stderr
