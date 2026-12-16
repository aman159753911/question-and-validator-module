# Project Validation Report

**Project:** `question-validator` (Question Count & Validation System)
**Revision audited:** `d3a59a9` (`Add files via upload`)
**Audit date:** 2026-12-16
**Result:** ✅ Passes all local quality gates after remediation

---

## 1. Executive summary

The original project was a single-file Python module with clear intent and a
working happy path, but it had no packaging, no CI, no LLM connectivity and a
handful of correctness gaps. It has been refactored into a typed, tested,
installable package with a provider-agnostic LLM layer, strict interview
invariants and a full GitHub Actions pipeline.

| Area | Before | After |
| --- | --- | --- |
| Installable package / metadata | ❌ | ✅ `pyproject.toml`, wheel + sdist |
| LLM connectivity | ❌ none | ✅ OpenAI-compatible client + mock |
| Automated tests | 26 (happy path only) | 135 + 2 live (deselected by default) |
| Coverage | not measured | ~88.4% (gate: 85%) |
| Lint / format | ❌ | ✅ Ruff (clean) |
| Static types | ❌ | ✅ mypy (clean) |
| CI/CD | ❌ | ✅ GitHub Actions + PyPI publishing |
| Thread safety | ❌ | ✅ lock-protected validator |

**Verdict:** the project is now functional, testable offline, and capable of
connecting to a real model in production *and* in a CI smoke test.

---

## 2. Findings and remediation

Severity: **H**igh / **M**edium / **L**ow.

| ID | Severity | Finding | Evidence (original) | Resolution |
| --- | --- | --- | --- | --- |
| F1 | H | Missing comma merged two questions into one; the demo silently asked a malformed question and never exercised the 6th-question rejection | `examples.py:30-31` | Fixed list; demo now prints the rejection path |
| F2 | H | No way to connect to an LLM, despite being an "AI interview" module | whole repo | Added `question_validator/llm/` + `LLMInterviewer` |
| F3 | M | `record_response()` accepted answers with no question, duplicate answers and out-of-range question numbers | `question_validator.py:244-259` | Validated; new `InvalidResponseError` / `DuplicateResponseError` |
| F4 | M | Timestamps were naive local time, making audit trails ambiguous | `datetime.now()` throughout | `utc_now()` / timezone-aware ISO-8601 |
| F5 | M | Session IDs derived from timestamps can collide under concurrency | `question_validator.py:49-52` | UUID4-based IDs |
| F6 | M | Validator was not thread-safe while advertised for session tracking | README "Thread Safety" | Re-entrant lock around reads and mutations |
| F7 | M | No packaging, entry point or version metadata | inline `Version: 1.0.0` | `pyproject.toml`, `__version__`, console script |
| F8 | H (process) | No CI, linting, typing or coverage | — | 3-job CI + publish workflow |
| F9 | L | Dead `INVALID_ALREADY_COMPLETE` status was documented but unreachable | `question_validator.py:21` | Removed; docs updated |
| F10 | L | `_is_complete` duplicated state derivable from the question count | `question_validator.py:46` | Derived from count |
| F11 | L | `force_complete()` was redundant and surprising | `question_validator.py:155-166` | Kept as a backwards-compatible alias |
| F12 | L | `validate_question_count()` returned a vague `"incomplete"` status | `question_validator.py:349-354` | Returns the precise `ValidationStatus` |
| F13 | L | Unicode `✓/✗` in examples can crash on legacy Windows consoles | `examples.py` | Replaced with ASCII output |
| F14 | L | No logging anywhere | — | Module loggers + `--verbose` CLI flag |
| F15 | L | Tests inspected private state and did not test limits, concurrency or validation errors | `test_question_validator.py` | New pytest suite; legacy suite kept for API compatibility |

### Known limitations (documented, not defects)

- **In-memory sessions only.** Persistence (Redis/DB) remains the caller's
  responsibility; the integration guide already recommends this.
- **`metadata` is not schema-validated.** It is stored as-is; JSON
  serialisability is the caller's contract.
- **No moderation layer.** LLM output is length-normalised and parsed, but not
  content-moderated. Add a moderation step for public-facing deployments.
- **No license file.** Choose a license before publishing to PyPI.
- **Prompt injection.** Candidate answers are embedded in the evaluation prompt.
  The evaluator is instructed to score answers only; for adversarial users,
  isolate evaluation or use a model with strong instruction hierarchy.

---

## 3. Remediation phases (as executed)

### Phase 0 — Baseline validation

- Ran the existing suite: 26/26 passing.
- Ran `examples.py`: exit 0, but exposed F1 and the lack of any LLM path.
- Inspected API, docs and integration guide for contract drift.

### Phase 1 — Correctness and API hardening

- Split the monolith into `models`, `validator`, `manager`.
- Timezone-aware timestamps, UUID session IDs, thread-safe state.
- Response integrity rules (no orphans, duplicates or out-of-range answers).
- Backwards-compatible exports and legacy test suite retained.

### Phase 2 — Packaging and quality gates

- Added `pyproject.toml` (Hatchling), dev extras, entry point, typing marker.
- Configured Ruff, mypy, pytest and coverage.
- Added `Makefile`, `.gitignore`, `.env.example`.

### Phase 3 — LLM integration

- Abstract `LLMClient` protocol and normalized `ChatMessage`/`LLMResponse`.
- Zero-dependency `OpenAICompatibleClient` with timeouts, exponential backoff,
  retry classification and typed exceptions.
- Provider presets: OpenAI, Groq, OpenRouter, Ollama, custom.
- `MockLLMClient` for deterministic tests and offline demos.
- `LLMInterviewer`: JSON question generation, robust parsing, fallback bank,
  transcript evaluation, strict/lenient modes.
- CLI with human and JSON output, interactive and scripted answers.

### Phase 4 — CI/CD

- `ci.yml`: Ruff, mypy, tests on Python 3.10–3.14, coverage gate (85%),
  offline examples, CLI smoke test, build, twine check, wheel-install check,
  optional live-LLM job, aggregate success gate.
- `publish.yml`: tag-triggered build + PyPI Trusted Publishing (OIDC).
- Dependabot for pip and GitHub Actions.

### Phase 5 — Documentation

- Rewrote `README.md`; added `AUDIT.md`, `CHANGELOG.md`, `.env.example`.
- Updated `INTEGRATION_GUIDE.md` with the LLM workflow.

---

## 4. Verification evidence

Commands run locally (Python 3.14, `.venv`):

```text
$ ruff check .                  -> All checks passed!
$ ruff format --check .         -> 28 files already formatted
$ mypy                          -> Success: no issues found in 14 source files
$ pytest -m "not live"          -> 135 passed, 2 deselected
$ coverage                     -> TOTAL 88%
$ python examples.py            -> exit 0, all examples completed
$ question-validator --provider mock --no-interactive --json
                               -> 5 questions, validation_status=valid, exit 0
$ python -m build && twine check dist/*
                               -> wheel + sdist PASSED
```

The two skipped tests are the live-provider smoke tests. They run in the
`live-llm` GitHub Actions job and skip cleanly when no credentials are present,
so forks and pull requests never fail for missing secrets.

### How to reproduce the LLM connectivity proof without an API key

`tests/test_llm_client.py` starts a real local HTTP server that implements the
OpenAI chat-completions contract and asserts:

- request path, `Authorization`, body shape, temperature/max tokens/JSON mode;
- successful content, model and usage parsing;
- retry on 500, no retry on 401/400, rate-limit handling;
- timeout and connection-refused classification;
- rejection of malformed/empty payloads.

---

## 5. Recommendations (next iteration)

1. Add a `live-llm` environment to GitHub with `LLM_API_KEY`; the weekly
   schedule then detects provider/API drift automatically.
2. Add persistence (Redis or Postgres) behind the existing session ID.
3. Add content moderation and PII redaction before storing transcripts.
4. Publish to PyPI with the included trusted-publishing workflow, then add the
   version badge.
5. Consider `hypothesis` for property-based question-count invariants.
