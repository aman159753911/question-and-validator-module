"""Tests for tolerant JSON extraction from model output."""

from __future__ import annotations

import pytest

from question_validator.llm import LLMResponseError, extract_json


def test_plain_json() -> None:
    assert extract_json('{"questions": ["a"]}') == {"questions": ["a"]}


def test_markdown_fenced_json() -> None:
    text = '```json\n{"overall_score": 4}\n```'

    assert extract_json(text) == {"overall_score": 4}


def test_json_embedded_in_prose() -> None:
    text = 'Sure! Here is the result: {"questions": ["one", "two"]} Hope that helps.'

    assert extract_json(text) == {"questions": ["one", "two"]}


def test_json_array_with_braces_in_strings() -> None:
    assert extract_json('prefix [{"a": "}"}, {"b": "{"}] suffix') == [{"a": "}"}, {"b": "{"}]


@pytest.mark.parametrize("text", ["", "   ", "no json here", "{broken"])
def test_invalid_output_raises(text: str) -> None:
    with pytest.raises(LLMResponseError):
        extract_json(text)


def test_non_string_input_raises() -> None:
    with pytest.raises(LLMResponseError):
        extract_json(None)  # type: ignore[arg-type]
