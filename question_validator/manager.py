"""High-level interview orchestration on top of :class:`QuestionValidator`."""

from __future__ import annotations

from typing import Any

from .models import (
    DuplicateResponseError,
    InvalidResponseError,
    QuestionValidationError,
    ResponseRecord,
    utc_now,
)
from .validator import QuestionValidator


class InterviewManager:
    """Conduct an interview while enforcing the question-count contract.

    The manager owns the questions (through a :class:`QuestionValidator`) and the
    candidate responses, and guarantees that each question is answered at most
    once.
    """

    def __init__(
        self,
        session_id: str | None = None,
        *,
        required_questions: int = QuestionValidator.DEFAULT_REQUIRED_QUESTION_COUNT,
    ) -> None:
        self.validator = QuestionValidator(session_id, required_questions=required_questions)
        # Plain dicts keep the public shape stable for existing consumers.
        self._responses: list[dict[str, Any]] = []

    def ask_question(self, question: str, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        """Ask a question, subject to the strict question limit."""
        result = self.validator.add_question(question, metadata)
        return {
            **result,
            "session_id": self.validator.session_id,
            "question_text": question.strip(),
        }

    def record_response(self, response: str, question_number: int | None = None) -> dict[str, Any]:
        """Record a candidate's answer to a question.

        Args:
            response: The candidate's answer. Must be non-empty.
            question_number: 1-based question number. Defaults to the most
                recently asked question.

        Raises:
            InvalidResponseError: If no question exists, the number is out of
                range, or the answer is blank.
            DuplicateResponseError: If the question was already answered.
        """
        text = response.strip() if isinstance(response, str) else ""
        if not text:
            raise InvalidResponseError("Response cannot be empty")

        asked = self.validator.get_questions_asked()
        if asked == 0:
            raise InvalidResponseError("Cannot record a response before a question has been asked")

        number = asked if question_number is None else question_number
        if not isinstance(number, int) or not 1 <= number <= asked:
            raise InvalidResponseError(
                f"question_number must be between 1 and {asked}, got {number!r}"
            )
        if any(item["question_number"] == number for item in self._responses):
            raise DuplicateResponseError(f"Question {number} has already been answered")

        question = self.validator.get_question(number)
        if question is None:  # pragma: no cover - guarded by the range check above
            raise InvalidResponseError(f"Question {number} does not exist")
        record = ResponseRecord(
            question_number=number,
            question_text=question.question_text,
            response=text,
            timestamp=utc_now(),
        )
        data = record.to_dict()
        self._responses.append(data)
        return data

    def get_responses(self) -> list[dict[str, Any]]:
        """Return a copy of the recorded responses."""
        return [dict(item) for item in self._responses]

    def get_transcript(self) -> list[dict[str, Any]]:
        """Return questions paired with their answers (if any)."""
        responses = {item["question_number"]: item for item in self._responses}
        transcript: list[dict[str, Any]] = []
        for question in self.validator.get_question_records():
            number = question["question_number"]
            answer = responses.get(number)
            transcript.append(
                {
                    "question_number": number,
                    "question_text": question["question_text"],
                    "metadata": question["metadata"],
                    "response": answer["response"] if answer else None,
                }
            )
        return transcript

    def can_continue(self) -> bool:
        """Return ``True`` if another question may be asked."""
        return self.validator.can_ask_question()

    def must_continue(self) -> bool:
        """Return ``True`` until the required number of questions has been asked."""
        return not self.validator.is_complete()

    def finalize_interview(self) -> dict[str, Any]:
        """Finalize the interview and return the full transcript.

        Raises:
            QuestionValidationError: If the interview is not complete.
        """
        if not self.validator.is_complete():
            raise QuestionValidationError(
                f"Cannot finalize incomplete interview. "
                f"Asked {self.validator.get_questions_asked()}/"
                f"{self.validator.required_questions} questions."
            )

        return {
            "session_summary": self.validator.get_session_summary(),
            "responses": self.get_responses(),
            "transcript": self.get_transcript(),
            "completion_status": "complete",
            "finalized_at": utc_now().isoformat(),
        }

    def get_status(self) -> dict[str, Any]:
        """Return the current interview status."""
        return {
            "session_id": self.validator.session_id,
            "questions_asked": self.validator.get_questions_asked(),
            "questions_remaining": self.validator.get_remaining_questions(),
            "required_questions": self.validator.required_questions,
            "responses_recorded": len(self._responses),
            "can_continue": self.can_continue(),
            "must_continue": self.must_continue(),
            "is_complete": self.validator.is_complete(),
        }


def create_interview_session(
    session_id: str | None = None,
    *,
    required_questions: int = QuestionValidator.DEFAULT_REQUIRED_QUESTION_COUNT,
) -> InterviewManager:
    """Create a new :class:`InterviewManager` session."""
    return InterviewManager(session_id, required_questions=required_questions)
