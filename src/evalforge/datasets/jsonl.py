"""Parse and validate JSONL datasets."""

import json
import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from evalforge.errors import EvalForgeError
from evalforge.models import TestCase

MAX_NESTING = 100
_UTF8_BOM = b"\xef\xbb\xbf"


@dataclass(frozen=True)
class DatasetIssue:
    """One problem in a dataset file."""

    message: str
    line: int | None = None
    field: str | None = None

    def __str__(self) -> str:
        location = [f"line {self.line}"] if self.line is not None else []
        if self.field:
            location.append(self.field)
        return ": ".join([*location, self.message])


class DatasetValidationError(EvalForgeError):
    """A dataset has one or more problems."""

    def __init__(self, issues: Sequence[DatasetIssue]) -> None:
        self.issues = tuple(issues)
        count = len(self.issues)
        listing = "\n".join(f"- {issue}" for issue in self.issues)
        super().__init__(f"Invalid dataset: {count} problem{'s'[: count != 1]} found\n{listing}")


def parse_jsonl(content: bytes) -> list[TestCase]:
    """Return the test cases in file order, or raise an error listing every problem."""
    cases: list[TestCase] = []
    issues: list[DatasetIssue] = []
    first_line_of_id: dict[str, int] = {}

    # Split bytes on "\n" only: str.splitlines() also splits on characters allowed inside JSON.
    for number, raw_line in enumerate(content.removeprefix(_UTF8_BOM).split(b"\n"), start=1):
        if not raw_line.strip():
            continue
        try:
            record = _decode_line(raw_line)
        except ValueError as error:
            issues.append(DatasetIssue(str(error), line=number))
            continue

        problems = _record_problems(record, number)
        case_id = record.get("id")
        if isinstance(case_id, str):
            first_line = first_line_of_id.setdefault(case_id, number)
            if first_line != number:
                problems.append(
                    DatasetIssue(f"duplicate id, first used on line {first_line}", number, "id")
                )
        if problems:
            issues.extend(problems)
            continue
        try:
            cases.append(TestCase.model_validate(record))
        except ValidationError as error:
            issues.extend(
                DatasetIssue(
                    _readable_message(item["type"], item["msg"]),
                    line=number,
                    field=".".join(str(part) for part in item["loc"]) or None,
                )
                for item in error.errors(include_url=False, include_input=False)
            )

    if not cases and not issues:
        issues.append(DatasetIssue("the file contains no test cases"))
    if issues:
        raise DatasetValidationError(issues)
    return cases


def _decode_line(raw_line: bytes) -> dict[str, Any]:
    try:
        text = raw_line.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError(f"invalid UTF-8 at byte {error.start + 1}") from None
    try:
        record = json.loads(
            text,
            parse_constant=_reject_constant,
            parse_int=_parse_integer,
            object_pairs_hook=_object_without_duplicates,
        )
    except json.JSONDecodeError as error:
        raise ValueError(f"invalid JSON at column {error.colno}: {error.msg}") from None
    except RecursionError:
        raise ValueError(f"nested deeper than {MAX_NESTING} levels") from None
    if not isinstance(record, dict):
        raise ValueError("must be a JSON object")
    return record


def _reject_constant(name: str) -> None:
    raise ValueError(f"invalid JSON: {name} is not allowed")


def _parse_integer(digits: str) -> int:
    try:
        return int(digits)
    except ValueError:  # Python limits the number of digits it converts.
        raise ValueError("contains a number that is too large") from None


def _object_without_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"invalid JSON: duplicate key {json.dumps(key)}")
        result[key] = value
    return result


def _record_problems(record: dict[str, Any], line: int) -> list[DatasetIssue]:
    problems = []
    for field, value in record.items():
        message = _unstorable_reason(field) or _unstorable_reason(value)
        if message:
            problems.append(DatasetIssue(message, line, json.dumps(field)[1:-1]))
    return problems


def _unstorable_reason(value: Any, depth: int = 0) -> str | None:
    """Explain why a parsed JSON value cannot be stored in PostgreSQL, if it cannot."""
    if depth > MAX_NESTING:
        return f"nested deeper than {MAX_NESTING} levels"
    if isinstance(value, str):
        if "\x00" in value:
            return "contains a null character"
        if any("\ud800" <= character <= "\udfff" for character in value):
            return "contains an invalid Unicode character"
    elif isinstance(value, float) and not math.isfinite(value):
        return "contains a number that is too large"
    elif isinstance(value, dict):
        for key, item in value.items():
            reason = _unstorable_reason(key) or _unstorable_reason(item, depth + 1)
            if reason:
                return reason
    elif isinstance(value, list):
        for item in value:
            if reason := _unstorable_reason(item, depth + 1):
                return reason
    return None


def _readable_message(error_type: str, message: str) -> str:
    match error_type:
        case "missing":
            return "required field is missing"
        case "extra_forbidden":
            return "unknown field"
        case "string_too_short" | "string_pattern_mismatch":
            return "must not be empty"
        case _:
            return message.removeprefix("Value error, ")
