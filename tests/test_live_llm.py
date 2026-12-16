"""Live provider smoke test.

Skipped by default. Run explicitly with credentials::

    LLM_PROVIDER=openai LLM_MODEL=gpt-4o-mini LLM_API_KEY=sk-... \
        pytest -m live -v

The GitHub Actions ``live-llm`` job runs this when the ``LLM_API_KEY`` secret
(or a local Ollama server) is configured.
"""

from __future__ import annotations

import os

import pytest

from question_validator.llm import ChatMessage, LLMConfig, build_client

pytestmark = pytest.mark.live


@pytest.fixture(scope="module")
def live_config() -> LLMConfig:
    provider = os.getenv("LLM_PROVIDER", "openai").lower()
    if provider != "ollama" and not os.getenv("LLM_API_KEY"):
        pytest.skip("LLM_API_KEY is not set; skipping live LLM smoke test")
    return LLMConfig.from_env()


def test_live_completion(live_config: LLMConfig) -> None:
    client = build_client(live_config)

    response = client.complete(
        [
            ChatMessage(
                role="user",
                content="Reply with exactly one word: ready",
            )
        ],
        temperature=0.0,
        max_tokens=16,
    )

    assert response.content.strip()
    assert response.model


def test_live_json_mode(live_config: LLMConfig) -> None:
    client = build_client(live_config)

    response = client.complete(
        [
            ChatMessage(role="system", content="You only return JSON."),
            ChatMessage(role="user", content='Return {"status": "ok"} as JSON.'),
        ],
        temperature=0.0,
        max_tokens=32,
        json_mode=True,
    )

    assert "ok" in response.content.lower()
