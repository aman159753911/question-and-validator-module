"""Configuration and provider presets for LLM access."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, replace

from .base import LLMClient, LLMConfigurationError


@dataclass(frozen=True, slots=True)
class ProviderPreset:
    """Connection defaults for a well-known OpenAI-compatible provider."""

    base_url: str | None
    default_model: str | None
    requires_api_key: bool


#: Providers known to expose an OpenAI-compatible ``/chat/completions`` endpoint.
PROVIDER_PRESETS: dict[str, ProviderPreset] = {
    "openai": ProviderPreset(
        base_url="https://api.openai.com/v1",
        default_model="gpt-4o-mini",
        requires_api_key=True,
    ),
    "groq": ProviderPreset(
        base_url="https://api.groq.com/openai/v1",
        default_model="llama-3.3-70b-versatile",
        requires_api_key=True,
    ),
    "openrouter": ProviderPreset(
        base_url="https://openrouter.ai/api/v1",
        default_model="openai/gpt-4o-mini",
        requires_api_key=True,
    ),
    # Local Ollama exposes an OpenAI-compatible endpoint and needs no key.
    "ollama": ProviderPreset(
        base_url="http://localhost:11434/v1",
        default_model="llama3.1:8b",
        requires_api_key=False,
    ),
    # Deterministic offline client used by tests, demos and CI.
    "mock": ProviderPreset(base_url=None, default_model="mock-1", requires_api_key=False),
    # Any other OpenAI-compatible server (vLLM, LM Studio, Azure gateway...).
    "custom": ProviderPreset(base_url=None, default_model=None, requires_api_key=False),
}

DEFAULT_PROVIDER = "openai"

#: Conventional provider-specific key variables accepted as fallbacks.
PROVIDER_API_KEY_ENV: dict[str, str] = {
    "openai": "OPENAI_API_KEY",
    "groq": "GROQ_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
}


@dataclass(frozen=True, slots=True)
class LLMConfig:
    """Validated configuration for building an LLM client."""

    provider: str = DEFAULT_PROVIDER
    model: str = "gpt-4o-mini"
    base_url: str = "https://api.openai.com/v1"
    api_key: str | None = None
    timeout: float = 30.0
    max_retries: int = 3
    temperature: float = 0.7
    max_tokens: int = 800

    def __post_init__(self) -> None:
        provider = self.provider.lower()
        if provider not in PROVIDER_PRESETS:
            raise LLMConfigurationError(
                f"Unknown provider {self.provider!r}. "
                f"Choose one of: {', '.join(sorted(PROVIDER_PRESETS))}"
            )
        if not self.model:
            raise LLMConfigurationError("model must be a non-empty string")
        if not self.base_url and provider != "mock":
            raise LLMConfigurationError("base_url is required for non-mock providers")
        if self.timeout <= 0:
            raise LLMConfigurationError("timeout must be greater than zero")
        if self.max_retries < 0:
            raise LLMConfigurationError("max_retries cannot be negative")
        if not 0 <= self.temperature <= 2:
            raise LLMConfigurationError("temperature must be between 0 and 2")
        if self.max_tokens < 1:
            raise LLMConfigurationError("max_tokens must be at least 1")
        preset = PROVIDER_PRESETS[provider]
        if preset.requires_api_key and not self.api_key:
            raise LLMConfigurationError(
                f"provider {provider!r} requires an API key. Set LLM_API_KEY (or pass --api-key)."
            )

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> LLMConfig:
        """Build a configuration from environment variables.

        Recognised variables: ``LLM_PROVIDER``, ``LLM_MODEL``, ``LLM_API_KEY``,
        ``LLM_BASE_URL``, ``LLM_TIMEOUT``, ``LLM_MAX_RETRIES``,
        ``LLM_TEMPERATURE`` and ``LLM_MAX_TOKENS``.
        """
        source = os.environ if env is None else env
        provider = source.get("LLM_PROVIDER", DEFAULT_PROVIDER).strip().lower()
        preset = PROVIDER_PRESETS.get(provider)
        if preset is None:
            raise LLMConfigurationError(
                f"Unknown LLM_PROVIDER {provider!r}. "
                f"Choose one of: {', '.join(sorted(PROVIDER_PRESETS))}"
            )

        model = source.get("LLM_MODEL") or preset.default_model
        base_url = source.get("LLM_BASE_URL") or preset.base_url
        if not model:
            raise LLMConfigurationError("LLM_MODEL is required for this provider")
        if not base_url:
            if provider == "mock":
                base_url = "mock://local"
            else:
                raise LLMConfigurationError("LLM_BASE_URL is required for this provider")

        return cls(
            provider=provider,
            model=model,
            base_url=base_url,
            api_key=source.get("LLM_API_KEY")
            or source.get(PROVIDER_API_KEY_ENV.get(provider, ""))
            or None,
            timeout=_as_float(source, "LLM_TIMEOUT", 30.0),
            max_retries=_as_int(source, "LLM_MAX_RETRIES", 3),
            temperature=_as_float(source, "LLM_TEMPERATURE", 0.7),
            max_tokens=_as_int(source, "LLM_MAX_TOKENS", 800),
        )

    def with_overrides(self, **overrides: object) -> LLMConfig:
        """Return a copy of this configuration with the given fields replaced."""
        return replace(self, **overrides)  # type: ignore[arg-type]


def _as_float(env: Mapping[str, str], key: str, default: float) -> float:
    raw = env.get(key)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw)
    except ValueError as exc:
        raise LLMConfigurationError(f"{key} must be a number, got {raw!r}") from exc


def _as_int(env: Mapping[str, str], key: str, default: int) -> int:
    raw = env.get(key)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise LLMConfigurationError(f"{key} must be an integer, got {raw!r}") from exc


def build_client(config: LLMConfig) -> LLMClient:
    """Instantiate the client matching ``config.provider``."""
    if config.provider == "mock":
        from .mock import MockLLMClient

        return MockLLMClient(model=config.model)

    from .openai_compatible import OpenAICompatibleClient

    return OpenAICompatibleClient(
        model=config.model,
        api_key=config.api_key,
        base_url=config.base_url,
        timeout=config.timeout,
        max_retries=config.max_retries,
    )
