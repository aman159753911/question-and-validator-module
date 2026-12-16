# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project adheres to [Semantic Versioning](https://semver.org/).

## [2.0.0] - 2026-12-16

### Added

- `question_validator.llm` package with a zero-dependency, OpenAI-compatible
  HTTP client (retries, timeouts, typed errors, usage reporting).
- `LLMInterviewer`: LLM question generation, full interview orchestration and
  structured answer evaluation, with safe fallbacks.
- `MockLLMClient` for deterministic offline demos, tests and CI.
- Provider presets for OpenAI, Groq, OpenRouter, Ollama and custom endpoints.
- CLI: `question-validator` / `python -m question_validator.cli`.
- `pyproject.toml` packaging, console entry point and typed public API.
- CI workflow (lint, types, tests on Python 3.10–3.14, coverage gate, build,
  wheel-install check, live-LLM smoke test), PyPI trusted publishing workflow
  and Dependabot configuration.
- `AUDIT.md` with the project validation report.

### Changed

- The module is now an installable package (`question_validator/`).
  Existing imports (`from question_validator import ...`) keep working.
- Timestamps are timezone-aware UTC.
- Session IDs use UUID4 instead of timestamps.
- `QuestionValidator` accepts `required_questions` (default remains 5).
- `InterviewManager.record_response` now returns the stored record and rejects
  blank answers, out-of-range question numbers and duplicate answers.
- `finalize_interview` now includes a `transcript` pairing questions and answers.

### Fixed

- `examples.py` had a missing comma that merged two questions into one.
- Thread-safety: validator mutations are guarded by a re-entrant lock.
- `validate_question_count` reports a precise status and count.

### Removed

- `ValidationStatus.INVALID_ALREADY_COMPLETE` (unreachable dead code).
- `QuestionValidator._is_complete` (derived from the question count instead).

## [1.0.0] - 2026-04-06

- Initial release: strict five-question validation and interview manager.
