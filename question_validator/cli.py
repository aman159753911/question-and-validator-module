"""Command-line interface for running a validated, LLM-powered interview.

Examples::

    # Fully offline demo with the deterministic mock model
    python -m question_validator.cli --provider mock --no-interactive

    # Real provider (API key read from LLM_API_KEY)
    LLM_API_KEY=sk-... python -m question_validator.cli \
        --provider openai --model gpt-4o-mini --role "Backend Engineer"

    # Local Ollama (no API key required)
    python -m question_validator.cli --provider ollama --model llama3.1:8b
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .interviewer import AnswerProvider, LLMInterviewer
from .llm import PROVIDER_PRESETS, LLMConfig, LLMError, build_client
from .models import QuestionValidationError
from .validator import QuestionValidator

SAMPLE_ANSWERS: tuple[str, ...] = (
    "I have five years of experience building Python services, most recently owning an "
    "API that handled two million requests per day.",
    "I led the migration of a monolith to a modular service architecture, cutting deploy "
    "time from forty minutes to six.",
    "I start by reproducing the issue, checking dashboards and logs, then forming and "
    "testing a hypothesis before changing production.",
    "I shared the data behind my concern, proposed a small experiment, and we agreed to "
    "measure the outcome instead of debating opinions.",
    "I rank work by impact and deadline risk, communicate trade-offs early, and re-check "
    "priorities with stakeholders every morning.",
    "I am improving my system-design skills by running weekly design reviews and reading "
    "post-mortems from large-scale systems.",
    "I would add caching, a queue to absorb bursts, horizontal scaling for stateless "
    "workers, and load tests with clear SLOs.",
    "I launched a feature with incomplete usage data, shipped it behind a flag, and used "
    "the first week of metrics to decide whether to keep it.",
    "I focus reviews on correctness, tests and readability, and I ask questions instead of "
    "issuing commands so the author keeps ownership.",
    "The team's emphasis on reliability and the chance to own a product end to end match "
    "what I want to do next.",
)


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="question-validator",
        description="Run an interview that asks exactly N validated questions, "
        "generated and scored by an LLM.",
    )
    parser.add_argument(
        "--provider",
        choices=sorted(PROVIDER_PRESETS),
        default=None,
        help="LLM provider (default: $LLM_PROVIDER or 'mock' for an offline demo).",
    )
    parser.add_argument("--model", default=None, help="Model name (default: provider preset).")
    parser.add_argument("--base-url", default=None, help="Override the provider API base URL.")
    parser.add_argument(
        "--api-key",
        default=None,
        help="API key; prefer the LLM_API_KEY environment variable over this flag.",
    )
    parser.add_argument("--role", default="Backend Software Engineer", help="Target role.")
    parser.add_argument(
        "--skills",
        default="Python, APIs, SQL",
        help="Comma-separated skills used to focus the questions.",
    )
    parser.add_argument(
        "--questions",
        type=_positive_int,
        default=QuestionValidator.DEFAULT_REQUIRED_QUESTION_COUNT,
        help="Exact number of questions to ask (default: 5).",
    )
    parser.add_argument(
        "--difficulty",
        choices=("easy", "medium", "hard"),
        default="medium",
        help="Question difficulty.",
    )
    parser.add_argument(
        "--answers",
        type=Path,
        default=None,
        help="JSON file containing a list of candidate answers.",
    )
    parser.add_argument(
        "--interactive",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Prompt for answers on stdin instead of using sample answers.",
    )
    parser.add_argument("--json", action="store_true", help="Print the report as JSON only.")
    parser.add_argument("--output", type=Path, default=None, help="Write the JSON report here.")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail instead of falling back to built-in questions or neutral scores.",
    )
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return a process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )

    try:
        config = _build_config(args)
        client = build_client(config)
        answers = _load_answers(args.answers)
        interviewer = LLMInterviewer(
            client,
            role=args.role,
            skills=[skill.strip() for skill in args.skills.split(",") if skill.strip()],
            required_questions=args.questions,
            difficulty=args.difficulty,
            strict=args.strict,
        )
        result = interviewer.run(_answer_provider(interactive=args.interactive, answers=answers))
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130
    except (LLMError, QuestionValidationError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    report = _as_report(result, provider=config.provider, model=client.model)
    if args.output:
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        _print_human_report(report)
    return 0


def _build_config(args: argparse.Namespace) -> LLMConfig:
    env = dict(os.environ)
    env["LLM_PROVIDER"] = args.provider or env.get("LLM_PROVIDER") or "mock"
    if args.model:
        env["LLM_MODEL"] = args.model
    if args.base_url:
        env["LLM_BASE_URL"] = args.base_url
    if args.api_key:
        env["LLM_API_KEY"] = args.api_key
    return LLMConfig.from_env(env)


def _load_answers(path: Path | None) -> list[str] | None:
    if path is None:
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"answers file {path} is not valid JSON: {exc}") from exc
    if not isinstance(data, list) or not all(isinstance(item, str) for item in data):
        raise ValueError(f"answers file {path} must contain a JSON array of strings")
    return data


def _answer_provider(*, interactive: bool, answers: list[str] | None) -> AnswerProvider:
    if interactive:

        def ask(question: str) -> str:
            # Prompts go to stderr so ``--json`` keeps stdout machine-readable.
            print(f"\nQ: {question}", file=sys.stderr)
            sys.stderr.write("A: ")
            sys.stderr.flush()
            try:
                answer = input().strip()
            except EOFError as exc:
                raise ValueError("No answer provided on stdin") from exc
            if not answer:
                raise ValueError("Answers cannot be empty")
            return answer

        return ask

    supplied = answers or []
    counter = {"index": 0}

    def sample(question: str) -> str:
        del question
        index = counter["index"]
        counter["index"] += 1
        if supplied:
            return supplied[index % len(supplied)]
        return SAMPLE_ANSWERS[index % len(SAMPLE_ANSWERS)]

    return sample


def _as_report(result: dict[str, Any], *, provider: str, model: str) -> dict[str, Any]:
    interview = result["interview"]
    return {
        "provider": provider,
        "model": model,
        "question_source": result["question_source"],
        "session": interview["session_summary"],
        "transcript": interview["transcript"],
        "evaluation": result["evaluation"],
        "finalized_at": interview["finalized_at"],
    }


def _print_human_report(report: dict[str, Any]) -> None:
    session = report["session"]
    print("=" * 70)
    print("VALIDATED LLM INTERVIEW")
    print("=" * 70)
    print(f"Session:          {session['session_id']}")
    print(f"Provider / model: {report['provider']} / {report['model']}")
    print(f"Question source:  {report['question_source']}")
    print(f"Questions:        {session['questions_asked']}/{session['required_questions']}")
    print(f"Validation:       {session['validation_status']}")

    for item in report["transcript"]:
        print("\n" + "-" * 70)
        print(f"Q{item['question_number']}: {item['question_text']}")
        print(f"A{item['question_number']}: {item['response']}")

    evaluation = report["evaluation"]
    print("\n" + "=" * 70)
    print(f"Overall score: {evaluation['overall_score']}/5")
    print(evaluation["summary"])
    for item in evaluation["question_evaluations"]:
        print(f"  Q{item['question_number']}: {item['score']}/5 - {item['feedback']}")
    print("=" * 70)


def _positive_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"{value!r} is not an integer") from exc
    if parsed < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return parsed


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
