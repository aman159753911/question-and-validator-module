"""Domain models, enums and exceptions for the question validator."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4


def utc_now() -> datetime:
    """Return the current time as a timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def generate_session_id() -> str:
    """Return a collision-resistant interview session identifier."""
    return f"interview_{uuid4().hex}"


class ValidationStatus(str, Enum):
    """Outcome of validating a session's question count."""

    VALID = "valid"
    INVALID_TOO_FEW = "invalid_too_few"
    INVALID_TOO_MANY = "invalid_too_many"


class QuestionValidationError(Exception):
    """Base error raised when an interview invariant is violated."""


class InterviewCompleteError(QuestionValidationError):
    """Raised when a question is added after the interview is complete."""


class EmptyQuestionError(QuestionValidationError):
    """Raised when a blank question is submitted."""


class InvalidResponseError(QuestionValidationError):
    """Raised when an answer cannot be attached to a question."""


class DuplicateResponseError(InvalidResponseError):
    """Raised when a question is answered twice."""


@dataclass(frozen=True, slots=True)
class QuestionRecord:
    """A single question asked during an interview."""

    question_number: int
    question_text: str
    timestamp: datetime
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable representation of the question."""
        return {
            "question_number": self.question_number,
            "question_text": self.question_text,
            "timestamp": self.timestamp.isoformat(),
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True, slots=True)
class ResponseRecord:
    """A candidate's answer to a question."""

    question_number: int
    question_text: str
    response: str
    timestamp: datetime

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable representation of the response."""
        return {
            "question_number": self.question_number,
            "question_text": self.question_text,
            "response": self.response,
            "timestamp": self.timestamp.isoformat(),
        }
