"""End-to-end tests for the OpenAI-compatible HTTP client.

These tests exercise real HTTP against a local fake server, so they prove the
client is genuinely capable of talking to a model endpoint without needing an
API key in CI.
"""

from __future__ import annotations

import socket

import pytest

from question_validator.llm import (
    ChatMessage,
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMConnectionError,
    LLMError,
    LLMRateLimitError,
    LLMResponseError,
    LLMTimeoutError,
    OpenAICompatibleClient,
)

from .conftest import FakeLLMServer, completion_payload

MESSAGES = [ChatMessage(role="user", content="Say hello")]


def _client(server: FakeLLMServer, **overrides: object) -> OpenAICompatibleClient:
    defaults: dict[str, object] = {
        "model": "test-model",
        "api_key": "sk-test",
        "base_url": server.base_url,
        "timeout": 2.0,
        "max_retries": 0,
        "backoff_factor": 0.0,
    }
    defaults.update(overrides)
    return OpenAICompatibleClient(**defaults)  # type: ignore[arg-type]


def test_successful_completion(fake_llm_server: FakeLLMServer) -> None:
    response = _client(fake_llm_server).complete(MESSAGES)

    assert response.content == "Hello from the fake model"
    assert response.model == "fake-model"
    assert response.usage.prompt_tokens == 10
    assert response.usage.completion_tokens == 5
    assert response.usage.total_tokens == 15


def test_request_shape_and_headers(fake_llm_server: FakeLLMServer) -> None:
    _client(fake_llm_server).complete(MESSAGES, temperature=0.1, max_tokens=64, json_mode=True)

    request = fake_llm_server.requests[0]
    assert request["path"] == "/v1/chat/completions"
    assert request["headers"]["Authorization"] == "Bearer sk-test"
    assert request["headers"]["Content-Type"] == "application/json"
    assert request["json"]["model"] == "test-model"
    assert request["json"]["messages"] == [{"role": "user", "content": "Say hello"}]
    assert request["json"]["temperature"] == 0.1
    assert request["json"]["max_tokens"] == 64
    assert request["json"]["response_format"] == {"type": "json_object"}


def test_local_provider_omits_authorization_header(fake_llm_server: FakeLLMServer) -> None:
    _client(fake_llm_server, api_key=None).complete(MESSAGES)

    assert "Authorization" not in fake_llm_server.requests[0]["headers"]


def test_transient_server_error_is_retried(fake_llm_server: FakeLLMServer) -> None:
    fake_llm_server.queue(500, {"error": {"message": "temporary"}})
    fake_llm_server.queue(200, completion_payload("recovered"))

    response = _client(fake_llm_server, max_retries=2).complete(MESSAGES)

    assert response.content == "recovered"
    assert len(fake_llm_server.requests) == 2


def test_retries_are_exhausted_for_server_errors(fake_llm_server: FakeLLMServer) -> None:
    fake_llm_server.queue(500, {"error": {"message": "boom"}})
    fake_llm_server.queue(500, {"error": {"message": "boom"}})

    with pytest.raises(LLMError, match="HTTP 500"):
        _client(fake_llm_server, max_retries=1).complete(MESSAGES)

    assert len(fake_llm_server.requests) == 2


def test_authentication_errors_are_not_retried(fake_llm_server: FakeLLMServer) -> None:
    fake_llm_server.queue(401, {"error": {"message": "invalid key"}})

    with pytest.raises(LLMAuthenticationError, match="invalid key"):
        _client(fake_llm_server, max_retries=3).complete(MESSAGES)

    assert len(fake_llm_server.requests) == 1


def test_rate_limit_is_retried_then_raised(fake_llm_server: FakeLLMServer) -> None:
    fake_llm_server.queue(429, {"error": {"message": "slow down"}})
    fake_llm_server.queue(429, {"error": {"message": "slow down"}})

    with pytest.raises(LLMRateLimitError, match="rate limit"):
        _client(fake_llm_server, max_retries=1).complete(MESSAGES)

    assert len(fake_llm_server.requests) == 2


def test_bad_request_is_not_retried(fake_llm_server: FakeLLMServer) -> None:
    fake_llm_server.queue(400, {"error": {"message": "bad request"}})

    with pytest.raises(LLMResponseError, match="bad request"):
        _client(fake_llm_server, max_retries=3).complete(MESSAGES)

    assert len(fake_llm_server.requests) == 1


def test_non_json_response_is_rejected(fake_llm_server: FakeLLMServer) -> None:
    fake_llm_server.queue(200, "this is not json")

    with pytest.raises(LLMResponseError, match="non-JSON"):
        _client(fake_llm_server).complete(MESSAGES)


def test_empty_completion_is_rejected(fake_llm_server: FakeLLMServer) -> None:
    fake_llm_server.queue(200, completion_payload("   "))

    with pytest.raises(LLMResponseError, match="empty completion"):
        _client(fake_llm_server).complete(MESSAGES)


def test_payload_without_choices_is_rejected(fake_llm_server: FakeLLMServer) -> None:
    fake_llm_server.queue(200, {"model": "test-model"})

    with pytest.raises(LLMResponseError, match="no choices"):
        _client(fake_llm_server).complete(MESSAGES)


def test_timeout_is_reported(fake_llm_server: FakeLLMServer) -> None:
    fake_llm_server.delay = 0.4

    with pytest.raises(LLMTimeoutError, match="timed out"):
        _client(fake_llm_server, timeout=0.1).complete(MESSAGES)


def test_connection_error_is_reported() -> None:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]

    client = OpenAICompatibleClient(
        model="test-model",
        base_url=f"http://127.0.0.1:{port}/v1",
        timeout=1.0,
        max_retries=0,
        backoff_factor=0.0,
    )

    with pytest.raises(LLMConnectionError, match="Cannot reach LLM"):
        client.complete(MESSAGES)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"model": " "}, "model"),
        ({"model": "m", "base_url": ""}, "base_url"),
        ({"model": "m", "timeout": 0}, "timeout"),
        ({"model": "m", "max_retries": -1}, "max_retries"),
    ],
)
def test_constructor_validation(kwargs: dict[str, object], message: str) -> None:
    with pytest.raises(LLMConfigurationError, match=message):
        OpenAICompatibleClient(**kwargs)  # type: ignore[arg-type]


def test_empty_messages_are_rejected(fake_llm_server: FakeLLMServer) -> None:
    with pytest.raises(ValueError, match="messages"):
        _client(fake_llm_server).complete([])


def test_endpoint_normalizes_trailing_slash() -> None:
    client = OpenAICompatibleClient(model="m", base_url="http://localhost:1234/v1/")

    assert client.endpoint == "http://localhost:1234/v1/chat/completions"
