"""JSON parsing helpers for model output."""

from __future__ import annotations

import json
from typing import Any

from .base import LLMResponseError


def extract_json(text: str) -> Any:
    """Extract the first JSON value from ``text``.

    Models frequently wrap JSON in Markdown fences or add prose around it, so
    this helper tolerates both before giving up.

    Raises:
        LLMResponseError: If no valid JSON value can be found.
    """
    if not isinstance(text, str) or not text.strip():
        raise LLMResponseError("Model returned an empty response")

    candidate = text.strip()
    if candidate.startswith("```"):
        candidate = _strip_fences(candidate)

    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        pass

    decoder = json.JSONDecoder()
    for index, char in enumerate(candidate):
        if char not in "{[":
            continue
        try:
            value, _ = decoder.raw_decode(candidate[index:])
        except json.JSONDecodeError:
            continue
        return value

    raise LLMResponseError("Model response did not contain valid JSON")


def _strip_fences(text: str) -> str:
    lines = text.splitlines()
    if lines and lines[0].strip().startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]
    return "\n".join(lines).strip()
