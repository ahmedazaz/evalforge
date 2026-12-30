"""Command-line interface."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC
from importlib.metadata import version as package_version
from pathlib import Path
from typing import Annotated

import typer
from psycopg.errors import UndefinedTable
from sqlalchemy.exc import OperationalError, ProgrammingError

from evalforge.config import load_settings
from evalforge.errors import EvalForgeError
from evalforge.services.datasets import DatasetService
from evalforge.storage.database import create_database_engine

EXIT_ERROR = 2

app = typer.Typer(
    name="evalforge",
    help="Evaluate AI applications and detect regressions.",
    no_args_is_help=True,
    pretty_exceptions_show_locals=False,  # Local variables may contain secrets.
)
dataset_app = typer.Typer(help="Import and inspect datasets.", no_args_is_help=True)
app.add_typer(dataset_app, name="dataset")


def _print_version(requested: bool) -> None:
    if requested:
        typer.echo(f"evalforge {package_version('evalforge')}")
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


@contextmanager
def _dataset_service() -> Iterator[DatasetService]:
    """Provide the service, and turn expected failures into a message and exit code 2."""
    try:
        engine = create_database_engine(str(load_settings().database_url))
        try:
            yield DatasetService(engine)
        finally:
            engine.dispose()
    except EvalForgeError as error:
        message = str(error)
    except OperationalError as error:
        # Only connection failures have no SQLSTATE; other failures must not be mislabelled.
        if getattr(error.orig, "sqlstate", None) is not None:
            raise
        message = "Cannot use the database. Check that it is running and EVALFORGE_DATABASE_URL."
    except ProgrammingError as error:
        if not isinstance(error.orig, UndefinedTable):
            raise
        message = "The database is not set up. Run: uv run alembic upgrade head"
    else:
        return
    typer.echo(message, err=True)
    raise typer.Exit(EXIT_ERROR)


@dataset_app.command("import")
def import_dataset(
    name: Annotated[str, typer.Argument(help="Dataset name, such as support-questions.")],
    file: Annotated[
        Path, typer.Argument(help="JSONL file.", exists=True, dir_okay=False, readable=True)
    ],
) -> None:
    """Validate a JSONL file and store it as a new version if its content is new."""
    with _dataset_service() as service:
        dataset, created = service.import_jsonl(name, file.read_bytes())
    outcome = "Created" if created else "Unchanged: content already stored as"
    typer.echo(f"{outcome} {dataset.name} version {dataset.version} ({dataset.case_count} cases)")


@dataset_app.command("list")
def list_datasets() -> None:
    """List the latest version of each dataset."""
    with _dataset_service() as service:
        datasets = service.list_latest()
    if not datasets:
        typer.echo("No datasets yet.")
        return
    width = max(len("NAME"), *(len(item.name) for item in datasets))
    typer.echo(f"{'NAME':<{width}}  VERSION  CASES  CREATED (UTC)")
    for item in datasets:
        created = item.created_at.astimezone(UTC).strftime("%Y-%m-%d %H:%M")
        typer.echo(f"{item.name:<{width}}  {item.version:>7}  {item.case_count:>5}  {created}")


@dataset_app.command("show")
def show_dataset(
    name: Annotated[str, typer.Argument(help="Dataset name.")],
    version: Annotated[
        int | None, typer.Option(min=1, help="Version to show. Default: latest.")
    ] = None,
    limit: Annotated[int, typer.Option(min=0, help="Maximum number of cases to print.")] = 5,
) -> None:
    """Show a dataset version and its first cases."""
    with _dataset_service() as service:
        dataset, cases = service.get(name, version)
    typer.echo(f"Name:    {dataset.name}")
    typer.echo(f"Version: {dataset.version}")
    typer.echo(f"Cases:   {dataset.case_count}")
    typer.echo(f"SHA-256: {dataset.content_hash}")
    for case in cases[:limit]:
        typer.echo(case.model_dump_json(exclude_unset=True))
    if len(cases) > limit:
        typer.echo(f"... {len(cases) - limit} more")
