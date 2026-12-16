"""Tests for InterviewManager response handling and finalization."""

from __future__ import annotations

import pytest

from question_validator import (
    DuplicateResponseError,
    InterviewManager,
    InvalidResponseError,
    QuestionValidationError,
    create_interview_session,
)


def _complete(manager: InterviewManager) -> None:
    for number in range(1, 6):
        manager.ask_question(f"Question {number}?")
        manager.record_response(f"Answer {number}")


def test_ask_question_returns_session_context() -> None:
    manager = InterviewManager("session-1")
    result = manager.ask_question("Why this role?", {"category": "motivation"})

    assert result["success"] is True
    assert result["question_number"] == 1
    assert result["remaining"] == 4
    assert result["session_id"] == "session-1"
    assert result["question_text"] == "Why this role?"


def test_record_response_defaults_to_latest_question() -> None:
    manager = InterviewManager()
    manager.ask_question("First?")
    manager.ask_question("Second?")

    record = manager.record_response("My answer")

    assert record["question_number"] == 2
    assert record["question_text"] == "Second?"
    assert manager.get_responses()[0]["response"] == "My answer"


def test_response_requires_a_question() -> None:
    with pytest.raises(InvalidResponseError, match="before a question"):
        InterviewManager().record_response("orphan answer")


@pytest.mark.parametrize("answer", ["", "   "])
def test_empty_response_is_rejected(answer: str) -> None:
    manager = InterviewManager()
    manager.ask_question("Q1?")

    with pytest.raises(InvalidResponseError, match="cannot be empty"):
        manager.record_response(answer)


def test_question_number_must_be_in_range() -> None:
    manager = InterviewManager()
    manager.ask_question("Q1?")

    with pytest.raises(InvalidResponseError, match="between 1 and 1"):
        manager.record_response("answer", question_number=2)
    with pytest.raises(InvalidResponseError, match="between 1 and 1"):
        manager.record_response("answer", question_number=0)


def test_duplicate_responses_are_rejected() -> None:
    manager = InterviewManager()
    manager.ask_question("Q1?")
    manager.record_response("first answer")

    with pytest.raises(DuplicateResponseError):
        manager.record_response("second answer", question_number=1)


def test_transcript_pairs_questions_and_answers() -> None:
    manager = InterviewManager()
    manager.ask_question("Q1?")
    manager.ask_question("Q2?")
    manager.record_response("A1", question_number=1)

    transcript = manager.get_transcript()

    assert transcript[0]["response"] == "A1"
    assert transcript[1]["response"] is None
    assert transcript[0]["question_text"] == "Q1?"


def test_get_responses_returns_a_copy() -> None:
    manager = InterviewManager()
    manager.ask_question("Q1?")
    manager.record_response("A1")

    manager.get_responses()[0]["response"] = "tampered"

    assert manager.get_responses()[0]["response"] == "A1"


def test_finalize_requires_completion() -> None:
    manager = InterviewManager()
    manager.ask_question("Only question?")

    with pytest.raises(QuestionValidationError, match="incomplete"):
        manager.finalize_interview()


def test_finalize_returns_full_transcript() -> None:
    manager = InterviewManager()
    _complete(manager)

    result = manager.finalize_interview()

    assert result["completion_status"] == "complete"
    assert len(result["responses"]) == 5
    assert len(result["transcript"]) == 5
    assert result["transcript"][4]["response"] == "Answer 5"
    assert result["session_summary"]["validation_status"] == "valid"
    assert result["finalized_at"].endswith("+00:00")


def test_status_reports_progress() -> None:
    manager = InterviewManager()
    manager.ask_question("Q1?")
    manager.record_response("A1")

    status = manager.get_status()

    assert status["questions_asked"] == 1
    assert status["questions_remaining"] == 4
    assert status["responses_recorded"] == 1
    assert status["can_continue"] is True
    assert status["must_continue"] is True
    assert status["is_complete"] is False


def test_create_interview_session_factory() -> None:
    session = create_interview_session("abc", required_questions=2)

    assert session.validator.session_id == "abc"
    assert session.validator.required_questions == 2
