"""Runnable examples for the question validator and LLM interviewer.

All examples run fully offline using the deterministic mock model::

    python examples.py

To use a real model, set the environment variables shown at the end of the
output and pass a real client to :class:`LLMInterviewer`.
"""

from __future__ import annotations

from question_validator import (
    LLMInterviewer,
    QuestionValidationError,
    QuestionValidator,
    create_interview_session,
    validate_question_count,
)
from question_validator.llm import MockLLMClient

SAMPLE_ANSWERS = (
    "I have five years of backend experience, mostly in Python and PostgreSQL.",
    "I led a migration that cut deployment time from forty minutes to six.",
    "I reproduce first, inspect metrics and logs, then test one hypothesis at a time.",
    "I shared the data behind my concern and proposed a small measurable experiment.",
    "I prioritise by impact and risk, and communicate trade-offs early.",
)


def example_basic_usage() -> None:
    """Example 1: add exactly five questions with the validator."""
    print("=" * 70)
    print("EXAMPLE 1: Basic QuestionValidator usage")
    print("=" * 70)

    validator = QuestionValidator()
    questions = [
        "Tell me about yourself.",
        "What are your greatest strengths?",
        "Describe a challenging project you worked on.",
        "Where do you see yourself in 5 years?",
        "Why should we hire you?",
    ]

    for index, question in enumerate(questions, 1):
        result = validator.add_question(question)
        print(f"  Q{index} added | remaining={result['remaining']}")

    summary = validator.get_session_summary()
    print(f"\n  Session:    {summary['session_id']}")
    print(f"  Questions:  {summary['questions_asked']}/{summary['required_questions']}")
    print(f"  Validation: {summary['validation_status']}")


def example_too_many_questions() -> None:
    """Example 2: a sixth question is rejected."""
    print("\n" + "=" * 70)
    print("EXAMPLE 2: Attempting too many questions")
    print("=" * 70)

    validator = QuestionValidator()
    for number in range(1, 7):
        try:
            validator.add_question(f"Question {number}")
            print(f"  Q{number} added")
        except QuestionValidationError as exc:
            print(f"  Q{number} rejected: {exc}")


def example_interview_manager() -> None:
    """Example 3: the full interview workflow with responses."""
    print("\n" + "=" * 70)
    print("EXAMPLE 3: InterviewManager workflow")
    print("=" * 70)

    interview = create_interview_session()
    questions = [
        ("Tell me about yourself.", {"category": "introduction"}),
        ("Which languages are you fluent in?", {"category": "technical"}),
        ("Explain a design decision you regret.", {"category": "technical"}),
        ("Describe your ideal team.", {"category": "culture"}),
        ("What are your salary expectations?", {"category": "closing"}),
    ]

    for index, (question, metadata) in enumerate(questions):
        if not interview.can_continue():
            print("  Limit reached; stopping.")
            break
        result = interview.ask_question(question, metadata)
        interview.record_response(SAMPLE_ANSWERS[index])
        print(f"  Q{result['question_number']} asked | remaining={result['remaining']}")

    status = interview.get_status()
    print(f"\n  Complete: {status['is_complete']} | Responses: {status['responses_recorded']}")

    final = interview.finalize_interview()
    print(f"  Finalized: {final['completion_status']}")
    print(f"  Transcript entries: {len(final['transcript'])}")


def example_validation_checks() -> None:
    """Example 4: validate plain question lists."""
    print("\n" + "=" * 70)
    print("EXAMPLE 4: Standalone validation")
    print("=" * 70)

    for count in (3, 5, 7):
        questions = [f"Question {number}" for number in range(1, count + 1)]
        result = validate_question_count(questions)
        print(f"  {count} questions -> valid={result['valid']} status={result['status']}")


def example_error_handling() -> None:
    """Example 5: handle validation errors deliberately."""
    print("\n" + "=" * 70)
    print("EXAMPLE 5: Error handling")
    print("=" * 70)

    validator = QuestionValidator()
    for number in range(1, 6):
        validator.add_question(f"Question {number}")

    for label, attempt in (
        ("sixth question", lambda: validator.add_question("Extra question")),
        ("empty question", lambda: QuestionValidator().add_question("   ")),
    ):
        try:
            attempt()
        except QuestionValidationError as exc:
            print(f"  {label}: {exc}")


def example_llm_interview() -> None:
    """Example 6: a complete LLM-driven interview using the offline mock model."""
    print("\n" + "=" * 70)
    print("EXAMPLE 6: LLM interview (offline mock model)")
    print("=" * 70)

    interviewer = LLMInterviewer(
        MockLLMClient(),
        role="Backend Software Engineer",
        skills=["Python", "APIs", "PostgreSQL"],
    )

    answers = iter(SAMPLE_ANSWERS)
    result = interviewer.run(lambda question: next(answers, "No answer prepared."))
    session = result["interview"]["session_summary"]

    print(f"  Provider:   mock ({result['provider_model']})")
    print(f"  Questions:  {session['questions_asked']}/{session['required_questions']}")
    print(f"  Validation: {session['validation_status']}")
    print(f"  Source:     {result['question_source']}")
    print(f"  Score:      {result['evaluation']['overall_score']}/5")
    print(f"  Summary:    {result['evaluation']['summary']}")

    for item in result["evaluation"]["question_evaluations"]:
        print(f"    Q{item['question_number']}: {item['score']}/5 - {item['feedback']}")


def example_real_provider() -> None:
    """Example 7: show how to connect to a real model (no request is made)."""
    print("\n" + "=" * 70)
    print("EXAMPLE 7: Connecting to a real LLM")
    print("=" * 70)
    print("  Set these environment variables, then use build_client(config):")
    print("    export LLM_PROVIDER=openai        # or groq, openrouter, ollama, custom")
    print("    export LLM_MODEL=gpt-4o-mini")
    print("    export LLM_API_KEY=sk-...         # not needed for ollama")
    print()
    print("  from question_validator import LLMInterviewer")
    print("  from question_validator.llm import LLMConfig, build_client")
    print()
    print("  config = LLMConfig.from_env()")
    print("  interviewer = LLMInterviewer(build_client(config))")
    print("  result = interviewer.run(lambda question: input(question))")

    # Show the preset that would be used, without calling the provider.
    print("\n  Available provider presets: openai, groq, openrouter, ollama, mock, custom")
    print("  Default hosted model: gpt-4o-mini (OpenAI)")


def main() -> int:
    """Run every example and return a process exit code."""
    example_basic_usage()
    example_too_many_questions()
    example_interview_manager()
    example_validation_checks()
    example_error_handling()
    example_llm_interview()
    example_real_provider()

    print("\n" + "=" * 70)
    print("All examples completed successfully.")
    print("=" * 70)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
