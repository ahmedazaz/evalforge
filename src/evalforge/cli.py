"""Command-line interface."""

from importlib.metadata import version
from typing import Annotated

import typer

app = typer.Typer(
    name="evalforge",
    help="Evaluate AI applications and detect regressions.",
    no_args_is_help=True,
)


def _print_version(requested: bool) -> None:
    if requested:
        typer.echo(f"evalforge {version('evalforge')}")
        raise typer.Exit


@app.callback()
def main(
    show_version: Annotated[
        bool,
        typer.Option(
            "--version",
            callback=_print_version,
            is_eager=True,
            help="Show the version and exit.",
        ),
    ] = False,
) -> None:
    """Evaluate AI applications and detect regressions."""
