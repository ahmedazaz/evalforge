import asyncio
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest

from evalforge.models import TargetRequest, TargetResponse
from evalforge.targets.base import TargetError
from evalforge.targets.http import HttpTarget
from evalforge.targets.python import PythonTarget, TargetImportError, load_function

REQUEST = TargetRequest(case_id="a", input={"question": "x"})


def call_http(handler: Callable[[httpx.Request], httpx.Response]) -> TargetResponse:
    async def run() -> TargetResponse:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await HttpTarget(client, "http://app/answer").invoke(REQUEST)

    return asyncio.run(run())


def call_python(function: Callable[[dict[str, Any]], Any]) -> TargetResponse:
    return asyncio.run(PythonTarget(function).invoke(REQUEST))


def test_http_target_sends_the_contract_and_reads_the_response() -> None:
    received: list[Any] = []

    def handler(request: httpx.Request) -> httpx.Response:
        received.append((request.method, json.loads(request.content)))
        return httpx.Response(200, json={"output": "hi", "contexts": ["c"], "metadata": {"m": 1}})

    response = call_http(handler)

    assert received == [("POST", {"case_id": "a", "input": {"question": "x"}})]
    assert response == TargetResponse(output="hi", contexts=["c"], metadata={"m": 1})


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (httpx.Response(500, text="secret trace"), "^HTTP status 500$"),
        (httpx.Response(302, headers={"Location": "http://other"}), "^HTTP status 302$"),
        (httpx.Response(200, text="hello"), "not valid JSON"),
        (httpx.Response(200, content=b"\xff"), "not valid JSON"),
        (httpx.Response(200, json=["x"]), "must be a JSON object"),
        (httpx.Response(200, json={"answer": "x"}), "output: Field required"),
        (httpx.Response(200, json={"output": "x", "context": []}), "context: Extra inputs"),
        (httpx.Response(200, text='{"output": NaN}'), "not finite"),
        (httpx.Response(200, text='{"output": "\\u0000"}'), "null character"),
    ],
)
def test_bad_http_responses_become_target_errors(response: httpx.Response, message: str) -> None:
    with pytest.raises(TargetError, match=message):
        call_http(lambda _: response)


def test_connection_failure_becomes_a_target_error() -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    with pytest.raises(TargetError, match="request failed: ConnectError: refused"):
        call_http(refuse)


def test_blocking_and_async_functions_are_supported() -> None:
    async def async_answer(request: dict[str, Any]) -> dict[str, Any]:
        return {"output": request["case_id"]}

    assert call_python(lambda request: {"output": request["input"]}).output == {"question": "x"}
    assert call_python(async_answer).output == "a"


@pytest.mark.parametrize("error", [ValueError("bad"), SystemExit("bad"), StopIteration("bad")])
def test_function_failure_becomes_a_target_error(error: BaseException) -> None:
    def fail(_: dict[str, Any]) -> None:
        raise error

    with pytest.raises(TargetError, match=f"{type(error).__name__}: bad"):
        call_python(fail)


@pytest.mark.parametrize("result", [None, "text", {"output": {1, 2}}, {"output": object()}])
def test_function_must_return_the_contract(result: Any) -> None:
    with pytest.raises(TargetError, match="invalid response"):
        call_python(lambda _: result)


def test_load_function_finds_modules_next_to_the_configuration(tmp_path: Path) -> None:
    (tmp_path / "sample_app_for_test.py").write_text("def answer(r):\n    return {'output': 1}\n")

    assert load_function("sample_app_for_test:answer", tmp_path)({}) == {"output": 1}
    with pytest.raises(TargetImportError, match="missing"):
        load_function("sample_app_for_test:missing", tmp_path)
    with pytest.raises(TargetImportError, match="No module named"):
        load_function("no_such_module_for_test:answer", tmp_path)
