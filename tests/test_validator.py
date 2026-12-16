"""Tests for the strict question validator."""

from __future__ import annotations

import threading

import pytest

from question_validator import (
    EmptyQuestionError,
    InterviewCompleteError,
    QuestionValidator,
    ValidationStatus,
    validate_question_count,
)


def test_initial_state() -> None:
    validator = QuestionValidator()

    assert validator.get_questions_asked() == 0
    assert validator.get_remaining_questions() == 5
    assert validator.can_ask_question()
    assert not validator.is_complete()
    assert validator.validate_session() is ValidationStatus.INVALID_TOO_FEW


def test_add_question_returns_progress() -> None:
    result = QuestionValidator().add_question("Tell me about yourself.")

    assert result == {
        "success": True,
        "question_number": 1,
        "remaining": 4,
        "is_complete": False,
    }


def test_exactly_five_questions_completes_session() -> None:
    validator = QuestionValidator()
    for number in range(1, 6):
        result = validator.add_question(f"Question {number}?")
        assert result["remaining"] == 5 - number

    assert validator.is_complete()
    assert validator.validate_session() is ValidationStatus.VALID
    assert validator.get_remaining_questions() == 0
    assert not validator.can_ask_question()


def test_sixth_question_is_rejected() -> None:
    validator = QuestionValidator()
    for number in range(1, 6):
        validator.add_question(f"Question {number}?")

    with pytest.raises(InterviewCompleteError, match="already complete"):
        validator.add_question("Question 6?")


@pytest.mark.parametrize("question", ["", "   ", "\n\t"])
def test_blank_questions_are_rejected(question: str) -> None:
    with pytest.raises(EmptyQuestionError):
        QuestionValidator().add_question(question)


def test_question_text_is_stripped() -> None:
    validator = QuestionValidator()
    validator.add_question("  padded question  ")

    assert validator.get_question_list() == ["padded question"]


def test_configurable_question_count() -> None:
    validator = QuestionValidator(required_questions=3)
    for number in range(1, 4):
        validator.add_question(f"Q{number}")

    assert validator.is_complete()
    assert validator.get_session_summary()["required_questions"] == 3


def test_invalid_question_count_configuration() -> None:
    with pytest.raises(ValueError, match="at least 1"):
        QuestionValidator(required_questions=0)


def test_metadata_and_records() -> None:
    validator = QuestionValidator()
    metadata = {"category": "technical", "difficulty": "hard"}
    validator.add_question("Design a rate limiter.", metadata)

    summary = validator.get_session_summary()
    assert summary["questions"][0]["metadata"] == metadata
    assert validator.get_question_records()[0]["question_text"] == "Design a rate limiter."
    record = validator.get_question(1)
    assert record is not None
    assert record.question_number == 1
    assert validator.get_question(99) is None


def test_session_summary_is_utc_and_valid_json_shapes() -> None:
    validator = QuestionValidator("custom-session")
    validator.add_question("Q1")
    summary = validator.get_session_summary()

    assert summary["session_id"] == "custom-session"
    assert summary["validation_status"] == "invalid_too_few"
    assert summary["is_valid"] is False
    assert summary["start_time"].endswith("+00:00")
    assert isinstance(summary["duration_seconds"], float)


def test_reset_session_generates_new_id_and_clears_state() -> None:
    validator = QuestionValidator()
    for number in range(1, 4):
        validator.add_question(f"Q{number}")
    old_session = validator.session_id

    validator.reset_session()

    assert validator.get_questions_asked() == 0
    assert not validator.is_complete()
    assert validator.session_id != old_session


def test_session_ids_are_unique() -> None:
    assert QuestionValidator().session_id != QuestionValidator().session_id


def test_force_complete_is_an_alias_for_is_complete() -> None:
    validator = QuestionValidator()
    validator.add_question("Q1")
    assert validator.force_complete() is False

    for number in range(2, 6):
        validator.add_question(f"Q{number}")
    assert validator.force_complete() is True


def test_concurrent_adds_never_exceed_the_limit() -> None:
    validator = QuestionValidator()
    successes: list[int] = []
    failures: list[Exception] = []
    barrier = threading.Barrier(12)

    def worker(index: int) -> None:
        barrier.wait()
        try:
            result = validator.add_question(f"Concurrent question {index}")
            successes.append(result["question_number"])
        except Exception as exc:
            failures.append(exc)

    threads = [threading.Thread(target=worker, args=(index,)) for index in range(12)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(successes) == [1, 2, 3, 4, 5]
    assert len(failures) == 7
    assert validator.get_questions_asked() == 5


def test_validate_question_count_valid() -> None:
    result = validate_question_count([f"Question {number}" for number in range(1, 6)])

    assert result["valid"] is True
    assert result["status"] == "valid"


def test_validate_question_count_too_few() -> None:
    result = validate_question_count(["Q1", "Q2"])

    assert result["valid"] is False
    assert result["status"] == "invalid_too_few"


def test_validate_question_count_too_many() -> None:
    result = validate_question_count([f"Q{number}" for number in range(1, 7)])

    assert result["valid"] is False
    assert "error" in result
    assert result["questions_count"] == 6
