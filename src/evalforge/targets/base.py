"""The contract between EvalForge and the application being evaluated."""

from typing import Any, Protocol

from pydantic import ValidationError

from evalforge.json_values import unstorable_reason
from evalforge.models import TargetRequest, TargetResponse


class TargetError(Exception):
    """The application failed. The message is recorded on the case."""


class Target(Protocol):
    async def invoke(self, request: TargetRequest) -> TargetResponse:
        """Return the application's response, or raise `TargetError`."""
        ...


def parse_response(raw: Any) -> TargetResponse:
    """Validate what the application returned."""
    if not isinstance(raw, dict):
        raise TargetError("invalid response: must be a JSON object with an 'output' field")
    if reason := unstorable_reason(raw):
        raise TargetError(f"invalid response: {reason}")
    try:
        return TargetResponse.model_validate(raw)
    except ValidationError as error:
        problem = error.errors(include_url=False, include_input=False)[0]
        field = ".".join(str(part) for part in problem["loc"])
        raise TargetError(f"invalid response: {field}: {problem['msg']}") from None
