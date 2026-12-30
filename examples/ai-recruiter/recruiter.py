"""Read the verdicts of a running ai-recruiter-assistant through its HTTP API.

It reads the latest stored result and never starts a new match. Set RECRUITER_API_KEY to the
application's API key, and RECRUITER_API_URL if it does not run on port 8000.
"""

import os
import threading
from functools import cache
from typing import Any

import httpx

_lock = threading.Lock()


def verdict(request: dict[str, Any]) -> dict[str, Any]:
    """Return the verdict for one requirement of one job and one CV."""
    wanted = request["input"]
    with _lock:  # Many cases share one report, so let the first one fetch it.
        candidate = _candidates(wanted["job"]).get(wanted["cv"])
        if candidate is None:
            raise LookupError(f"{wanted['cv']} has no stored result for {wanted['job']}")
        report = _get(f"/reports/{candidate['document_id']}", job=wanted["job"])

    items = [item for item in report["requirements"] if item["kind"] == wanted["kind"]]
    if len(items) != wanted["count"]:
        # Labels and verdicts are matched by position, so a different list would score nonsense.
        raise LookupError(
            f"{wanted['job']} has {len(items)} {wanted['kind']} requirements, "
            f"but the labels have {wanted['count']}"
        )
    item = items[wanted["number"] - 1]
    return {
        "output": item["verdict"],
        "metadata": {"matched_at": candidate["matched_at"], "quote_verified": item["verified"]},
    }


@cache
def _candidates(job: str) -> dict[str, dict[str, Any]]:
    ranking = _get(f"/jobs/{job}/ranking", include_benchmark="true")
    return {item["source_ref"]: item for item in ranking["candidates"]}


def _get(path: str, **params: str) -> Any:
    result = _fetch(path, **params)
    if isinstance(result, httpx.HTTPError):
        raise RuntimeError(str(result))
    return result


@cache
def _fetch(path: str, **params: str) -> Any:
    """Return the JSON body or the error, so that a failing request is not repeated per case."""
    key = os.environ.get("RECRUITER_API_KEY")
    if not key:
        raise RuntimeError("RECRUITER_API_KEY is not set")
    url = os.environ.get("RECRUITER_API_URL", "http://127.0.0.1:8000") + path
    try:
        response = httpx.get(url, params=params, headers={"X-API-Key": key}, timeout=15)
        response.raise_for_status()
    except httpx.HTTPError as error:
        return error
    return response.json()
