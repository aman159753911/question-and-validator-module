"""OpenAI-compatible chat-completions client (standard library only).

The client works with OpenAI, Groq, OpenRouter, Ollama, vLLM, LM Studio and any
other server that implements ``POST {base_url}/chat/completions``.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable, Mapping, Sequence
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .base import (
    ChatMessage,
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMConnectionError,
    LLMError,
    LLMRateLimitError,
    LLMResponse,
    LLMResponseError,
    LLMTimeoutError,
    TokenUsage,
)

logger = logging.getLogger(__name__)

#: HTTP statuses that are worth retrying.
RETRYABLE_STATUS_CODES = frozenset({408, 429, 500, 502, 503, 504})

Transport = Callable[[Request, float], "tuple[int, bytes]"]
"""Injectable HTTP transport: ``(request, timeout) -> (status, body)``."""


def _default_transport(request: Request, timeout: float) -> tuple[int, bytes]:
    with urlopen(request, timeout=timeout) as response:
        return int(response.status), response.read()


class OpenAICompatibleClient:
    """Synchronous client for the OpenAI chat-completions API.

    Args:
        model: Model identifier, e.g. ``gpt-4o-mini`` or ``llama3.1:8b``.
        api_key: Bearer token. Optional for local servers such as Ollama.
        base_url: API root, e.g. ``https://api.openai.com/v1``.
        timeout: Per-request timeout in seconds.
        max_retries: Retries for transient failures (429, 5xx, network errors).
        backoff_factor: Base delay for exponential backoff between retries.
        extra_headers: Additional HTTP headers (e.g. OpenRouter attribution).
        transport: Optional transport override, primarily for tests.
    """

    def __init__(
        self,
        *,
        model: str,
        api_key: str | None = None,
        base_url: str = "https://api.openai.com/v1",
        timeout: float = 30.0,
        max_retries: int = 3,
        backoff_factor: float = 0.5,
        extra_headers: Mapping[str, str] | None = None,
        transport: Transport | None = None,
    ) -> None:
        if not model.strip():
            raise LLMConfigurationError("model must be a non-empty string")
        if not base_url.strip():
            raise LLMConfigurationError("base_url must be a non-empty string")
        if timeout <= 0:
            raise LLMConfigurationError("timeout must be greater than zero")
        if max_retries < 0:
            raise LLMConfigurationError("max_retries cannot be negative")

        self._model = model.strip()
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._max_retries = max_retries
        self._backoff_factor = max(0.0, backoff_factor)
        self._extra_headers = dict(extra_headers or {})
        self._transport = transport or _default_transport

    @property
    def model(self) -> str:
        """Identifier of the underlying model."""
        return self._model

    @property
    def endpoint(self) -> str:
        """Fully-qualified chat-completions URL."""
        return f"{self._base_url}/chat/completions"

    def complete(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float = 0.7,
        max_tokens: int = 512,
        json_mode: bool = False,
    ) -> LLMResponse:
        """Send ``messages`` to the model and return the normalized response.

        Raises:
            LLMAuthenticationError: On HTTP 401/403.
            LLMRateLimitError: When HTTP 429 persists after retries.
            LLMTimeoutError: When the request times out after retries.
            LLMConnectionError: When the host cannot be reached.
            LLMResponseError: On malformed or empty provider payloads.
            LLMError: On other exhausted transient failures.
        """
        if not messages:
            raise ValueError("messages must not be empty")

        payload: dict[str, Any] = {
            "model": self._model,
            "messages": [message.to_dict() for message in messages],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        body = json.dumps(payload).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "question-validator/2.0",
        }
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        headers.update(self._extra_headers)
        request = Request(self.endpoint, data=body, headers=headers, method="POST")

        last_error: LLMError | None = None
        attempts = self._max_retries + 1

        for attempt in range(1, attempts + 1):
            try:
                status, raw = self._transport(request, self._timeout)
            except HTTPError as exc:  # pragma: no cover - default transport only
                status, raw = exc.code, exc.read()
            except TimeoutError as exc:
                last_error = LLMTimeoutError(
                    f"LLM request to {self.endpoint} timed out after {self._timeout}s"
                )
                if attempt < attempts:
                    logger.warning("LLM timeout (attempt %d/%d); retrying", attempt, attempts)
                    self._sleep(attempt)
                    continue
                raise last_error from exc
            except URLError as exc:
                reason = getattr(exc, "reason", exc)
                if isinstance(reason, TimeoutError):
                    last_error = LLMTimeoutError(
                        f"LLM request to {self.endpoint} timed out after {self._timeout}s"
                    )
                else:
                    last_error = LLMConnectionError(
                        f"Cannot reach LLM at {self.endpoint}: {reason}"
                    )
                if attempt < attempts:
                    logger.warning(
                        "LLM connection issue (attempt %d/%d); retrying", attempt, attempts
                    )
                    self._sleep(attempt)
                    continue
                raise last_error from exc
            except OSError as exc:
                last_error = LLMConnectionError(f"Cannot reach LLM at {self.endpoint}: {exc}")
                if attempt < attempts:
                    logger.warning(
                        "LLM connection issue (attempt %d/%d); retrying", attempt, attempts
                    )
                    self._sleep(attempt)
                    continue
                raise last_error from exc

            if status == 200:
                return self._parse(raw)

            detail = self._error_detail(raw)
            if status in (401, 403):
                raise LLMAuthenticationError(f"LLM authentication failed (HTTP {status}): {detail}")
            if status == 429:
                last_error = LLMRateLimitError(f"LLM rate limit hit (HTTP 429): {detail}")
                if attempt < attempts:
                    logger.warning("LLM rate limited (attempt %d/%d); retrying", attempt, attempts)
                    self._sleep(attempt)
                    continue
                raise last_error
            if status in RETRYABLE_STATUS_CODES:
                last_error = LLMError(f"LLM request failed (HTTP {status}): {detail}")
                if attempt < attempts:
                    logger.warning(
                        "LLM HTTP %d (attempt %d/%d); retrying", status, attempt, attempts
                    )
                    self._sleep(attempt)
                    continue
                raise last_error

            raise LLMResponseError(f"LLM request failed (HTTP {status}): {detail}")

        raise last_error or LLMError("LLM request failed for an unknown reason")

    def _sleep(self, attempt: int) -> None:
        delay = min(self._backoff_factor * (2 ** (attempt - 1)), 8.0)
        if delay > 0:
            time.sleep(delay)

    def _parse(self, raw: bytes) -> LLMResponse:
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise LLMResponseError("LLM returned a non-JSON response") from exc

        if not isinstance(data, dict):
            raise LLMResponseError("LLM returned an unexpected JSON payload")

        choices = data.get("choices")
        if not isinstance(choices, list) or not choices:
            raise LLMResponseError("LLM response contains no choices")
        first = choices[0]
        if not isinstance(first, dict):
            raise LLMResponseError("LLM response contains a malformed choice")

        message = first.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise LLMResponseError("LLM returned an empty completion")

        usage_data = data.get("usage")
        usage = TokenUsage()
        if isinstance(usage_data, dict):
            usage = TokenUsage(
                prompt_tokens=_as_int(usage_data.get("prompt_tokens")),
                completion_tokens=_as_int(usage_data.get("completion_tokens")),
                total_tokens=_as_int(usage_data.get("total_tokens")),
            )

        model = data.get("model")
        return LLMResponse(
            content=content,
            model=model if isinstance(model, str) and model else self._model,
            usage=usage,
            raw=data,
        )

    @staticmethod
    def _error_detail(raw: bytes) -> str:
        text = raw.decode("utf-8", errors="replace").strip()
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            return text[:500] or "no details provided"
        if isinstance(data, dict):
            error = data.get("error")
            if isinstance(error, dict):
                message = error.get("message")
                if isinstance(message, str):
                    return message[:500]
            if isinstance(error, str):
                return error[:500]
            top_level = data.get("message")
            if isinstance(top_level, str):
                return top_level[:500]
        return text[:500]


def _as_int(value: Any) -> int:
    if isinstance(value, bool):
        return 0
    if isinstance(value, int):
        return max(0, value)
    if isinstance(value, float):
        return max(0, int(value))
    return 0
