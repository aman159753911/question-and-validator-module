# Integration Guide: Question Count & Validation System

This guide shows how to integrate the Question Validator module into your existing AI Interview System.

> **Version 2.0:** the validator API is unchanged, and the package now includes a
> provider-agnostic LLM layer. Start with
> [Scenario 0](#scenario-0-llm-powered-interview-recommended) if you want the
> model to generate and score the questions.

## 🎯 Integration Scenarios

### Scenario 0: LLM-powered interview (recommended)

```python
from question_validator import LLMInterviewer
from question_validator.llm import LLMConfig, build_client

# Reads LLM_PROVIDER / LLM_MODEL / LLM_API_KEY from the environment.
client = build_client(LLMConfig.from_env())

interviewer = LLMInterviewer(
    client,
    role="Backend Software Engineer",
    skills=["Python", "APIs", "PostgreSQL"],
    required_questions=5,
)

# Non-interactive: answers come from your UI, queue or API request.
result = interviewer.run(lambda question: get_candidate_answer(question))

# result["interview"]["session_summary"]["validation_status"] == "valid"
# result["evaluation"]["question_evaluations"] -> score + feedback per question
```

Failure-handling behaviour:

- Generation/evaluation errors fall back to the built-in question bank and a
  neutral evaluation by default.
- Construct with `strict=True` (or run the CLI with `--strict`) to propagate
  `LLMError` subclasses instead.
- `LLMConfig.from_env()` fails fast when a hosted provider has no API key.

For local models use `LLM_PROVIDER=ollama` (no key) and
`LLM_MODEL=llama3.1:8b`; for hosted models start with `openai` +
`gpt-4o-mini`.

### Scenario 1: Flask Web Application

```python
from flask import Flask, request, jsonify, session
from question_validator import create_interview_session, QuestionValidationError

app = Flask(__name__)
app.secret_key = "your-secret-key"

# Store active interviews (in production, use Redis or database)
active_interviews = {}


@app.route("/api/interview/start", methods=["POST"])
def start_interview():
    """Start a new interview session"""
    data = request.json
    candidate_id = data.get("candidate_id")

    # Create new interview session
    interview = create_interview_session(f"candidate_{candidate_id}")
    active_interviews[candidate_id] = interview

    return jsonify(
        {"session_id": interview.validator.session_id, "status": "started", "questions_required": 5}
    )


@app.route("/api/interview/question", methods=["POST"])
def ask_question():
    """Ask the next question"""
    data = request.json
    candidate_id = data.get("candidate_id")
    question_text = data.get("question")

    interview = active_interviews.get(candidate_id)
    if not interview:
        return jsonify({"error": "No active interview"}), 404

    try:
        result = interview.ask_question(question_text)
        return jsonify(
            {
                "success": True,
                "question_number": result["question_number"],
                "remaining": result["remaining"],
                "is_complete": result["is_complete"],
            }
        )
    except QuestionValidationError as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/interview/response", methods=["POST"])
def record_response():
    """Record candidate's response"""
    data = request.json
    candidate_id = data.get("candidate_id")
    response_text = data.get("response")

    interview = active_interviews.get(candidate_id)
    if not interview:
        return jsonify({"error": "No active interview"}), 404

    interview.record_response(response_text)

    return jsonify({"success": True, "status": interview.get_status()})


@app.route("/api/interview/finalize", methods=["POST"])
def finalize_interview():
    """Finalize the interview"""
    data = request.json
    candidate_id = data.get("candidate_id")

    interview = active_interviews.get(candidate_id)
    if not interview:
        return jsonify({"error": "No active interview"}), 404

    try:
        results = interview.finalize_interview()
        # Clean up
        del active_interviews[candidate_id]
        return jsonify(results)
    except QuestionValidationError as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/interview/status/<candidate_id>", methods=["GET"])
def get_status(candidate_id):
    """Get current interview status"""
    interview = active_interviews.get(candidate_id)
    if not interview:
        return jsonify({"error": "No active interview"}), 404

    return jsonify(interview.get_status())


if __name__ == "__main__":
    app.run(debug=True)
```

### Scenario 2: Django Integration

```python
# views.py
from django.http import JsonResponse
from django.views import View
from question_validator import create_interview_session, QuestionValidationError
from .models import Interview, Question, Response


class InterviewView(View):
    def post(self, request):
        """Start new interview"""
        candidate_id = request.POST.get("candidate_id")

        # Create validator session
        interview_session = create_interview_session(f"candidate_{candidate_id}")

        # Save to database
        interview = Interview.objects.create(
            candidate_id=candidate_id, session_id=interview_session.validator.session_id
        )

        # Store session (use cache in production)
        request.session[f"interview_{candidate_id}"] = interview_session

        return JsonResponse({"interview_id": interview.id, "session_id": interview.session_id})


class QuestionView(View):
    def post(self, request):
        """Add question to interview"""
        interview_id = request.POST.get("interview_id")
        question_text = request.POST.get("question")

        interview = Interview.objects.get(id=interview_id)
        interview_session = request.session.get(f"interview_{interview.candidate_id}")

        try:
            result = interview_session.ask_question(question_text)

            # Save to database
            Question.objects.create(
                interview=interview, question_number=result["question_number"], text=question_text
            )

            return JsonResponse(result)
        except QuestionValidationError as e:
            return JsonResponse({"error": str(e)}, status=400)
```

### Scenario 3: Async FastAPI Integration

```python
from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel
from typing import Dict
from question_validator import create_interview_session, QuestionValidationError

app = FastAPI()

# In-memory storage (use Redis in production)
interviews: Dict[str, any] = {}


class InterviewStart(BaseModel):
    candidate_id: str


class QuestionRequest(BaseModel):
    candidate_id: str
    question: str
    metadata: dict = None


class ResponseRequest(BaseModel):
    candidate_id: str
    response: str


@app.post("/interview/start")
async def start_interview(data: InterviewStart):
    """Start new interview session"""
    interview = create_interview_session(f"candidate_{data.candidate_id}")
    interviews[data.candidate_id] = interview

    return {
        "session_id": interview.validator.session_id,
        "status": "started",
        "questions_required": 5,
    }


@app.post("/interview/question")
async def add_question(data: QuestionRequest):
    """Add question to interview"""
    interview = interviews.get(data.candidate_id)
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")

    try:
        result = interview.ask_question(data.question, data.metadata)
        return result
    except QuestionValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/interview/response")
async def add_response(data: ResponseRequest):
    """Record candidate response"""
    interview = interviews.get(data.candidate_id)
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")

    interview.record_response(data.response)
    return {"success": True, "status": interview.get_status()}


@app.get("/interview/status/{candidate_id}")
async def get_status(candidate_id: str):
    """Get interview status"""
    interview = interviews.get(candidate_id)
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")

    return interview.get_status()


@app.post("/interview/finalize/{candidate_id}")
async def finalize(candidate_id: str):
    """Finalize interview"""
    interview = interviews.get(candidate_id)
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")

    try:
        results = interview.finalize_interview()
        del interviews[candidate_id]
        return results
    except QuestionValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
```

### Scenario 4: CLI Application

```python
#!/usr/bin/env python3
from question_validator import create_interview_session, QuestionValidationError


def run_cli_interview():
    """Run interview from command line"""
    print("=" * 60)
    print("AI Interview System - CLI Mode")
    print("=" * 60)

    # Get candidate info
    candidate_name = input("\nCandidate name: ").strip()

    # Create interview session
    interview = create_interview_session(f"cli_{candidate_name.replace(' ', '_')}")
    print(f"\nSession started: {interview.validator.session_id}")
    print(f"Questions required: 5\n")

    # Question bank
    question_bank = [
        "Tell me about yourself.",
        "What are your technical strengths?",
        "Describe a challenging project you worked on.",
        "How do you handle difficult team situations?",
        "Where do you see yourself in 5 years?",
    ]

    # Conduct interview
    for i, question in enumerate(question_bank, 1):
        print("-" * 60)
        print(f"\nQuestion {i}/{5}")
        print(f"Q: {question}")

        try:
            # Add question
            interview.ask_question(question)

            # Get response
            response = input("A: ").strip()
            interview.record_response(response)

            # Show status
            status = interview.get_status()
            print(f"\nProgress: {status['questions_asked']}/5 complete")

        except QuestionValidationError as e:
            print(f"\nError: {e}")
            break

    # Finalize
    print("\n" + "=" * 60)
    if interview.validator.is_complete():
        results = interview.finalize_interview()
        print("Interview completed successfully!")
        print(f"Session ID: {results['session_summary']['session_id']}")
        print(f"Questions asked: {results['session_summary']['questions_asked']}")
    else:
        remaining = interview.validator.get_remaining_questions()
        print(f"Interview incomplete! {remaining} questions remaining.")


if __name__ == "__main__":
    run_cli_interview()
```

### Scenario 5: Chatbot Integration (Discord Bot Example)

```python
import discord
from discord.ext import commands
from question_validator import create_interview_session, QuestionValidationError

bot = commands.Bot(command_prefix="!")
active_interviews = {}


@bot.command()
async def start_interview(ctx):
    """Start an interview"""
    user_id = ctx.author.id

    if user_id in active_interviews:
        await ctx.send("You already have an active interview! Use !status to check progress.")
        return

    interview = create_interview_session(f"discord_{user_id}")
    active_interviews[user_id] = interview

    await ctx.send(
        f"✅ Interview started!\n"
        f"Session: {interview.validator.session_id}\n"
        f"You will be asked exactly 5 questions.\n"
        f"Use `!ask <question>` to proceed."
    )


@bot.command()
async def ask(ctx, *, question: str):
    """Ask a question"""
    user_id = ctx.author.id
    interview = active_interviews.get(user_id)

    if not interview:
        await ctx.send("❌ No active interview! Use !start_interview first.")
        return

    try:
        result = interview.ask_question(question)
        await ctx.send(
            f"✅ Question {result['question_number']} added!\n"
            f"Remaining: {result['remaining']}\n"
            f"Complete: {'Yes' if result['is_complete'] else 'No'}"
        )
    except QuestionValidationError as e:
        await ctx.send(f"❌ Error: {e}")


@bot.command()
async def status(ctx):
    """Check interview status"""
    user_id = ctx.author.id
    interview = active_interviews.get(user_id)

    if not interview:
        await ctx.send("❌ No active interview!")
        return

    status = interview.get_status()
    await ctx.send(
        f"📊 Interview Status\n"
        f"Questions: {status['questions_asked']}/5\n"
        f"Remaining: {status['questions_remaining']}\n"
        f"Complete: {'Yes' if status['is_complete'] else 'No'}"
    )


bot.run("YOUR_BOT_TOKEN")
```

## 🔄 Migration from Existing System

If you have an existing interview system, here's how to migrate:

```python
# Old system (without validation)
class OldInterviewSystem:
    def __init__(self):
        self.questions = []

    def add_question(self, question):
        self.questions.append(question)  # No validation!


# New system (with validation)
from question_validator import InterviewManager


class NewInterviewSystem:
    def __init__(self):
        self.interview = InterviewManager()

    def add_question(self, question):
        try:
            return self.interview.ask_question(question)
        except QuestionValidationError as e:
            # Handle validation error
            print(f"Validation failed: {e}")
            return None

    def is_ready_to_finalize(self):
        return self.interview.validator.is_complete()
```

## 📊 Database Schema Suggestion

If storing interview data:

```sql
-- Interviews table
CREATE TABLE interviews (
    id SERIAL PRIMARY KEY,
    session_id VARCHAR(100) UNIQUE NOT NULL,
    candidate_id VARCHAR(100) NOT NULL,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    status VARCHAR(20) DEFAULT 'in_progress',
    is_valid BOOLEAN DEFAULT FALSE
);

-- Questions table
CREATE TABLE questions (
    id SERIAL PRIMARY KEY,
    interview_id INTEGER REFERENCES interviews(id),
    question_number INTEGER NOT NULL,
    question_text TEXT NOT NULL,
    asked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    metadata JSONB
);

-- Responses table
CREATE TABLE responses (
    id SERIAL PRIMARY KEY,
    question_id INTEGER REFERENCES questions(id),
    response_text TEXT NOT NULL,
    responded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

## 🎯 Best Practices

1. **Always validate before finalizing**
```python
if interview.validator.is_complete():
    results = interview.finalize_interview()
else:
    # Handle incomplete interview
    pass
```

2. **Use proper error handling**
```python
try:
    interview.ask_question(question)
except QuestionValidationError as e:
    logger.error(f"Validation error: {e}")
    # Notify user
```

3. **Store session IDs for auditing**
```python
session_id = interview.validator.session_id
save_to_audit_log(session_id, candidate_id)
```

4. **Check status before operations**
```python
if interview.can_continue():
    interview.ask_question(next_question)
```

## 🚀 Production Deployment Checklist

- [ ] Use persistent storage (Redis/Database) instead of in-memory
- [ ] Store LLM credentials in a secret manager, never in code
- [ ] Add logging for all validation and LLM errors
- [ ] Add a fallback question bank for provider outages
- [ ] Implement session timeout handling
- [ ] Add rate limiting on API endpoints
- [ ] Set up monitoring for incomplete interviews
- [ ] Create backup strategy for session data
- [ ] Add authentication/authorization
- [ ] Implement audit trails
- [ ] Set up error alerting
- [ ] Load test the validation system

---

For more examples, see `examples.py` in the package.
