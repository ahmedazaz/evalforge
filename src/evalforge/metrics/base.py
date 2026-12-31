"""The contract for metrics."""

from pathlib import Path
from typing import Any, ClassVar, Protocol, Self

from pydantic import BaseModel, ConfigDict

from evalforge.models import MetricKind, MetricScore, TargetResponse, TestCase


class MetricSettings(BaseModel):
    """Base for the settings of a metric. Unknown settings are rejected."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class Metric(Protocol):
    name: ClassVar[str]
    version: ClassVar[str]  # Change it whenever the same input could get a different score.
    kind: ClassVar[MetricKind]

    @classmethod
    def from_settings(cls, settings: dict[str, Any], base_dir: Path) -> Self:
        """Validate the settings. File names are relative to `base_dir`."""
        ...

    def snapshot(self) -> dict[str, Any]:
        """Return every setting that affects the score, including defaults."""
        ...

    def missing_data(self, case: TestCase) -> str | None:
        """Explain what the case lacks for this metric, if anything."""
        ...

    async def score(self, case: TestCase, response: TargetResponse) -> MetricScore: ...


def make_score(metric: Metric, value: float, passed: bool, reason: str = "") -> MetricScore:
    return MetricScore(
        metric=metric.name,
        version=metric.version,
        kind=metric.kind,
        value=value,
        passed=passed,
        reason=reason,
    )


def preview(value: Any, max_length: int = 200) -> str:
    """Show a value in a reason without copying very long text."""
    text = repr(value)
    return text if len(text) <= max_length else f"{text[: max_length - 3]}..."
