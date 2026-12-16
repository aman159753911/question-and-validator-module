"""Shared pytest fixtures, including a local fake OpenAI-compatible server."""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest


def completion_payload(
    content: str = "Hello from the fake model",
    *,
    model: str = "fake-model",
    usage: bool = True,
) -> dict[str, Any]:
    """Build a minimal OpenAI chat-completion payload."""
    payload: dict[str, Any] = {
        "id": "chatcmpl-test",
        "object": "chat.completion",
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }
        ],
    }
    if usage:
        payload["usage"] = {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
    return payload


class FakeLLMServer:
    """A tiny HTTP server that mimics an OpenAI-compatible endpoint."""

    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        self.delay = 0.0
        self.default_response: tuple[int, dict[str, Any] | str] = (
            200,
            completion_payload(),
        )
        self._queued: list[tuple[int, dict[str, Any] | str]] = []
        self._lock = threading.Lock()
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), self._make_handler())
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        host, port = self._httpd.server_address[:2]
        return f"http://{host}:{port}/v1"

    def queue(self, status: int, payload: dict[str, Any] | str) -> None:
        with self._lock:
            self._queued.append((status, payload))

    def _next(self) -> tuple[int, dict[str, Any] | str]:
        with self._lock:
            if self._queued:
                return self._queued.pop(0)
        return self.default_response

    def _make_handler(self) -> type[BaseHTTPRequestHandler]:
        server = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", 0))
                raw = self.rfile.read(length)
                server.requests.append(
                    {
                        "path": self.path,
                        "headers": dict(self.headers),
                        "json": json.loads(raw or b"{}"),
                    }
                )
                if server.delay:
                    time.sleep(server.delay)
                status, payload = server._next()
                body = (
                    payload.encode("utf-8")
                    if isinstance(payload, str)
                    else json.dumps(payload).encode("utf-8")
                )
                try:
                    self.send_response(status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def log_message(self, format: str, *args: object) -> None:
                del format, args

        return Handler

    def start(self) -> FakeLLMServer:
        self._thread.start()
        return self

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)


@pytest.fixture
def fake_llm_server() -> Iterator[FakeLLMServer]:
    """Yield a running fake LLM server and shut it down afterwards."""
    server = FakeLLMServer().start()
    try:
        yield server
    finally:
        server.stop()
