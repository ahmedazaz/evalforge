"""Checks for JSON values that come from outside EvalForge."""

import math
from typing import Any

MAX_NESTING = 100


def unstorable_reason(value: Any, depth: int = 0) -> str | None:
    """Explain why a parsed JSON value cannot be stored in PostgreSQL, if it cannot."""
    if depth > MAX_NESTING:
        return f"nested deeper than {MAX_NESTING} levels"
    if isinstance(value, str):
        if "\x00" in value:
            return "contains a null character"
        if any("\ud800" <= character <= "\udfff" for character in value):
            return "contains an invalid Unicode character"
    elif isinstance(value, float) and not math.isfinite(value):
        return "contains a number that is not finite or is too large"
    elif isinstance(value, dict):
        for key, item in value.items():
            reason = unstorable_reason(key) or unstorable_reason(item, depth + 1)
            if reason:
                return reason
    elif isinstance(value, list):
        for item in value:
            if reason := unstorable_reason(item, depth + 1):
                return reason
    return None


def describe_error(error: BaseException, max_length: int = 500) -> str:
    """Describe an exception as short text that can always be stored."""
    text = f"{type(error).__name__}: {error}" if str(error) else type(error).__name__
    text = text.encode("utf-8", "replace").decode().replace("\x00", "?")
    return text if len(text) <= max_length else f"{text[: max_length - 3]}..."
