"""Data types shared by all modules."""

from datetime import datetime
from typing import Annotated, Any, ClassVar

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
