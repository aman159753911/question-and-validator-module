# Question Count & Validation System

[![CI](https://github.com/amanchauhan911/question-and-validator-module/actions/workflows/ci.yml/badge.svg)](https://github.com/amanchauhan911/question-and-validator-module/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13%20%7C%203.14-blue)](https://www.python.org/)
[![License: TBD](https://img.shields.io/badge/license-TBD-lightgrey)](#license)

A Python package that guarantees an AI interview asks **exactly 5 questions**
(no more, no fewer) and can generate, run and evaluate those questions with any
OpenAI-compatible LLM.

- **Strict by construction** — question count, response integrity and
  finalization are validated, not assumed.
- **LLM-capable** — one zero-dependency HTTP client for OpenAI, Groq,
  OpenRouter, Ollama, vLLM, LM Studio and other compatible endpoints.
- **Testable offline** — a deterministic mock model powers tests, demos and CI;
  no API key required to run the pipeline.
- **Typed and linted** — mypy + Ruff clean, 85% coverage gate in CI.

See [`AUDIT.md`](AUDIT.md) for the full validation report and [`CHANGELOG.md`](CHANGELOG.md)
for the 2.0 changes.

---

## Installation

```bash
python -m pip install -e ".[dev]"   # development (tests, lint, mypy, build)
python -m pip install .             # runtime only
```

Requires Python 3.10+. The runtime has **no third-party dependencies**.

---

## Quick start (validation only)

```python
from question_validator import QuestionValidator

validator = QuestionValidator()  # exactly 5 questions

for question in [
    "Tell me about yourself.",
    "What are your greatest strengths?",
    "Describe a challenging project.",
    "Where do you see yourself in 5 years?",
    "Why should we hire you?",
]:
    result = validator.add_question(question)
    print(result["question_number"], "remaining:", result["remaining"])

print(validator.get_session_summary()["validation_status"])  # valid
```

The sixth question raises `InterviewCompleteError`:

```python
from question_validator import InterviewCompleteError

try:
    validator.add_question("Question 6?")
except InterviewCompleteError as exc:
    print(exc)  # Interview already complete...
```

### Full interview with responses

```python
from question_validator import InterviewManager

interview = InterviewManager()

interview.ask_question("Tell me about yourself.")
interview.record_response("I am a backend engineer...")  # no orphan answers

print(interview.get_status())
final = interview.finalize_interview()  # requires exactly 5 questions
print(final["transcript"])
```

Need a different length? Pass `required_questions=3`; the default remains 5.

---

## Connecting to an LLM

### Why OpenAI-compatible?

Nearly every provider now exposes `POST {base_url}/chat/completions` with the
same request/response shape. One small client therefore covers hosted and local
models without locking you into an SDK or adding runtime dependencies.

### Supported providers

| `LLM_PROVIDER` | Default model | API key | Notes |
| --- | --- | --- | --- |
| `openai` | `gpt-4o-mini` | `LLM_API_KEY` | Recommended default: cheap, reliable JSON |
| `groq` | `llama-3.3-70b-versatile` | `LLM_API_KEY` | Very low latency |
| `openrouter` | `openai/gpt-4o-mini` | `LLM_API_KEY` | One key, many models |
| `ollama` | `llama3.1:8b` | none | Local, private, free |
| `custom` | — | optional | vLLM, LM Studio, Azure gateway... |
| `mock` | `mock-1` | none | Deterministic offline demo/tests |

### Which model should I use?

| Situation | Recommendation | Why |
| --- | --- | --- |
| First integration / CI demo | `mock` | Free, deterministic, no network |
| Local development / privacy | Ollama `llama3.1:8b` or `qwen2.5:7b` | Runs on a laptop, no data leaves the machine |
| Production default | OpenAI `gpt-4o-mini` | Good JSON reliability at low cost |
| Latency-sensitive UI | Groq `llama-3.3-70b-versatile` | Fastest token throughput |
| Highest evaluation quality | OpenAI `gpt-4.1` / `gpt-4o` | Better judgement on nuanced answers |
| Model shopping | OpenRouter | Switch models without new credentials |

Model names change; the code accepts any name your endpoint supports via
`LLM_MODEL`.

### Configuration

```bash
export LLM_PROVIDER=openai
export LLM_MODEL=gpt-4o-mini
export LLM_API_KEY=sk-...
# optional: LLM_BASE_URL, LLM_TIMEOUT, LLM_MAX_RETRIES, LLM_TEMPERATURE, LLM_MAX_TOKENS
```

`OPENAI_API_KEY`, `GROQ_API_KEY` and `OPENROUTER_API_KEY` are accepted as
provider-specific fallbacks when `LLM_API_KEY` is not set.

`.env.example` documents every variable. The library reads the real
environment; it does not parse `.env` files itself.

### Python usage

```python
from question_validator import LLMInterviewer
from question_validator.llm import LLMConfig, build_client

config = LLMConfig.from_env()
interviewer = LLMInterviewer(
    build_client(config),
    role="Backend Software Engineer",
    skills=["Python", "APIs", "PostgreSQL"],
)

result = interviewer.run(lambda question: input(f"\n{question}\n> "))

print(result["interview"]["session_summary"]["validation_status"])  # valid
print(result["evaluation"]["overall_score"])
```

`run()` generates exactly N questions, asks them through the validator, records
answers, finalizes the session and asks the model for a structured evaluation.

### CLI

```bash
# Offline demo, no credentials
question-validator --provider mock --no-interactive

# Human-readable interactive interview
LLM_API_KEY=sk-... question-validator --provider openai --role "Data Engineer"

# Machine-readable output for automation
LLM_API_KEY=sk-... question-validator --provider openai --json > report.json

# Local model
question-validator --provider ollama --model llama3.1:8b --interactive
```

Other flags: `--questions`, `--difficulty`, `--skills`, `--answers file.json`,
`--output report.json`, `--strict`, `--verbose`. Run
`question-validator --help` for the full list.

### Failure behaviour

Question generation and evaluation are resilient by default:

- Malformed JSON, timeouts or provider errors fall back to the built-in question
  bank / a neutral evaluation, with a warning.
- `--strict` (or `strict=True`) disables fallbacks so failures surface.
- Missing credentials fail fast with a configuration error instead of an
  obscure HTTP error.

### Raw client

```python
from question_validator.llm import ChatMessage, OpenAICompatibleClient

client = OpenAICompatibleClient(
    model="gpt-4o-mini",
    api_key="sk-...",
    base_url="https://api.openai.com/v1",
)
response = client.complete(
    [ChatMessage(role="user", content="Say hello")],
    temperature=0.2,
    max_tokens=32,
)
print(response.content, response.usage.total_tokens)
```

The client handles timeouts, exponential backoff for 429/5xx/network errors and
maps failures to `LLMAuthenticationError`, `LLMRateLimitError`,
`LLMTimeoutError`, `LLMConnectionError` and `LLMResponseError`.

---

## Guarantees

1. Exactly `required_questions` (default 5) questions can be added.
2. Blank questions are rejected.
3. Answers require an existing question and are accepted at most once.
4. `finalize_interview()` fails unless the count is exact.
5. A session summary always states `validation_status` and `is_valid`.
6. Concurrent `add_question` calls cannot exceed the limit.

Session data is in memory. Persist it yourself for long-running services (see
`INTEGRATION_GUIDE.md`).

---

## API overview

| Symbol | Purpose |
| --- | --- |
| `QuestionValidator` | Count/limit enforcement for one session |
| `InterviewManager` | Questions + responses + finalization |
| `LLMInterviewer` | LLM generation, orchestration and evaluation |
| `create_interview_session()` | Manager factory |
| `validate_question_count()` | Validate a plain list of questions |
| `ValidationStatus` | `valid`, `invalid_too_few`, `invalid_too_many` |
| `QuestionValidationError` | Base error; specific subclasses listed below |
| `llm.LLMConfig` / `llm.build_client()` | Provider configuration and factory |
| `llm.MockLLMClient` | Deterministic offline model |

Errors: `EmptyQuestionError`, `InterviewCompleteError`, `InvalidResponseError`,
`DuplicateResponseError`.

---

## CI/CD (GitHub Actions)

`.github/workflows/ci.yml` runs on every push, pull request, manual dispatch and
weekly schedule:

1. **Lint & type-check** — Ruff, Ruff format check, mypy.
2. **Tests matrix** — Python 3.10, 3.11, 3.12, 3.13, 3.14, coverage gate 85%.
3. **Offline examples + CLI smoke test** — proves the app works without keys.
4. **Build** — sdist/wheel, `twine check`, clean-venv wheel install check.
5. **Live LLM** (manual/scheduled) — calls a real model if configured.
6. **Aggregate gate** — one required check for branch protection.

`.github/workflows/publish.yml` publishes to PyPI on `v*` tags using OIDC
Trusted Publishing (no long-lived token).

### Enable the live model test

1. Repository **Settings → Environments → New environment**: `live-llm`.
2. Add secret `LLM_API_KEY`.
3. Add variables `LLM_PROVIDER` (e.g. `openai`) and `LLM_MODEL`
   (e.g. `gpt-4o-mini`).
4. **Actions → CI → Run workflow**, or wait for the weekly run.

Without the secret the live tests skip, so forks and PRs stay green.

---

## Development

```bash
make install     # editable install with dev extras
make check       # lint + format check + mypy + tests
make coverage    # HTML coverage report
make examples    # offline runnable examples
make build       # sdist + wheel + twine check
```

Project layout:

```text
question_validator/
├── models.py          # enums, records, errors
├── validator.py       # strict question-count tracking
├── manager.py         # responses + finalization
├── interviewer.py     # LLM orchestration and evaluation
├── prompts.py         # prompt templates
├── question_bank.py   # offline fallback bank
├── cli.py             # command-line interface
└── llm/
    ├── base.py            # protocol, messages, errors
    ├── config.py          # env config + provider presets
    ├── openai_compatible.py
    ├── mock.py
    └── parsing.py
tests/                 # 135 offline tests + 2 live smoke tests
.github/workflows/     # ci.yml, publish.yml
```

---

## Migrating from 1.x

Existing imports keep working. Behavioural changes:

- `record_response()` now validates and returns the record instead of `None`.
- `ValidationStatus.INVALID_ALREADY_COMPLETE` was removed (it was unreachable).
- `finalize_interview()` includes a `transcript` key.
- Timestamps are UTC (`+00:00`).
- The module is now a package; install it with `pip install -e .` instead of
  copying `question_validator.py`.

---

## Security

- Never commit API keys; CI uses secrets and OIDC.
- Question and answer text is sent to the configured provider. Do not send data
  you are not allowed to share.
- Add moderation/PII redaction before using this in public-facing deployments.
- Run untrusted deployments with a scoped, rate-limited API key.

## License

No license has been chosen yet; add one before distributing or publishing the
package.
