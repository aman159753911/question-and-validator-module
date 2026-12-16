"""LLM integration layer.

Public surface::

    from question_validator.llm import (
        LLMConfig, ChatMessage, LLMResponse, build_client, MockLLMClient,
    )
"""

from __future__ import annotations

from .base import (
    ChatMessage,
    LLMAuthenticationError,
    LLMClient,
    LLMConfigurationError,
    LLMConnectionError,
    LLMError,
    LLMRateLimitError,
    LLMResponse,
    LLMResponseError,
    LLMTimeoutError,
    TokenUsage,
)
from .config import (
    DEFAULT_PROVIDER,
    PROVIDER_PRESETS,
    LLMConfig,
    ProviderPreset,
    build_client,
)
from .mock import MockLLMClient
from .openai_compatible import OpenAICompatibleClient
from .parsing import extract_json

__all__ = [
    "DEFAULT_PROVIDER",
    "PROVIDER_PRESETS",
    "ChatMessage",
    "LLMAuthenticationError",
    "LLMClient",
    "LLMConfig",
    "LLMConfigurationError",
    "LLMConnectionError",
    "LLMError",
    "LLMRateLimitError",
    "LLMResponse",
    "LLMResponseError",
    "LLMTimeoutError",
    "MockLLMClient",
    "OpenAICompatibleClient",
    "ProviderPreset",
    "TokenUsage",
    "build_client",
    "extract_json",
]
