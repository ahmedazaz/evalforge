import asyncio
import json
import urllib.request
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from evalforge.metrics.base import Metric
from evalforge.metrics.exact_match import ExactMatch
from evalforge.metrics.json_schema import JsonSchema
from evalforge.metrics.keyword import Keyword
from evalforge.models import MetricScore, TargetResponse, TestCase

HERE = Path()


def case(**fields: Any) -> TestCase:
    return TestCase.model_validate({"id": "a", "input": "x", **fields})


def score(metric: Metric, test_case: TestCase, output: Any) -> MetricScore:
    result = asyncio.run(metric.score(test_case, TargetResponse(output=output)))
    assert (result.metric, result.version, result.kind) == (metric.name, "1", "deterministic")
    return result


@pytest.mark.parametrize(
    ("expected", "output", "settings", "passed"),
    [
        ("Yes", "Yes", {}, True),
        ("Yes", "yes", {}, False),
        ("Yes", " yes\n", {"ignore_case": True, "strip_whitespace": True}, True),
        ({"a": [1, "B"]}, {"a": [1, "b"]}, {"ignore_case": True}, True),
        ({"a": 1}, {"a": 1, "b": 2}, {}, False),
        (1, 1.0, {}, True),
        (1, True, {}, False),
        ([0], [False], {}, False),
        ("1", 1, {}, False),
        (None, None, {}, True),
    ],
)
def test_exact_match(expected: Any, output: Any, settings: dict[str, Any], passed: bool) -> None:
    metric = ExactMatch.from_settings(settings, HERE)

    result = score(metric, case(expected_output=expected), output)

    assert (result.passed, result.value) == (passed, float(passed))
    assert bool(result.reason) is not passed


def test_exact_match_needs_an_expected_output() -> None:
    metric = ExactMatch.from_settings({}, HERE)

    assert metric.missing_data(case()) == "expected_output"
    assert metric.missing_data(case(expected_output=None)) is None


def test_keyword_value_is_the_share_of_rules_met() -> None:
    metric = Keyword.from_settings({"required": ["refund"], "forbidden": ["sorry"]}, HERE)
    test_case = case(metadata={"required_keywords": ["5 days"], "forbidden_keywords": ["never"]})

    good = score(metric, test_case, "REFUNDS take 5 days")
    bad = score(metric, test_case, "Sorry, refunds take a week")

    assert (good.value, good.passed, good.reason) == (1.0, True, "")
    assert (bad.value, bad.passed) == (0.5, False)
    assert bad.reason == "missing: 5 days; forbidden: sorry"


def test_keyword_searches_structured_output_and_can_respect_case() -> None:
    metric = Keyword.from_settings({"required": ["مرحبا", "OK"], "ignore_case": False}, HERE)

    assert score(metric, case(), {"text": "مرحبا", "status": "OK"}).passed
    assert score(metric, case(), {"text": "مرحبا", "status": "ok"}).value == 0.5


@pytest.mark.parametrize(
    "metadata", [{}, {"required_keywords": "text"}, {"forbidden_keywords": [1]}]
)
def test_keyword_reports_missing_or_malformed_rules(metadata: dict[str, Any]) -> None:
    assert Keyword.from_settings({}, HERE).missing_data(case(metadata=metadata))


@pytest.fixture
def schema_dir(tmp_path: Path) -> Path:
    schema = {
        "type": "object",
        "properties": {"score": {"type": "integer"}},
        "required": ["score"],
    }
    (tmp_path / "schema.json").write_text(json.dumps(schema))
    return tmp_path


def test_json_schema(schema_dir: Path) -> None:
    metric = JsonSchema.from_settings({"schema_file": "schema.json"}, schema_dir)

    assert score(metric, case(), {"score": 5}).passed
    wrong = score(metric, case(), {"score": "5"})
    assert (wrong.value, wrong.reason) == (0.0, "$.score: '5' is not of type 'integer'")
    assert not score(metric, case(), '{"score": 5}').passed


def test_json_schema_can_read_text_output(schema_dir: Path) -> None:
    settings = {"schema_file": "schema.json", "parse_text": True}
    metric = JsonSchema.from_settings(settings, schema_dir)

    assert score(metric, case(), '{"score": 5}').passed
    assert score(metric, case(), "Score: 5").reason.startswith("not valid JSON")


def test_json_schema_snapshot_holds_the_schema_itself(schema_dir: Path) -> None:
    metric = JsonSchema.from_settings({"schema_file": "schema.json"}, schema_dir)

    assert metric.snapshot()["schema"]["required"] == ["score"]


@pytest.mark.parametrize("content", ["not json", '{"type": "wrong"}'])
def test_invalid_schema_is_rejected_when_loaded(tmp_path: Path, content: str) -> None:
    (tmp_path / "bad.json").write_text(content)

    with pytest.raises(ValueError, match=r"schema"):
        JsonSchema.from_settings({"schema_file": "bad.json"}, tmp_path)


def test_remote_schema_references_are_not_downloaded(monkeypatch: pytest.MonkeyPatch) -> None:
    downloads: list[Any] = []
    monkeypatch.setattr(urllib.request, "urlopen", lambda *args, **_: downloads.append(args))
    metric = JsonSchema({"$ref": "http://127.0.0.1:9/schema.json"})

    with pytest.raises(Exception, match=r"127\.0\.0\.1:9"):
        score(metric, case(), {})
    assert downloads == []


@pytest.mark.parametrize("metric", [ExactMatch, Keyword, JsonSchema])
def test_unknown_settings_are_rejected(metric: type[Metric]) -> None:
    with pytest.raises(ValidationError):
        metric.from_settings({"unknown": 1}, HERE)
