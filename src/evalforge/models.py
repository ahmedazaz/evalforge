"""Data types shared by all modules."""

from datetime import datetime
from typing import Annotated, Any, ClassVar, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, JsonValue


def _require_string_or_object(value: Any) -> Any:
    # Checked first so that a wrong type gives one clear error, not one per union member.
    if not isinstance(value, str | dict):
        raise ValueError("must be a string or an object")
    return value


MAX_ID_LENGTH = 200  # PostgreSQL cannot index very long text.


class TestCase(BaseModel):
    """One question for the application, with an optional reference answer."""

    __test__: ClassVar[bool] = False  # Stops pytest from collecting this class.
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    id: str = Field(min_length=1, max_length=MAX_ID_LENGTH, pattern=r"\S")
    input: Annotated[str | dict[str, JsonValue], BeforeValidator(_require_string_or_object)]
    expected_output: JsonValue = None
    metadata: dict[str, JsonValue] = Field(default_factory=dict)

    @property
    def has_expected_output(self) -> bool:
        """Tell an expected answer of `null` apart from no expected answer."""
        return "expected_output" in self.model_fields_set


class DatasetVersion(BaseModel):
    """Identity of an immutable dataset version."""

    model_config = ConfigDict(frozen=True)

    name: str
    version: int
    content_hash: str
    case_count: int
    created_at: datetime


MetricKind = Literal["deterministic", "llm_judge"]


class TargetRequest(BaseModel):
    """What the application receives. It never includes the expected answer."""

    model_config = ConfigDict(frozen=True)

    case_id: str
    input: str | dict[str, JsonValue]


class TargetResponse(BaseModel):
    """What the application returns."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    output: JsonValue
    contexts: list[str] | None = None
    metadata: dict[str, JsonValue] = Field(default_factory=dict)


class MetricScore(BaseModel):
    """Result of one metric for one case. `value` and `passed` are None if scoring failed."""

    model_config = ConfigDict(frozen=True)

    metric: str
    version: str
    kind: MetricKind
    value: float | None = Field(default=None, ge=0, le=1)
    passed: bool | None = None
    reason: str = ""
    error: str | None = None


class CaseResult(BaseModel):
    """Everything recorded for one case. Exactly one of `response` and `error` is set."""

    model_config = ConfigDict(frozen=True)

    case_id: str
    response: TargetResponse | None = None
    latency_ms: float | None = None
    error: str | None = None
    scores: list[MetricScore]


class MetricSummary(BaseModel):
    """Totals of one metric over the cases it could score."""

    model_config = ConfigDict(frozen=True)

    metric: str
    version: str
    kind: MetricKind
    scored: int
    passed: int
    evaluator_errors: int
    mean: float | None
    pass_rate: float | None


class RunSummary(BaseModel):
    """Totals of a run."""

    model_config = ConfigDict(frozen=True)

    case_count: int
    application_errors: int
    error_rate: float
    latency_p50_ms: float | None
    latency_p95_ms: float | None
    metrics: list[MetricSummary]


class EvaluationRun(BaseModel):
    """A finished evaluation with all the information needed to understand it later."""

    model_config = ConfigDict(frozen=True)

    dataset: str
    dataset_version: int | None
    dataset_hash: str
    application: str
    prompt_version: str | None
    config: dict[str, JsonValue]
    started_at: datetime
    finished_at: datetime
    results: list[CaseResult]
    summary: RunSummary
