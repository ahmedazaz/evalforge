"""Run test cases against an application and score the responses."""

import asyncio
from collections.abc import Sequence
from time import perf_counter

from evalforge.json_values import describe_error
from evalforge.metrics.base import Metric
from evalforge.models import CaseResult, MetricScore, TargetRequest, TargetResponse, TestCase
from evalforge.targets.base import Target, TargetError


async def evaluate(
    cases: Sequence[TestCase],
    target: Target,
    metrics: Sequence[Metric],
    *,
    concurrency: int,
    timeout_seconds: float,
) -> list[CaseResult]:
    """Return one result per case, in the order of `cases`."""
    slots = asyncio.Semaphore(concurrency)

    async def evaluate_case(case: TestCase) -> CaseResult:
        async with slots:
            started = perf_counter()
            try:
                async with asyncio.timeout(timeout_seconds):
                    response = await target.invoke(TargetRequest(case_id=case.id, input=case.input))
            except TimeoutError:
                return _failed_case(case, metrics, f"timed out after {timeout_seconds:g} seconds")
            except TargetError as error:
                return _failed_case(case, metrics, str(error))
            latency_ms = (perf_counter() - started) * 1000
            scores = [await _score(metric, case, response) for metric in metrics]
        return CaseResult(case_id=case.id, response=response, latency_ms=latency_ms, scores=scores)

    async with asyncio.TaskGroup() as group:
        tasks = [group.create_task(evaluate_case(case)) for case in cases]
    return [task.result() for task in tasks]


async def _score(metric: Metric, case: TestCase, response: TargetResponse) -> MetricScore:
    try:
        return await metric.score(case, response)
    except Exception as error:
        # A broken evaluator says nothing about the application, so there is no score.
        return MetricScore(
            metric=metric.name,
            version=metric.version,
            kind=metric.kind,
            error=describe_error(error),
        )


def _failed_case(case: TestCase, metrics: Sequence[Metric], error: str) -> CaseResult:
    """An application that gives no answer fails every metric (ADR-010)."""
    scores = [
        MetricScore(
            metric=metric.name,
            version=metric.version,
            kind=metric.kind,
            value=0.0,
            passed=False,
            reason="application error",
        )
        for metric in metrics
    ]
    return CaseResult(case_id=case.id, error=error, scores=scores)
