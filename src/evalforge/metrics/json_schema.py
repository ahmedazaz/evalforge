"""Check that the output matches a JSON Schema."""

import json
from pathlib import Path
from typing import Any, ClassVar, Self

from jsonschema.exceptions import SchemaError, best_match
from jsonschema.validators import Draft202012Validator, validator_for
from referencing import Registry

from evalforge.json_values import describe_error
from evalforge.metrics.base import MetricSettings, make_score, preview
from evalforge.models import MetricKind, MetricScore, TargetResponse, TestCase


class JsonSchemaSettings(MetricSettings):
    schema_file: str
    parse_text: bool = False  # Read text output as JSON first, as language models return text.


class JsonSchema:
    name: ClassVar[str] = "json_schema"
    version: ClassVar[str] = "1"
    kind: ClassVar[MetricKind] = "deterministic"

    def __init__(self, schema: Any, *, parse_text: bool = False) -> None:
        validator_class = validator_for(schema, default=Draft202012Validator)
        try:
            validator_class.check_schema(schema)
        except SchemaError as error:
            raise ValueError(f"invalid JSON Schema: {error.message}") from None
        self._schema = schema
        self._parse_text = parse_text
        # An empty registry stops references from downloading remote files.
        self._validator = validator_class(schema, registry=Registry())

    @classmethod
    def from_settings(cls, settings: dict[str, Any], base_dir: Path) -> Self:
        parsed = JsonSchemaSettings.model_validate(settings)
        try:
            schema = json.loads((base_dir / parsed.schema_file).read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise ValueError(
                f"cannot read schema_file '{parsed.schema_file}': {describe_error(error)}"
            ) from None
        return cls(schema, parse_text=parsed.parse_text)

    def snapshot(self) -> dict[str, Any]:
        # The schema itself, because the file can change after the run.
        return {"schema": self._schema, "parse_text": self._parse_text}

    def missing_data(self, case: TestCase) -> str | None:
        return None

    async def score(self, case: TestCase, response: TargetResponse) -> MetricScore:
        output = response.output
        if self._parse_text and isinstance(output, str):
            try:
                output = json.loads(output)
            except (ValueError, RecursionError):
                return make_score(self, 0.0, False, f"not valid JSON: {preview(output)}")
        error = best_match(self._validator.iter_errors(output))
        if error is None:
            return make_score(self, 1.0, True)
        message = error.message if len(error.message) <= 200 else f"{error.message[:197]}..."
        return make_score(self, 0.0, False, f"{error.json_path}: {message}")
