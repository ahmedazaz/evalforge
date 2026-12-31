import asyncio
import threading
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from evalforge.engine.runner import evaluate
from evalforge.engine.summary import percentile, summarize
from evalforge.metrics.base import Metric
from evalforge.metrics.exact_match import ExactMatch
from evalforge.models import (
    CaseResult,
    MetricScore,
    TargetRequest,
    TargetResponse,
    TestCase,
)
from evalforge.targets.base import Target, TargetError
from evalforge.targets.python import PythonTarget

EXACT = ExactMatch.from_settings({}, Path())


def cases(count: int) -> list[TestCase]:
    return [TestCase(id=str(n), input=str(n), expected_output=str(n)) for n in range(count)]


def run(
    test_cases: Sequence[TestCase],
    target: Target,
    metrics: Sequence[Metric] = (EXACT,),
    concurrency: int = 4,
    timeout: float = 5,
) -> list[CaseResult]:
    return asyncio.run(
        evaluate(test_cases, target, metrics, concurrency=concurrency, timeout_seconds=timeout)
    )


class Echo:
    """Answers later cases first and tracks how many run together."""

    def __init__(self) -> None:
        self.active = 0
        self.most_active = 0

    async def invoke(self, request: TargetRequest) -> TargetResponse:
        self.active += 1
        self.most_active = max(self.most_active, self.active)
        await asyncio.sleep(0.02 if request.case_id == "0" else 0.001)
        self.active -= 1
        if request.case_id == "3":
            raise TargetError("boom")
        return TargetResponse(output=request.input)


def test_order_is_stable_and_one_failure_does_not_stop_the_run() -> None:
    results = run(cases(6), Echo())

    assert [item.case_id for item in results] == ["0", "1", "2", "3", "4", "5"]
    assert [item.error for item in results] == [None, None, None, "boom", None, None]
    assert [item.scores[0].passed for item in results] == [True, True, True, False, True, True]
    assert results[3].scores[0].value == 0.0
    assert results[3].response is None
    assert results[3].latency_ms is None
    assert results[0].latency_ms is not None
    assert results[0].latency_ms >= 19


@pytest.mark.parametrize("limit", [1, 3])
def test_concurrency_is_limited(limit: int) -> None:
    target = Echo()

    run(cases(12), target, concurrency=limit)

    assert target.most_active == limit


def test_function_that_never_returns_times_out_without_blocking_others() -> None:
    release = threading.Event()
    threads: list[threading.Thread] = []

    def answer(request: dict[str, Any]) -> dict[str, Any]:
        threads.append(threading.current_thread())
        if request["case_id"] == "0":
            release.wait()
        return {"output": request["input"]}

    started = time.perf_counter()
    results = run(cases(3), PythonTarget(answer), concurrency=1, timeout=0.05)
    duration = time.perf_counter() - started
    release.set()

    assert duration < 2
    assert all(thread.daemon for thread in threads)  # Otherwise it would block exit.
    assert [item.error for item in results] == ["timed out after 0.05 seconds", None, None]


class BrokenMetric(ExactMatch):
    async def score(self, case: TestCase, response: TargetResponse) -> MetricScore:
        raise RuntimeError("judge unavailable")


def test_evaluator_error_is_not_counted_as_an_application_failure() -> None:
    results = run(cases(2), Echo(), metrics=[BrokenMetric.from_settings({}, Path())])
    summary = summarize(results)

    assert results[0].scores[0].error == "RuntimeError: judge unavailable"
    assert summary.application_errors == 0
    assert summary.metrics[0].evaluator_errors == 2
    assert summary.metrics[0].scored == 0
    assert summary.metrics[0].pass_rate is None


def test_summary_matches_hand_calculated_values() -> None:
    def result(
        name: str, latency: float | None, value: float | None, passed: bool | None
    ) -> CaseResult:
        answered = latency is not None
        return CaseResult(
            case_id=name,
            response=TargetResponse(output="x") if answered else None,
            latency_ms=latency,
            error=None if answered else "boom",
            scores=[
                MetricScore(
                    metric="m",
                    version="1",
                    kind="deterministic",
                    value=value,
                    passed=passed,
                    error="broken" if value is None else None,
                )
            ],
        )

    summary = summarize(
        [
            result("a", 30, 1.0, True),
            result("b", 10, 0.5, False),
            result("c", None, 0.0, False),
            result("d", 20, None, None),
        ]
    )

    assert summary.case_count == 4
    assert summary.application_errors == 1
    assert summary.error_rate == 0.25
    assert (summary.latency_p50_ms, summary.latency_p95_ms) == (20, 30)
    [metric] = summary.metrics
    assert (metric.scored, metric.passed, metric.evaluator_errors) == (3, 1, 1)
    assert metric.mean == pytest.approx(0.5)
    assert metric.pass_rate == pytest.approx(1 / 3)


@pytest.mark.parametrize(
    ("count", "percent", "expected"),
    [(1, 95, 1), (4, 50, 2), (5, 50, 3), (20, 95, 19), (21, 95, 20), (100, 95, 95)],
)
def test_percentile_uses_the_nearest_rank(count: int, percent: int, expected: float) -> None:
    assert percentile([float(n) for n in range(1, count + 1)], percent) == expected


def test_percentile_of_nothing_is_none() -> None:
    assert percentile([], 95) is None
