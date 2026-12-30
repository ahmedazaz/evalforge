import asyncio
from pathlib import Path

import httpx
import pytest

from evalforge.models import EvaluationRun, TestCase
from evalforge.run_config import RunConfig
from evalforge.services.evaluations import run_evaluation


def test_run_records_its_configuration_but_not_the_token(monkeypatch: pytest.MonkeyPatch) -> None:
    received: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        received.append(request.headers.get("Authorization"))
        return httpx.Response(200, json={"output": "x"})

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **options: real_client(transport=httpx.MockTransport(handler), **options),
    )
    monkeypatch.setenv("DEMO_TOKEN", "top-secret")
    config = RunConfig.model_validate(
        {
            "dataset": "demo",
            "application": "app",
            "prompt_version": "v7",
            "target": {"type": "http", "url": "http://app/", "auth_token_env": "DEMO_TOKEN"},
            "metrics": [{"name": "exact_match"}],
        }
    )

    result = asyncio.run(
        run_evaluation(
            config,
            Path(),
            [TestCase(id="a", input="x", expected_output="x")],
            dataset="demo",
            dataset_version=3,
            dataset_hash="abc",
        )
    )

    assert received == ["Bearer top-secret"]
    assert (result.application, result.prompt_version) == ("app", "v7")
    assert (result.dataset, result.dataset_version, result.dataset_hash) == ("demo", 3, "abc")
    assert result.started_at <= result.finished_at
    assert result.config["metrics"] == [
        {
            "name": "exact_match",
            "version": "1",
            "settings": {"ignore_case": False, "strip_whitespace": False},
        }
    ]
    assert "top-secret" not in result.model_dump_json()
    assert EvaluationRun.model_validate_json(result.model_dump_json()) == result
