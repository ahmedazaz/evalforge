"""Calculate the totals of a run."""

from collections.abc import Sequence

from evalforge.models import CaseResult, MetricScore, MetricSummary, RunSummary


def summarize(results: Sequence[CaseResult]) -> RunSummary:
    """Summarize a run of at least one case."""
    latencies = sorted(item.latency_ms for item in results if item.latency_ms is not None)
    errors = sum(item.error is not None for item in results)
    # Every case has one score per metric, in the same order.
    by_metric = zip(*(item.scores for item in results), strict=True)
    return RunSummary(
        case_count=len(results),
        application_errors=errors,
        error_rate=errors / len(results),
        latency_p50_ms=percentile(latencies, 50),
        latency_p95_ms=percentile(latencies, 95),
        metrics=[_summarize_metric(scores) for scores in by_metric],
    )


def percentile(ordered: Sequence[float], percent: int) -> float | None:
    """Nearest-rank percentile: always a value that was really measured."""
    if not ordered:
        return None
    rank = -(-percent * len(ordered) // 100)  # Integer division, rounded up.
    return ordered[rank - 1]


def _summarize_metric(scores: Sequence[MetricScore]) -> MetricSummary:
    values = [score.value for score in scores if score.value is not None]
    passed = sum(score.passed is True for score in scores)
    return MetricSummary(
        metric=scores[0].metric,
        version=scores[0].version,
        kind=scores[0].kind,
        scored=len(values),
        passed=passed,
        evaluator_errors=len(scores) - len(values),
        mean=sum(values) / len(values) if values else None,
        pass_rate=passed / len(values) if values else None,
    )
