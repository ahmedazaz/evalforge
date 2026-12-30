"""Call an application that is a Python function."""

import asyncio
import contextlib
import importlib
import inspect
import sys
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from evalforge.errors import EvalForgeError
from evalforge.json_values import describe_error
from evalforge.models import TargetRequest, TargetResponse
from evalforge.targets.base import TargetError, parse_response


class TargetImportError(EvalForgeError):
    """The configured function cannot be loaded."""


class PythonTarget:
    """Call `function(request)`, using the same JSON shapes as an HTTP target."""

    def __init__(self, function: Callable[[dict[str, Any]], Any]) -> None:
        self._function = function

    async def invoke(self, request: TargetRequest) -> TargetResponse:
        payload = request.model_dump()
        if inspect.iscoroutinefunction(self._function):
            try:
                raw = await self._function(payload)
            except Exception as error:
                raise TargetError(describe_error(error)) from error
        else:
            raw = await _call_in_thread(self._function, payload)
        return parse_response(raw)


async def _call_in_thread(function: Callable[[dict[str, Any]], Any], payload: Any) -> Any:
    """Run a blocking function without blocking other cases.

    Python cannot stop a running thread. A daemon thread is used, unlike in
    `asyncio.to_thread`, so that a function that never returns cannot block exit.
    """
    loop = asyncio.get_running_loop()
    future: asyncio.Future[Any] = loop.create_future()

    def finish(result: Any, error: TargetError | None) -> None:
        if future.done():  # The case has already timed out.
            return
        if error:
            future.set_exception(error)
        else:
            future.set_result(result)

    def work() -> None:
        result, error = None, None
        try:
            result = function(payload)
        except BaseException as caught:  # Includes SystemExit, which must not be lost here.
            error = TargetError(describe_error(caught))
        with contextlib.suppress(RuntimeError):  # The run has ended and closed the loop.
            loop.call_soon_threadsafe(finish, result, error)

    threading.Thread(target=work, daemon=True).start()
    return await future


def load_function(reference: str, base_dir: Path) -> Callable[[dict[str, Any]], Any]:
    """Load `module:function`, looking for the module in `base_dir` first."""
    module_name, _, function_name = reference.partition(":")
    sys.path.insert(0, str(base_dir.resolve()))
    try:
        function = getattr(importlib.import_module(module_name), function_name)
    except Exception as error:
        raise TargetImportError(f"Cannot load '{reference}': {describe_error(error)}") from error
    if not callable(function):
        raise TargetImportError(f"Cannot load '{reference}': it is not a function")
    return function  # type: ignore[no-any-return]
