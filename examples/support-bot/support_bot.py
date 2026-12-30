"""A fake support application for demos and tests. It uses no model and no network.

Evaluate it as a Python function, or start it as an HTTP service with:
    python examples/support-bot/support_bot.py
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

FALLBACK = "I can only answer questions about our shop."
ANSWERS = {
    "How long do refunds take?": "Refunds take 5 days.",
    "Can I return a used product?": "Used products cannot be returned.",
    "How much is standard shipping?": "Standard shipping is free.",
    "When are you open?": "We are open from 9:00 to 17:00.",
}


def answer(request: dict[str, Any]) -> dict[str, Any]:
    """The good version."""
    return {"output": ANSWERS.get(request["input"], FALLBACK), "metadata": {"version": "v1"}}


def answer_degraded(request: dict[str, Any]) -> dict[str, Any]:
    """A worse version: one wrong fact and one crash."""
    if request["input"] == "When are you open?":
        raise RuntimeError("opening hours are unavailable")
    if request["input"] == "How long do refunds take?":
        return {"output": "Refunds take 3 weeks."}
    return answer(request)


class _Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        body = json.dumps(answer(request)).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:
        """Keep the output quiet."""


def create_server(port: int) -> ThreadingHTTPServer:
    return ThreadingHTTPServer(("127.0.0.1", port), _Handler)


if __name__ == "__main__":
    print("Support bot listening on http://127.0.0.1:9000")
    create_server(9000).serve_forever()
