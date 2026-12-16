"""Deterministic offline LLM client for tests, demos and CI."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Sequence

from ..question_bank import DEFAULT_QUESTION_BANK
from .base import ChatMessage, LLMResponse, TokenUsage

Handler = Callable[[Sequence[ChatMessage]], str]


class MockLLMClient:
    """An in-memory :class:`~question_validator.llm.base.LLMClient` implementation.

    By default it understands the prompts produced by
    :mod:`question_validator.prompts` and returns deterministic JSON. Tests can
    instead queue canned responses or supply a custom handler.

    Args:
        model: Value reported as the model name.
        responses: Optional queue of responses returned in order.
        handler: Optional callable used when the queue is empty.
    """

    def __init__(
        self,
        *,
        model: str = "mock-1",
        responses: Sequence[str] | None = None,
        handler: Handler | None = None,
    ) -> None:
        self._model = model
        self._queue: list[str] = list(responses or [])
        self._handler = handler
        self.calls: list[list[ChatMessage]] = []

    @property
    def model(self) -> str:
        """Identifier of the mock model."""
        return self._model

    def complete(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float = 0.7,
        max_tokens: int = 512,
        json_mode: bool = False,
    ) -> LLMResponse:
        """Return the next queued response, or a deterministic default."""
        del temperature, max_tokens  # part of the protocol; unused offline
        self.calls.append(list(messages))

        if self._queue:
            content = self._queue.pop(0)
        elif self._handler is not None:
            content = self._handler(messages)
        else:
            content = self._default_response(messages)

        return LLMResponse(
            content=content,
            model=self._model,
            usage=TokenUsage(prompt_tokens=1, completion_tokens=1, total_tokens=2),
            raw={"mock": True, "json_mode": json_mode},
        )

    @staticmethod
    def _default_response(messages: Sequence[ChatMessage]) -> str:
        text = "\n".join(message.content for message in messages)

        if "TASK: GENERATE_QUESTIONS" in text:
            count = _extract_int(text, r"NUMBER_OF_QUESTIONS:\s*(\d+)", 5)
            questions = _bank(count)
            return json.dumps({"questions": questions})

        if "TASK: EVALUATE_INTERVIEW" in text:
            numbers = [int(n) for n in re.findall(r"^Q(\d+):", text, flags=re.MULTILINE)]
            if not numbers:
                count = _extract_int(text, r"QUESTION_COUNT:\s*(\d+)", 0)
                numbers = list(range(1, count + 1))
            return json.dumps(
                {
                    "overall_score": 4.0,
                    "summary": "Mock evaluation: answers were relevant and well structured.",
                    "per_question": [
                        {
                            "question_number": number,
                            "score": 4,
                            "feedback": f"Mock feedback for question {number}.",
                        }
                        for number in numbers
                    ],
                }
            )

        return "Mock response."


def _bank(count: int) -> list[str]:
    if count <= len(DEFAULT_QUESTION_BANK):
        return list(DEFAULT_QUESTION_BANK[:count])
    questions = list(DEFAULT_QUESTION_BANK)
    while len(questions) < count:
        questions.append(
            f"Follow-up question {len(questions) + 1}: tell me more about your experience."
        )
    return questions[:count]


def _extract_int(text: str, pattern: str, default: int) -> int:
    match = re.search(pattern, text)
    return int(match.group(1)) if match else default
