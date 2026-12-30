"""The ai-recruiter-assistant integration, against a fake server with the same API shape."""

import json
import threading
from collections import Counter
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from typer.testing import CliRunner

from evalforge.cli import app
from evalforge.datasets.jsonl import parse_jsonl
from evalforge.targets.python import load_function

EXAMPLE = Path(__file__).parents[2] / "examples" / "ai-recruiter"
KEY = "a-key-for-tests-only"


class FakeRecruiter:
    """Answers every labelled requirement correctly, unless a test changes `reports`."""

    def __init__(self) -> None:
        self.documents: dict[str, int] = {}
        self.reports: dict[tuple[int, str], list[dict[str, Any]]] = {}
        self.calls: Counter[str] = Counter()
        for case in parse_jsonl((EXAMPLE / "test.jsonl").read_bytes()):
            assert isinstance(case.input, dict)
            cv, job, _ = case.id.split("-")
            document = self.documents.setdefault(cv, len(self.documents) + 101)
            self.reports.setdefault((document, job), []).append(
                {"kind": case.input["kind"], "verdict": case.expected_output, "verified": True}
            )

    def respond(self, url: str, key: str | None) -> tuple[int, Any]:
        self.calls[url] += 1
        parts = urlsplit(url)
        query = parse_qs(parts.query)
        if key != KEY:
            return 401, {"detail": "missing or wrong X-API-Key"}
        if parts.path.startswith("/jobs/") and query == {"include_benchmark": ["true"]}:
            return 200, {
                "candidates": [
                    {"document_id": number, "source_ref": cv, "matched_at": "2026-12-01T00:00:00Z"}
                    for cv, number in self.documents.items()
                ]
            }
        document = int(parts.path.removeprefix("/reports/"))
        return 200, {"requirements": self.reports[document, query["job"][0]]}


@pytest.fixture
def recruiter(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeRecruiter]:
    fake = FakeRecruiter()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            status, body = fake.respond(self.path, self.headers["X-API-Key"])
            content = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def log_message(self, format: str, *args: Any) -> None:
            """Keep the output quiet."""

    for name in ("_candidates", "_fetch"):
        load_function(f"recruiter:{name}", EXAMPLE).cache_clear()  # type: ignore[attr-defined]
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        monkeypatch.setenv("RECRUITER_API_URL", f"http://127.0.0.1:{server.server_port}")
        monkeypatch.setenv("RECRUITER_API_KEY", KEY)
        yield fake
        server.shutdown()


def run() -> tuple[int, str]:
    result = CliRunner().invoke(app, ["run", "--config", str(EXAMPLE / "test.toml")])
    return result.exit_code, result.output


def test_every_verdict_is_compared_with_its_own_label(recruiter: FakeRecruiter) -> None:
    report = recruiter.reports[recruiter.documents["C001"], "J3"]
    second_preferred = [item for item in report if item["kind"] == "preferred"][1]
    second_preferred["verdict"] = "met" if second_preferred["verdict"] != "met" else "unknown"

    exit_code, output = run()

    assert exit_code == 0
    assert "1139/1140" in output
    assert "Cases with problems (1)" in output
    assert "- C001-J3-P2: exact_match" in output


def test_each_report_is_fetched_once(recruiter: FakeRecruiter) -> None:
    run()

    assert len(recruiter.calls) == 3 + 30 * 3
    assert set(recruiter.calls.values()) == {1}


def test_missing_and_changed_results_are_errors_and_not_wrong_scores(
    recruiter: FakeRecruiter,
) -> None:
    del recruiter.reports[recruiter.documents["C003"], "J1"][0]
    del recruiter.documents["C001"]

    _, output = run()

    # C001 has 38 requirements. C003 has 8 required ones for J1.
    assert "(46 errors)" in output
    assert "- C001-J1-R1: application error: LookupError: C001 has no stored result" in output
    changed = {"cv": "C003", "job": "J1", "kind": "required", "number": 1, "count": 8}
    with pytest.raises(LookupError, match="J1 has 7 required requirements, but the labels have 8"):
        load_function("recruiter:verdict", EXAMPLE)({"input": changed})


def test_wrong_api_key_fails_the_run_without_showing_it(
    recruiter: FakeRecruiter, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("RECRUITER_API_KEY", "a-wrong-secret")

    exit_code, output = run()

    assert exit_code == 2
    assert "401" in output
    assert "a-wrong-secret" not in output
    assert sum(recruiter.calls.values()) == 3  # One failed request for each job.


def test_dev_and_test_data_do_not_share_a_cv() -> None:
    dev, test = (
        {case.id.split("-")[0] for case in parse_jsonl((EXAMPLE / name).read_bytes())}
        for name in ("dev.jsonl", "test.jsonl")
    )

    assert (len(dev), len(test)) == (20, 30)
    assert not dev & test
