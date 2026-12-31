"""Compare the output with the expected output."""

from pathlib import Path
from typing import Any, ClassVar, Self

from evalforge.metrics.base import MetricSettings, make_score, preview
from evalforge.models import MetricKind, MetricScore, TargetResponse, TestCase


class ExactMatchSettings(MetricSettings):
    ignore_case: bool = False
    strip_whitespace: bool = False


class ExactMatch:
    name: ClassVar[str] = "exact_match"
    version: ClassVar[str] = "1"
    kind: ClassVar[MetricKind] = "deterministic"

    def __init__(self, settings: ExactMatchSettings) -> None:
        self._settings = settings

    @classmethod
    def from_settings(cls, settings: dict[str, Any], base_dir: Path) -> Self:
        return cls(ExactMatchSettings.model_validate(settings))

    def snapshot(self) -> dict[str, Any]:
        return self._settings.model_dump()

    def missing_data(self, case: TestCase) -> str | None:
        return None if case.has_expected_output else "expected_output"

    async def score(self, case: TestCase, response: TargetResponse) -> MetricScore:
        passed = self._comparable(case.expected_output) == self._comparable(response.output)
        reason = (
            ""
            if passed
            else f"expected {preview(case.expected_output)}, got {preview(response.output)}"
        )
        return make_score(self, float(passed), passed, reason)

    def _comparable(self, value: Any) -> Any:
        """Apply the settings to all text, and keep true and 1 different as JSON does."""
        if isinstance(value, bool):
            return ("boolean", value)
        if isinstance(value, str):
            text = value.strip() if self._settings.strip_whitespace else value
            return text.casefold() if self._settings.ignore_case else text
        if isinstance(value, list):
            return [self._comparable(item) for item in value]
        if isinstance(value, dict):
            return {key: self._comparable(item) for key, item in value.items()}
        return value
