"""Tests for the command-line interface."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from question_validator.cli import main


def _run_json(capsys: pytest.CaptureFixture[str], *args: str) -> dict[str, object]:
    exit_code = main(["--provider", "mock", "--no-interactive", "--json", *args])
    captured = capsys.readouterr()
    assert exit_code == 0, captured.err
    return json.loads(captured.out)


def test_mock_interview_produces_valid_report(capsys: pytest.CaptureFixture[str]) -> None:
    report = _run_json(capsys)

    session = report["session"]
    assert isinstance(session, dict)
    assert session["questions_asked"] == 5
    assert session["validation_status"] == "valid"
    assert len(report["transcript"]) == 5
    assert report["provider"] == "mock"
    assert report["question_source"] == "llm"


def test_custom_question_count(capsys: pytest.CaptureFixture[str]) -> None:
    report = _run_json(capsys, "--questions", "3")

    assert report["session"]["questions_asked"] == 3
    assert len(report["evaluation"]["question_evaluations"]) == 3


def test_output_file(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    output = tmp_path / "report.json"
    report = _run_json(capsys, "--output", str(output))

    written = json.loads(output.read_text(encoding="utf-8"))
    assert written["session"]["session_id"] == report["session"]["session_id"]


def test_answers_file_is_used(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    answers = tmp_path / "answers.json"
    answers.write_text(json.dumps(["first answer", "second answer"]), encoding="utf-8")

    report = _run_json(capsys, "--answers", str(answers))

    responses = [item["response"] for item in report["transcript"]]
    assert responses[0] == "first answer"
    assert responses[1] == "second answer"
    assert responses[2] == "first answer"


def test_human_readable_output(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main(["--provider", "mock", "--no-interactive"])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "VALIDATED LLM INTERVIEW" in captured.out
    assert "Overall score:" in captured.out


def test_missing_api_key_exits_with_configuration_error(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("LLM_API_KEY", "LLM_PROVIDER", "LLM_MODEL", "LLM_BASE_URL"):
        monkeypatch.delenv(name, raising=False)

    exit_code = main(["--provider", "openai", "--no-interactive"])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "requires an API key" in captured.err


def test_invalid_answers_file(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    answers = tmp_path / "bad.json"
    answers.write_text("not json", encoding="utf-8")

    exit_code = main(["--provider", "mock", "--no-interactive", "--answers", str(answers)])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "not valid JSON" in captured.err


def test_interactive_mode_uses_stdin(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("builtins.input", lambda prompt="": "interactive answer")

    exit_code = main(["--provider", "mock", "--interactive", "--json"])

    captured = capsys.readouterr()
    assert exit_code == 0
    report = json.loads(captured.out)
    assert all(item["response"] == "interactive answer" for item in report["transcript"])


@pytest.mark.parametrize("value", ["0", "-2", "abc"])
def test_question_count_must_be_positive(value: str) -> None:
    with pytest.raises(SystemExit):
        main(["--provider", "mock", "--questions", value])
