"""Run an evaluation from its configuration."""

import os
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

import httpx

from evalforge.engine.runner import evaluate
from evalforge.engine.summary import summarize
from evalforge.errors import EvalForgeError
from evalforge.metrics.base import Metric
from evalforge.models import EvaluationRun, TestCase
from evalforge.run_config import HttpTargetConfig, RunConfig, RunConfigError, build_metrics
from evalforge.targets.base import Target
from evalforge.targets.http import HttpTarget
from evalforge.targets.python import PythonTarget, load_function

_MAX_LISTED_CASES = 10


class UnsuitableDatasetError(EvalForgeError):
    """Some cases lack data that a configured metric needs."""


async def run_evaluation(
    config: RunConfig,
    base_dir: Path,
    cases: Sequence[TestCase],
    *,
    dataset: str,
    dataset_version: int | None,
    dataset_hash: str,
) -> EvaluationRun:
    """Validate everything that can fail early, then evaluate every case."""
    metrics = build_metrics(config, base_dir)
    _check_cases(cases, metrics)
    async with _open_target(config, base_dir) as target:
        started_at = datetime.now(UTC)
        results = await evaluate(
            cases,
            target,
            metrics,
            concurrency=config.engine.concurrency,
            timeout_seconds=config.target.timeout_seconds,
        )
        finished_at = datetime.now(UTC)
    snapshot = config.model_dump(mode="json", exclude={"metrics"})
    snapshot["metrics"] = [
        {"name": metric.name, "version": metric.version, "settings": metric.snapshot()}
        for metric in metrics
    ]
    return EvaluationRun(
        dataset=dataset,
        dataset_version=dataset_version,
        dataset_hash=dataset_hash,
        application=config.application,
        prompt_version=config.prompt_version,
        config=snapshot,
        started_at=started_at,
        finished_at=finished_at,
        results=results,
        summary=summarize(results),
    )


def _check_cases(cases: Sequence[TestCase], metrics: Sequence[Metric]) -> None:
    problems = [
        f"- case '{case.id}': {metric.name} needs {missing}"
        for case in cases
        for metric in metrics
        if (missing := metric.missing_data(case))
    ]
    if problems:
        listed = problems[:_MAX_LISTED_CASES]
        if len(problems) > len(listed):
            listed.append(f"... {len(problems) - len(listed)} more")
        raise UnsuitableDatasetError(
            "The dataset does not fit the configured metrics:\n" + "\n".join(listed)
        )


@asynccontextmanager
async def _open_target(config: RunConfig, base_dir: Path) -> AsyncIterator[Target]:
    target = config.target
    if not isinstance(target, HttpTargetConfig):
        yield PythonTarget(load_function(target.function, base_dir))
        return
    headers = {}
    if target.auth_token_env:
        token = os.environ.get(target.auth_token_env)
        if not token:
            raise RunConfigError(f"Environment variable {target.auth_token_env} is not set.")
        headers["Authorization"] = f"Bearer {token}"
    async with httpx.AsyncClient(headers=headers, timeout=target.timeout_seconds) as client:
        yield HttpTarget(client, str(target.url))
