"""Identify dataset content."""

import hashlib
import json
from collections.abc import Iterable
from typing import Any

from evalforge.models import TestCase


def content_hash(cases: Iterable[TestCase]) -> str:
    """Return a SHA-256 hash that ignores file formatting but not case order."""
    canonical = json.dumps(
        [_canonical_case(case) for case in cases],
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode()).hexdigest()


def _canonical_case(case: TestCase) -> dict[str, Any]:
    fields: dict[str, Any] = {"id": case.id, "input": case.input}
    if case.has_expected_output:
        fields["expected_output"] = case.expected_output
    if case.metadata:
        fields["metadata"] = case.metadata
    return fields
