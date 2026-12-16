"""Strict question-count tracking for interview sessions."""

from __future__ import annotations

import logging
import threading
from typing import Any

from .models import (
    EmptyQuestionError,
    InterviewCompleteError,
    QuestionRecord,
    QuestionValidationError,
    ValidationStatus,
    generate_session_id,
    utc_now,
)

logger = logging.getLogger(__name__)


class QuestionValidator:
    """Track questions for one interview and enforce an exact question count.

    The validator is safe to share between threads: all reads and mutations are
    guarded by a re-entrant lock.
    """

    DEFAULT_REQUIRED_QUESTION_COUNT = 5
    #: Retained for backwards compatibility; prefer ``required_questions``.
    REQUIRED_QUESTION_COUNT = DEFAULT_REQUIRED_QUESTION_COUNT

    def __init__(
        self,
        session_id: str | None = None,
        *,
        required_questions: int = DEFAULT_REQUIRED_QUESTION_COUNT,
    ) -> None:
        if required_questions < 1:
            raise ValueError("required_questions must be at least 1")
        self.session_id = session_id or generate_session_id()
        self._required_questions = required_questions
        self._questions: list[QuestionRecord] = []
        self._start_time = utc_now()
        self._lock = threading.RLock()

    @property
    def required_questions(self) -> int:
        """Number of questions that must be asked to complete the interview."""
        return self._required_questions

    def can_ask_question(self) -> bool:
        """Return ``True`` while the interview still needs questions."""
        with self._lock:
            return len(self._questions) < self._required_questions

    def get_remaining_questions(self) -> int:
        """Return how many questions are still required."""
        with self._lock:
            return max(0, self._required_questions - len(self._questions))

    def get_questions_asked(self) -> int:
        """Return the number of questions asked so far."""
        with self._lock:
            return len(self._questions)

    def add_question(self, question: str, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        """Add a question to the session.

        Args:
            question: The question text. Leading/trailing whitespace is stripped.
            metadata: Optional JSON-serialisable metadata (category, difficulty...).

        Returns:
            A dict with ``success``, ``question_number``, ``remaining`` and
            ``is_complete`` keys.

        Raises:
            EmptyQuestionError: If ``question`` is blank.
            InterviewCompleteError: If the interview already has all questions.
        """
        text = question.strip() if isinstance(question, str) else ""
        if not text:
            raise EmptyQuestionError("Question cannot be empty")

        with self._lock:
            asked = len(self._questions)
            if asked >= self._required_questions:
                # Preserve the historical error wording used by downstream code.
                raise InterviewCompleteError(
                    f"Interview already complete. Cannot ask more questions. "
                    f"Already asked {self._required_questions} questions."
                )
            record = QuestionRecord(
                question_number=asked + 1,
                question_text=text,
                timestamp=utc_now(),
                metadata=dict(metadata or {}),
            )
            self._questions.append(record)
            remaining = self._required_questions - len(self._questions)
            logger.debug(
                "session=%s added question %d (%d remaining)",
                self.session_id,
                record.question_number,
                remaining,
            )
            return {
                "success": True,
                "question_number": record.question_number,
                "remaining": remaining,
                "is_complete": remaining == 0,
            }

    def validate_session(self) -> ValidationStatus:
        """Return the validation status for the current question count."""
        with self._lock:
            count = len(self._questions)
        if count == self._required_questions:
            return ValidationStatus.VALID
        if count < self._required_questions:
            return ValidationStatus.INVALID_TOO_FEW
        return ValidationStatus.INVALID_TOO_MANY

    def is_complete(self) -> bool:
        """Return ``True`` when exactly the required number of questions was asked."""
        with self._lock:
            return len(self._questions) == self._required_questions

    def force_complete(self) -> bool:
        """Deprecated alias that reports whether the interview is complete."""
        return self.is_complete()

    def get_session_summary(self) -> dict[str, Any]:
        """Return a JSON-serialisable summary of the session."""
        status = self.validate_session()
        with self._lock:
            questions = [record.to_dict() for record in self._questions]
            started = self._start_time
            asked = len(self._questions)
        return {
            "session_id": self.session_id,
            "required_questions": self._required_questions,
            "questions_asked": asked,
            "questions_remaining": max(0, self._required_questions - asked),
            "is_complete": asked == self._required_questions,
            "validation_status": status.value,
            "is_valid": status is ValidationStatus.VALID,
            "start_time": started.isoformat(),
            "duration_seconds": round((utc_now() - started).total_seconds(), 3),
            "questions": questions,
        }

    def reset_session(self) -> None:
        """Clear all state and start a new session with a fresh identifier."""
        with self._lock:
            self._questions.clear()
            self.session_id = generate_session_id()
            self._start_time = utc_now()

    def get_question_list(self) -> list[str]:
        """Return the text of every question asked, in order."""
        with self._lock:
            return [record.question_text for record in self._questions]

    def get_question_records(self) -> list[dict[str, Any]]:
        """Return a copy of the question records as plain dictionaries."""
        with self._lock:
            return [record.to_dict() for record in self._questions]

    def get_question(self, question_number: int) -> QuestionRecord | None:
        """Return the question with ``question_number`` (1-based), if any."""
        with self._lock:
            if 1 <= question_number <= len(self._questions):
                return self._questions[question_number - 1]
            return None


def validate_question_count(
    questions: list[str],
    *,
    required_questions: int = QuestionValidator.DEFAULT_REQUIRED_QUESTION_COUNT,
) -> dict[str, Any]:
    """Validate a plain list of questions against the required count.

    This is a convenience wrapper for callers that do not need a live session.
    """
    validator = QuestionValidator(required_questions=required_questions)
    try:
        for question in questions:
            validator.add_question(question)
    except QuestionValidationError as exc:
        return {
            "valid": False,
            "error": str(exc),
            "questions_count": len(questions),
            "required_count": required_questions,
            "status": "invalid",
        }

    status = validator.validate_session()
    return {
        "valid": status is ValidationStatus.VALID,
        "questions_count": len(questions),
        "required_count": required_questions,
        "status": status.value,
    }
