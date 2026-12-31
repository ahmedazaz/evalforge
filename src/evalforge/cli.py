"""Command-line interface."""

import asyncio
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
from evalforge.datasets.hashing import content_hash
from evalforge.datasets.jsonl import parse_jsonl
from evalforge.errors import EvalForgeError
from evalforge.models import CaseResult, EvaluationRun
from evalforge.run_config import RunConfigError, load_run_config
from evalforge.services.datasets import DatasetService
from evalforge.services.evaluations import run_evaluation
from evalforge.storage.database import create_database_engine

EXIT_ERROR = 2
MAX_LISTED_FAILURES = 10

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
def _expected_errors() -> Iterator[None]:
    """Turn expected failures into a message and exit code 2."""
    try:
        yield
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


@contextmanager
def _dataset_service() -> Iterator[DatasetService]:
    with _expected_errors():
        engine = create_database_engine(str(load_settings().database_url))
        try:
            yield DatasetService(engine)
        finally:
            engine.dispose()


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


@app.command("run")
def run(
    config_file: Annotated[
        Path,
        typer.Option("--config", help="TOML run configuration.", exists=True, dir_okay=False),
    ],
) -> None:
    """Evaluate an application and print a summary."""
    with _expected_errors():
        config = load_run_config(config_file)
        base_dir = config_file.parent
        if config.dataset_file is not None:
            try:
                content = (base_dir / config.dataset_file).read_bytes()
            except OSError as error:
                raise RunConfigError(f"Cannot read dataset_file: {error}") from None
            cases = parse_jsonl(content)
            name, version, dataset_hash = config.dataset_file, None, content_hash(cases)
        else:
            assert config.dataset is not None  # noqa: S101 - guaranteed by RunConfig
            with _dataset_service() as service:
                stored, cases = service.get(config.dataset, config.dataset_version)
            name, version, dataset_hash = stored.name, stored.version, stored.content_hash
        result = asyncio.run(
            run_evaluation(
                config,
                base_dir,
                cases,
                dataset=name,
                dataset_version=version,
                dataset_hash=dataset_hash,
            )
        )
    _print_run(result)
    if result.summary.application_errors == result.summary.case_count:
        typer.echo("The application did not answer any case.", err=True)
        raise typer.Exit(EXIT_ERROR)


def _print_run(result: EvaluationRun) -> None:
    summary = result.summary
    version = f" version {result.dataset_version}" if result.dataset_version else ""
    prompt = f" (prompt {result.prompt_version})" if result.prompt_version else ""
    typer.echo(f"Application: {result.application}{prompt}")
    typer.echo(f"Dataset:     {result.dataset}{version} ({summary.case_count} cases)")
    typer.echo("")
    typer.echo(f"{'METRIC':<14}{'KIND':<15}{'PASSED':>9}{'PASS RATE':>11}{'MEAN':>7}")
    for metric in summary.metrics:
        rate = "-" if metric.pass_rate is None else f"{metric.pass_rate:.1%}"
        mean = "-" if metric.mean is None else f"{metric.mean:.2f}"
        passed = f"{metric.passed}/{metric.scored}"
        typer.echo(f"{metric.metric:<14}{metric.kind:<15}{passed:>9}{rate:>11}{mean:>7}")
    typer.echo("")
    typer.echo(f"Error rate:  {summary.error_rate:.1%} ({summary.application_errors} errors)")
    if summary.latency_p50_ms is not None and summary.latency_p95_ms is not None:
        typer.echo(
            f"Latency:     p50 {summary.latency_p50_ms:.1f} ms, p95 {summary.latency_p95_ms:.1f} ms"
        )
    evaluator_errors = sum(metric.evaluator_errors for metric in summary.metrics)
    if evaluator_errors:
        typer.echo(f"Warning: {evaluator_errors} scores are missing because a metric failed.")

    problems = [
        f"- {item.case_id}: {problem}" for item in result.results if (problem := _problem(item))
    ]
    if problems:
        typer.echo(f"\nCases with problems ({len(problems)}):")
        for line in problems[:MAX_LISTED_FAILURES]:
            typer.echo(line)
        if len(problems) > MAX_LISTED_FAILURES:
            typer.echo(f"... {len(problems) - MAX_LISTED_FAILURES} more")


def _problem(result: CaseResult) -> str:
    if result.error is not None:
        return f"application error: {result.error}"
    return "; ".join(
        f"{score.metric}: {f'metric failed: {score.error}' if score.error else score.reason}"
        for score in result.scores
        if not score.passed
    )
