"""LLM-powered interview orchestration built on the strict validator."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from .llm.base import LLMClient, LLMError, LLMResponseError
from .llm.parsing import extract_json
from .manager import InterviewManager
from .models import QuestionValidationError
from .prompts import evaluation_messages, question_generation_messages
from .question_bank import DEFAULT_QUESTION_BANK
from .validator import QuestionValidator

logger = logging.getLogger(__name__)

AnswerProvider = Callable[[str], str]

_MIN_SCORE = 1.0
_MAX_SCORE = 5.0


@dataclass(frozen=True, slots=True)
class QuestionEvaluation:
    """Score and feedback for one answered question."""

    question_number: int
    score: float
    feedback: str

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable representation."""
        return {
            "question_number": self.question_number,
            "score": self.score,
            "feedback": self.feedback,
        }


@dataclass(frozen=True, slots=True)
class EvaluationReport:
    """Structured evaluation of a completed interview."""

    overall_score: float
    summary: str
    question_evaluations: tuple[QuestionEvaluation, ...]
    model: str
    source: str = "llm"

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable representation."""
        return {
            "overall_score": self.overall_score,
            "summary": self.summary,
            "question_evaluations": [item.to_dict() for item in self.question_evaluations],
            "model": self.model,
            "source": self.source,
        }


class LLMInterviewer:
    """Generate questions with an LLM, run the interview, and evaluate answers.

    Args:
        client: Any :class:`~question_validator.llm.base.LLMClient`.
        role: Target role used in prompts.
        skills: Skills to focus the generated questions on.
        required_questions: Exact number of questions to ask (default 5).
        difficulty: ``easy``, ``medium`` or ``hard``.
        fallback_questions: Questions used when the LLM fails and ``strict`` is
            ``False``.
        strict: When ``True``, LLM or parsing failures propagate instead of
            falling back to the built-in question bank / neutral evaluation.
        manager: Optional pre-built manager (its question count is respected).
    """

    def __init__(
        self,
        client: LLMClient,
        *,
        role: str = "Software Engineer",
        skills: Sequence[str] = (),
        required_questions: int = QuestionValidator.DEFAULT_REQUIRED_QUESTION_COUNT,
        difficulty: str = "medium",
        fallback_questions: Sequence[str] | None = None,
        strict: bool = False,
        manager: InterviewManager | None = None,
    ) -> None:
        if difficulty not in {"easy", "medium", "hard"}:
            raise ValueError("difficulty must be one of: easy, medium, hard")
        self.client = client
        self.role = role
        self.skills = tuple(skills)
        self.difficulty = difficulty
        self.strict = strict
        self.manager = manager or InterviewManager(required_questions=required_questions)
        self.fallback_questions = tuple(fallback_questions or DEFAULT_QUESTION_BANK)
        self._questions: list[str] = []
        self._generation_source = "not_generated"

    @property
    def generation_source(self) -> str:
        """``"llm"``, ``"fallback"`` or ``"not_generated"``."""
        return self._generation_source

    @property
    def questions(self) -> list[str]:
        """Questions generated for this interview (empty until generated)."""
        return list(self._questions)

    def generate_questions(self) -> list[str]:
        """Generate exactly ``required_questions`` questions.

        On malformed or failed LLM output the built-in bank is used unless the
        interviewer was created with ``strict=True``.
        """
        required = self.manager.validator.required_questions
        try:
            response = self.client.complete(
                question_generation_messages(
                    role=self.role,
                    skills=self.skills,
                    count=required,
                    difficulty=self.difficulty,
                ),
                temperature=0.8,
                max_tokens=1200,
                json_mode=True,
            )
            questions = _coerce_questions(extract_json(response.content))
            if len(questions) < required:
                raise LLMResponseError(
                    f"LLM returned {len(questions)} usable questions, need {required}"
                )
            questions = questions[:required]
            self._generation_source = "llm"
        except LLMError as exc:
            if self.strict:
                raise
            logger.warning("Falling back to the built-in question bank: %s", exc)
            questions = _fallback_questions(self.fallback_questions, required)
            self._generation_source = "fallback"

        self._questions = questions
        return list(questions)

    def ask_next_question(self) -> dict[str, Any] | None:
        """Ask the next generated question, or ``None`` when complete."""
        if not self._questions:
            self.generate_questions()
        if not self.manager.can_continue():
            return None

        number = self.manager.validator.get_questions_asked() + 1
        if number > len(self._questions):
            logger.error("Questions exhausted before the interview was complete")
            return None

        question = self._questions[number - 1]
        result = self.manager.ask_question(
            question,
            {"source": self._generation_source, "generated_by": self.client.model},
        )
        return {**result, "question_text": question}

    def submit_answer(self, answer: str) -> dict[str, Any]:
        """Record an answer to the most recently asked question."""
        return self.manager.record_response(answer)

    def run(self, answer_provider: AnswerProvider) -> dict[str, Any]:
        """Run the full interview using ``answer_provider`` for candidate answers."""
        if self.manager.validator.get_questions_asked() > 0:
            raise QuestionValidationError("This interview has already started")

        if not self._questions:
            self.generate_questions()
        while True:
            item = self.ask_next_question()
            if item is None:
                break
            answer = answer_provider(item["question_text"])
            self.submit_answer(answer)

        final = self.manager.finalize_interview()
        evaluation = self.evaluate()
        return {
            "interview": final,
            "evaluation": evaluation.to_dict(),
            "question_source": self._generation_source,
            "provider_model": self.client.model,
        }

    def evaluate(self) -> EvaluationReport:
        """Evaluate the completed interview with the LLM.

        Raises:
            QuestionValidationError: If the interview is incomplete.
        """
        if not self.manager.validator.is_complete():
            raise QuestionValidationError(
                "Cannot evaluate an incomplete interview. "
                f"Asked {self.manager.validator.get_questions_asked()}/"
                f"{self.manager.validator.required_questions} questions."
            )

        transcript = self.manager.get_transcript()
        try:
            response = self.client.complete(
                evaluation_messages(role=self.role, transcript=transcript),
                temperature=0.2,
                max_tokens=1500,
                json_mode=True,
            )
            return _parse_evaluation(
                extract_json(response.content),
                expected_count=len(transcript),
                model=response.model,
            )
        except LLMError as exc:
            if self.strict:
                raise
            logger.warning("Falling back to a neutral evaluation: %s", exc)
            return _fallback_evaluation(transcript, model=self.client.model)


def _coerce_questions(data: Any) -> list[str]:
    """Normalise several plausible LLM question payloads into ``list[str]``."""
    if isinstance(data, dict):
        for key in ("questions", "items", "data"):
            if key in data:
                data = data[key]
                break
        else:
            raise LLMResponseError("LLM JSON did not contain a 'questions' key")

    if not isinstance(data, list):
        raise LLMResponseError("LLM questions payload must be a JSON array")

    questions: list[str] = []
    seen: set[str] = set()
    for item in data:
        text: str | None = None
        if isinstance(item, str):
            text = item
        elif isinstance(item, dict):
            for key in ("question", "text", "content"):
                value = item.get(key)
                if isinstance(value, str):
                    text = value
                    break
        if not text:
            continue
        cleaned = re.sub(r"^\s*\d+[.)]\s*", "", text).strip()
        key = cleaned.casefold()
        if not cleaned or key in seen:
            continue
        seen.add(key)
        questions.append(cleaned)

    if not questions:
        raise LLMResponseError("LLM returned no usable questions")
    return questions


def _parse_evaluation(data: Any, *, expected_count: int, model: str) -> EvaluationReport:
    """Validate and normalise the LLM evaluation payload."""
    if not isinstance(data, dict):
        raise LLMResponseError("LLM evaluation payload must be a JSON object")

    overall = _to_score(data.get("overall_score"))
    if overall is None:
        raise LLMResponseError("LLM evaluation is missing a numeric 'overall_score'")

    summary = data.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        summary = "No summary provided."

    raw_items = data.get("per_question")
    if raw_items is None:
        raw_items = data.get("questions")
    if not isinstance(raw_items, list) or not raw_items:
        raise LLMResponseError("LLM evaluation is missing 'per_question' entries")

    by_number: dict[int, QuestionEvaluation] = {}
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        number_value = item.get("question_number", item.get("question"))
        try:
            number = int(number_value)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            continue
        score = _to_score(item.get("score"))
        if score is None:
            continue
        feedback = item.get("feedback")
        by_number[number] = QuestionEvaluation(
            question_number=number,
            score=score,
            feedback=feedback.strip() if isinstance(feedback, str) and feedback.strip() else "",
        )

    if not by_number:
        raise LLMResponseError("LLM evaluation contained no usable question scores")

    evaluations = tuple(
        by_number.get(
            number,
            QuestionEvaluation(
                question_number=number,
                score=3.0,
                feedback="No feedback returned for this question.",
            ),
        )
        for number in range(1, expected_count + 1)
    )
    return EvaluationReport(
        overall_score=overall,
        summary=summary.strip(),
        question_evaluations=evaluations,
        model=model,
        source="llm",
    )


def _to_score(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        score = float(value)
    elif isinstance(value, str):
        match = re.search(r"-?\d+(?:\.\d+)?", value)
        if not match:
            return None
        score = float(match.group())
    else:
        return None
    return round(min(_MAX_SCORE, max(_MIN_SCORE, score)), 2)


def _fallback_questions(bank: Sequence[str], count: int) -> list[str]:
    questions = [question for question in bank if question.strip()][:count]
    while len(questions) < count:
        questions.append(
            f"Tell me about a time you demonstrated skill {len(questions) + 1} in a real project."
        )
    return questions


def _fallback_evaluation(transcript: Sequence[dict[str, Any]], *, model: str) -> EvaluationReport:
    evaluations = tuple(
        QuestionEvaluation(
            question_number=int(item["question_number"]),
            score=3.0,
            feedback="Automated evaluation unavailable; please review this answer manually.",
        )
        for item in transcript
    )
    return EvaluationReport(
        overall_score=3.0,
        summary=(
            "Automated evaluation was unavailable, so a neutral score was assigned. "
            "Please review the transcript manually."
        ),
        question_evaluations=evaluations,
        model=model,
        source="fallback",
    )
