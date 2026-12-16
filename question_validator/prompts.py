"""Prompt templates used to drive the interview LLM.

The ``TASK:`` markers are part of the contract with the mock client and make
prompts easy to assert on in tests.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from .llm.base import ChatMessage

QUESTION_GENERATION_SYSTEM = """\
You are an expert technical interviewer. You write fair, role-relevant interview
questions that reveal how a candidate thinks. Avoid trivia and personal or
protected characteristics. Return only valid JSON."""

QUESTION_GENERATION_TEMPLATE = """\
TASK: GENERATE_QUESTIONS
NUMBER_OF_QUESTIONS: {count}
ROLE: {role}
SKILLS: {skills}
DIFFICULTY: {difficulty}

Write exactly {count} distinct interview questions for this role.
Return JSON of the form: {{"questions": ["question 1", "question 2", ...]}}
Do not include numbering, commentary or Markdown fences."""

EVALUATION_SYSTEM = """\
You are a calibrated interview evaluator. Score each answer on a 1-5 scale
(1 = poor, 5 = excellent), citing concrete evidence from the answer. Be
constructive and concise. Return only valid JSON."""

EVALUATION_TEMPLATE = """\
TASK: EVALUATE_INTERVIEW
ROLE: {role}
QUESTION_COUNT: {question_count}

TRANSCRIPT:
{transcript}

Return JSON of the form:
{{
  "overall_score": 1-5,
  "summary": "two or three sentences",
  "per_question": [
    {{"question_number": 1, "score": 1-5, "feedback": "specific feedback"}}
  ]
}}
Include one entry per question number in the transcript."""


def question_generation_messages(
    *,
    role: str,
    skills: Sequence[str],
    count: int,
    difficulty: str = "medium",
) -> list[ChatMessage]:
    """Build the chat messages that request ``count`` interview questions."""
    user = QUESTION_GENERATION_TEMPLATE.format(
        count=count,
        role=role.strip() or "Software Engineer",
        skills=", ".join(skill.strip() for skill in skills if skill.strip()) or "general",
        difficulty=difficulty,
    )
    return [
        ChatMessage(role="system", content=QUESTION_GENERATION_SYSTEM),
        ChatMessage(role="user", content=user),
    ]


def evaluation_messages(
    *,
    role: str,
    transcript: Sequence[dict[str, Any]],
) -> list[ChatMessage]:
    """Build the chat messages that request a structured evaluation."""
    lines: list[str] = []
    for item in transcript:
        number = item["question_number"]
        lines.append(f"Q{number}: {item['question_text']}")
        answer = item.get("response")
        lines.append(f"A{number}: {answer if answer else '(no answer provided)'}")
    user = EVALUATION_TEMPLATE.format(
        role=role.strip() or "Software Engineer",
        question_count=len(transcript),
        transcript="\n".join(lines),
    )
    return [
        ChatMessage(role="system", content=EVALUATION_SYSTEM),
        ChatMessage(role="user", content=user),
    ]
