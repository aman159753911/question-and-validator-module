"""Provider-agnostic LLM abstractions.

Any client implementing :class:`LLMClient` can drive the interviewer. The
built-in :class:`~question_validator.llm.openai_compatible.OpenAICompatibleClient`
speaks the OpenAI chat-completions API, which is also implemented by Groq,
Ollama, OpenRouter, Together, vLLM, LM Studio and most other providers.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol, runtime_checkable

Role = Literal["system", "user", "assistant"]


@dataclass(frozen=True, slots=True)
class ChatMessage:
    """A single chat message sent to the model."""

    role: Role
    content: str

    def to_dict(self) -> dict[str, str]:
        """Return the wire-format representation."""
        return {"role": self.role, "content": self.content}


@dataclass(frozen=True, slots=True)
class TokenUsage:
    """Token accounting reported by the provider (when available)."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


@dataclass(frozen=True, slots=True)
class LLMResponse:
    """A normalized model response."""

    content: str
    model: str
    usage: TokenUsage = field(default_factory=TokenUsage)
    raw: Mapping[str, Any] = field(default_factory=dict)


class LLMError(Exception):
    """Base class for every LLM integration failure."""


class LLMConfigurationError(LLMError):
    """Raised for invalid or incomplete provider configuration."""


class LLMAuthenticationError(LLMError):
    """Raised when the provider rejects the API key (HTTP 401/403)."""


class LLMRateLimitError(LLMError):
    """Raised when the provider keeps returning HTTP 429 after retries."""


class LLMTimeoutError(LLMError):
    """Raised when the provider does not answer within the timeout."""


class LLMConnectionError(LLMError):
    """Raised when the provider cannot be reached."""


class LLMResponseError(LLMError):
    """Raised when the provider returns an unusable payload."""


@runtime_checkable
class LLMClient(Protocol):
    """Minimal interface required by :class:`LLMInterviewer`."""

    @property
    def model(self) -> str:
        """Identifier of the underlying model."""
        ...

    def complete(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float = 0.7,
        max_tokens: int = 512,
        json_mode: bool = False,
    ) -> LLMResponse:
        """Generate a completion for ``messages``."""
        ...
