"""Tests for LLM configuration and provider presets."""

from __future__ import annotations

import pytest

from question_validator.llm import (
    DEFAULT_PROVIDER,
    PROVIDER_PRESETS,
    LLMConfig,
    LLMConfigurationError,
    MockLLMClient,
    OpenAICompatibleClient,
    build_client,
)


def test_default_provider_is_openai() -> None:
    assert DEFAULT_PROVIDER == "openai"
    assert "openai" in PROVIDER_PRESETS


def test_from_env_uses_provider_presets() -> None:
    config = LLMConfig.from_env({"LLM_PROVIDER": "openai", "LLM_API_KEY": "sk-test"})

    assert config.provider == "openai"
    assert config.model == "gpt-4o-mini"
    assert config.base_url == "https://api.openai.com/v1"
    assert config.api_key == "sk-test"


def test_from_env_requires_api_key_for_hosted_providers() -> None:
    with pytest.raises(LLMConfigurationError, match="requires an API key"):
        LLMConfig.from_env({"LLM_PROVIDER": "openai"})


def test_provider_specific_api_key_variable_is_accepted() -> None:
    config = LLMConfig.from_env({"LLM_PROVIDER": "openai", "OPENAI_API_KEY": "sk-openai"})

    assert config.api_key == "sk-openai"


def test_explicit_llm_api_key_takes_precedence() -> None:
    config = LLMConfig.from_env(
        {"LLM_PROVIDER": "openai", "LLM_API_KEY": "sk-explicit", "OPENAI_API_KEY": "sk-fallback"}
    )

    assert config.api_key == "sk-explicit"


def test_ollama_needs_no_api_key() -> None:
    config = LLMConfig.from_env({"LLM_PROVIDER": "ollama"})

    assert config.base_url == "http://localhost:11434/v1"
    assert config.model == "llama3.1:8b"
    assert config.api_key is None


def test_mock_provider_works_without_base_url() -> None:
    config = LLMConfig.from_env({"LLM_PROVIDER": "mock"})

    assert config.model == "mock-1"
    assert isinstance(build_client(config), MockLLMClient)


def test_custom_provider_requires_base_url() -> None:
    with pytest.raises(LLMConfigurationError, match="LLM_BASE_URL"):
        LLMConfig.from_env({"LLM_PROVIDER": "custom", "LLM_MODEL": "local-model"})


def test_custom_provider_accepts_base_url() -> None:
    config = LLMConfig.from_env(
        {
            "LLM_PROVIDER": "custom",
            "LLM_MODEL": "local-model",
            "LLM_BASE_URL": "http://localhost:8000/v1",
        }
    )

    client = build_client(config)
    assert isinstance(client, OpenAICompatibleClient)
    assert client.endpoint == "http://localhost:8000/v1/chat/completions"


def test_unknown_provider_is_rejected() -> None:
    with pytest.raises(LLMConfigurationError, match="Unknown LLM_PROVIDER"):
        LLMConfig.from_env({"LLM_PROVIDER": "definitely-not-real"})


@pytest.mark.parametrize(
    ("key", "value"),
    [("LLM_TIMEOUT", "soon"), ("LLM_MAX_RETRIES", "many"), ("LLM_MAX_TOKENS", "lots")],
)
def test_invalid_numeric_env_values_are_rejected(key: str, value: str) -> None:
    env = {"LLM_PROVIDER": "openai", "LLM_API_KEY": "sk-test", key: value}

    with pytest.raises(LLMConfigurationError, match=key):
        LLMConfig.from_env(env)


@pytest.mark.parametrize(
    "overrides",
    [
        {"timeout": 0},
        {"max_retries": -1},
        {"temperature": 3.0},
        {"max_tokens": 0},
        {"model": ""},
    ],
)
def test_invalid_config_values_are_rejected(overrides: dict[str, object]) -> None:
    base = LLMConfig(provider="openai", model="gpt-4o-mini", api_key="sk-test")

    with pytest.raises(LLMConfigurationError):
        base.with_overrides(**overrides)


def test_with_overrides_returns_a_new_config() -> None:
    base = LLMConfig(provider="openai", model="gpt-4o-mini", api_key="sk-test")
    updated = base.with_overrides(model="gpt-4.1-mini", temperature=0.2)

    assert updated.model == "gpt-4.1-mini"
    assert updated.temperature == 0.2
    assert base.model == "gpt-4o-mini"


def test_build_client_for_openai() -> None:
    config = LLMConfig(provider="openai", model="gpt-4o-mini", api_key="sk-test")
    client = build_client(config)

    assert isinstance(client, OpenAICompatibleClient)
    assert client.model == "gpt-4o-mini"
