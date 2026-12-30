"""Read the TOML file that describes an evaluation."""

import tomllib
from pathlib import Path
from typing import Annotated, Any, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    ValidationError,
    field_validator,
    model_validator,
)

from evalforge.errors import EvalForgeError
from evalforge.metrics.base import Metric
from evalforge.metrics.registry import METRICS

Name = Annotated[str, Field(min_length=1, max_length=200, pattern=r"\S")]


class RunConfigError(EvalForgeError):
    """The run configuration is not valid."""


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)


class HttpTargetConfig(_Section):
    type: Literal["http"]
    url: HttpUrl
    timeout_seconds: float = Field(default=30, gt=0, le=3600)
    auth_token_env: Name | None = None

    @field_validator("url")
    @classmethod
    def _reject_credentials(cls, url: HttpUrl) -> HttpUrl:
        # The configuration is stored with each run, so it must not hold secrets.
        if url.username or url.password:
            raise ValueError("must not contain a user name or password; use auth_token_env")
        return url


class PythonTargetConfig(_Section):
    type: Literal["python"]
    function: str = Field(pattern=r"^[A-Za-z_][\w.]*:[A-Za-z_]\w*$")
    timeout_seconds: float = Field(default=30, gt=0, le=3600)


class EngineConfig(_Section):
    concurrency: int = Field(default=4, ge=1, le=100)


class RunConfig(_Section):
    dataset: Name | None = None
    dataset_version: int | None = Field(default=None, ge=1)
    dataset_file: Name | None = None
    application: Name
    prompt_version: Name | None = None
    target: Annotated[HttpTargetConfig | PythonTargetConfig, Field(discriminator="type")]
    engine: EngineConfig = EngineConfig()
    metrics: list[dict[str, Any]] = Field(min_length=1)

    @model_validator(mode="after")
    def _check_dataset_source(self) -> Self:
        if (self.dataset is None) == (self.dataset_file is None):
            raise ValueError("set either dataset or dataset_file")
        if self.dataset_file is not None and self.dataset_version is not None:
            raise ValueError("dataset_version needs dataset, not dataset_file")
        return self


def load_run_config(path: Path) -> RunConfig:
    try:
        content = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise RunConfigError(f"Cannot read {path}: {error}") from None
    try:
        return RunConfig.model_validate(content)
    except ValidationError as error:
        raise RunConfigError(f"Invalid run configuration:\n{_problems(error)}") from None


def build_metrics(config: RunConfig, base_dir: Path) -> list[Metric]:
    """Create the configured metrics, or raise an error listing every problem."""
    metrics: list[Metric] = []
    problems: list[str] = []
    seen: set[str] = set()
    for number, entry in enumerate(config.metrics, start=1):
        settings = dict(entry)
        name = settings.pop("name", None)
        if not isinstance(name, str) or name not in METRICS:
            known = ", ".join(sorted(METRICS))
            problems.append(f"- metric {number}: name must be one of: {known}")
            continue
        if name in seen:
            problems.append(f"- metric {number}: {name} is already configured")
            continue
        seen.add(name)
        try:
            metrics.append(METRICS[name].from_settings(settings, base_dir))
        except ValidationError as error:
            problems.append(_problems(error, prefix=f"{name}."))
        except ValueError as error:
            problems.append(f"- {name}: {error}")
    if problems:
        raise RunConfigError("Invalid metrics:\n" + "\n".join(problems))
    return metrics


def _problems(error: ValidationError, prefix: str = "") -> str:
    lines = []
    for item in error.errors(include_url=False, include_input=False):
        field = prefix + ".".join(str(part) for part in item["loc"])
        message = item["msg"].removeprefix("Value error, ")
        lines.append(f"- {field}: {message}" if field else f"- {message}")
    return "\n".join(lines)
