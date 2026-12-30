from importlib.metadata import version

from typer.testing import CliRunner

from evalforge.cli import app


def test_version_option_prints_installed_version() -> None:
    result = CliRunner().invoke(app, ["--version"])

    assert result.exit_code == 0
    assert result.output.strip() == f"evalforge {version('evalforge')}"


def test_unknown_option_exits_with_code_2() -> None:
    assert CliRunner().invoke(app, ["--unknown"]).exit_code == 2
