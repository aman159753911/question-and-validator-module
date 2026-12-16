"""Tests for LLM question generation, interview orchestration and evaluation."""

from __future__ import annotations

import json

import pytest

from question_validator import InterviewManager, LLMInterviewer, QuestionValidationError
from question_validator.llm import LLMResponseError, MockLLMClient

EVALUATION_JSON = {
    "overall_score": 4,
    "summary": "Strong candidate.",
    "per_question": [
        {"question_number": 1, "score": 4, "feedback": "Clear."},
        {"question_number": 2, "score": 5, "feedback": "Excellent depth."},
        {"question_number": 3, "score": 3, "feedback": "Could be more specific."},
        {"question_number": 4, "score": 4, "feedback": "Good structure."},
        {"question_number": 5, "score": 4, "feedback": "Relevant."},
    ],
}


def _complete_manager(answers: bool = True) -> InterviewManager:
    manager = InterviewManager()
    for number in range(1, 6):
        manager.ask_question(f"Question {number}?")
        if answers:
            manager.record_response(f"Answer {number}")
    return manager


def test_generate_questions_returns_exact_count() -> None:
    interviewer = LLMInterviewer(MockLLMClient())

    questions = interviewer.generate_questions()

    assert len(questions) == 5
    assert len(set(questions)) == 5
    assert interviewer.generation_source == "llm"


def test_generation_requests_json_mode() -> None:
    client = MockLLMClient()
    interviewer = LLMInterviewer(client, role="Data Engineer", skills=["SQL", "Spark"])

    interviewer.generate_questions()

    prompt = "\n".join(message.content for message in client.calls[0])
    assert "TASK: GENERATE_QUESTIONS" in prompt
    assert "NUMBER_OF_QUESTIONS: 5" in prompt
    assert "Data Engineer" in prompt
    assert "SQL, Spark" in prompt


def test_malformed_generation_falls_back_to_question_bank() -> None:
    interviewer = LLMInterviewer(MockLLMClient(responses=["not json at all"]))

    questions = interviewer.generate_questions()

    assert len(questions) == 5
    assert interviewer.generation_source == "fallback"


def test_insufficient_questions_fall_back() -> None:
    payload = json.dumps({"questions": ["Only one question?"]})
    interviewer = LLMInterviewer(MockLLMClient(responses=[payload]))

    questions = interviewer.generate_questions()

    assert len(questions) == 5
    assert interviewer.generation_source == "fallback"


def test_strict_mode_propagates_generation_errors() -> None:
    interviewer = LLMInterviewer(MockLLMClient(responses=["not json"]), strict=True)

    with pytest.raises(LLMResponseError):
        interviewer.generate_questions()


def test_question_payloads_are_normalized() -> None:
    payload = json.dumps(
        {
            "questions": [
                "1. First question?",
                {"question": "Second question?"},
                {"text": "Third question?"},
                "First question?",
                "",
                "Fourth question?",
                "Fifth question?",
                "Sixth question is truncated?",
            ]
        }
    )
    interviewer = LLMInterviewer(MockLLMClient(responses=[payload]))

    questions = interviewer.generate_questions()

    assert questions == [
        "First question?",
        "Second question?",
        "Third question?",
        "Fourth question?",
        "Fifth question?",
    ]


def test_run_executes_full_interview() -> None:
    interviewer = LLMInterviewer(MockLLMClient(), role="Platform Engineer")
    seen: list[str] = []

    result = interviewer.run(lambda question: seen.append(question) or f"Answer to: {question}")

    assert len(seen) == 5
    session = result["interview"]["session_summary"]
    assert session["questions_asked"] == 5
    assert session["validation_status"] == "valid"
    assert result["question_source"] == "llm"
    assert result["provider_model"] == "mock-1"
    assert len(result["interview"]["transcript"]) == 5
    assert result["evaluation"]["overall_score"] == 4.0
    assert len(result["evaluation"]["question_evaluations"]) == 5


def test_run_rejects_reuse_of_a_started_interview() -> None:
    interviewer = LLMInterviewer(MockLLMClient())
    interviewer.run(lambda question: "answer")

    with pytest.raises(QuestionValidationError, match="already started"):
        interviewer.run(lambda question: "answer")


def test_ask_next_question_returns_none_when_complete() -> None:
    interviewer = LLMInterviewer(MockLLMClient())
    interviewer.generate_questions()

    while interviewer.ask_next_question() is not None:
        interviewer.submit_answer("answer")

    assert interviewer.ask_next_question() is None


def test_question_metadata_records_generation_source() -> None:
    interviewer = LLMInterviewer(MockLLMClient())

    interviewer.run(lambda question: "answer")

    questions = interviewer.manager.validator.get_question_records()
    assert questions[0]["metadata"]["source"] == "llm"
    assert questions[0]["metadata"]["generated_by"] == "mock-1"


def test_custom_required_question_count() -> None:
    interviewer = LLMInterviewer(MockLLMClient(), required_questions=3)

    result = interviewer.run(lambda question: "answer")

    assert result["interview"]["session_summary"]["questions_asked"] == 3
    assert len(result["evaluation"]["question_evaluations"]) == 3


def test_evaluate_parses_structured_scores() -> None:
    client = MockLLMClient(responses=[json.dumps(EVALUATION_JSON)])
    interviewer = LLMInterviewer(client, manager=_complete_manager())

    report = interviewer.evaluate()

    assert report.overall_score == 4.0
    assert report.summary == "Strong candidate."
    assert report.source == "llm"
    assert [item.score for item in report.question_evaluations] == [4.0, 5.0, 3.0, 4.0, 4.0]


def test_evaluation_scores_are_clamped_and_missing_entries_defaulted() -> None:
    payload = {
        "overall_score": 9,
        "summary": "Out of range on purpose.",
        "per_question": [
            {"question_number": 1, "score": 0, "feedback": "too low"},
            {"question_number": 2, "score": 7, "feedback": "too high"},
            {"question_number": 3, "score": "4/5", "feedback": "string score"},
            {"question_number": 4, "score": 3, "feedback": "fine"},
        ],
    }
    client = MockLLMClient(responses=[json.dumps(payload)])
    interviewer = LLMInterviewer(client, manager=_complete_manager())

    report = interviewer.evaluate()

    assert report.overall_score == 5.0
    assert [item.score for item in report.question_evaluations] == [1.0, 5.0, 4.0, 3.0, 3.0]
    assert report.question_evaluations[4].feedback.startswith("No feedback")


def test_malformed_evaluation_falls_back() -> None:
    client = MockLLMClient(responses=["I cannot do that."])
    interviewer = LLMInterviewer(client, manager=_complete_manager())

    report = interviewer.evaluate()

    assert report.source == "fallback"
    assert report.overall_score == 3.0
    assert all(item.score == 3.0 for item in report.question_evaluations)


def test_strict_evaluation_propagates_errors() -> None:
    client = MockLLMClient(responses=["nope"])
    interviewer = LLMInterviewer(client, manager=_complete_manager(), strict=True)

    with pytest.raises(LLMResponseError):
        interviewer.evaluate()


def test_evaluate_requires_complete_interview() -> None:
    interviewer = LLMInterviewer(MockLLMClient())
    interviewer.generate_questions()
    interviewer.ask_next_question()

    with pytest.raises(QuestionValidationError, match="incomplete"):
        interviewer.evaluate()


def test_evaluation_prompt_contains_transcript() -> None:
    client = MockLLMClient(responses=[json.dumps(EVALUATION_JSON)])
    interviewer = LLMInterviewer(client, role="SRE", manager=_complete_manager())

    interviewer.evaluate()

    prompt = "\n".join(message.content for message in client.calls[0])
    assert "TASK: EVALUATE_INTERVIEW" in prompt
    assert "ROLE: SRE" in prompt
    assert "Q1: Question 1?" in prompt
    assert "A1: Answer 1" in prompt


def test_invalid_difficulty_is_rejected() -> None:
    with pytest.raises(ValueError, match="difficulty"):
        LLMInterviewer(MockLLMClient(), difficulty="impossible")
