# Question Count & Validation System

A robust Python module for AI interview systems that enforces strict question count validation. Ensures exactly 5 questions are asked during every interview session - no more, no less.

## 📋 Features

- **Strict Validation**: Enforces exactly 5 questions per interview session
- **Error Prevention**: Raises exceptions when attempting to exceed or under-deliver on question count
- **Session Management**: Track questions, responses, and interview state
- **Metadata Support**: Attach custom metadata to questions (categories, difficulty, etc.)
- **Complete Audit Trail**: Full session history with timestamps
- **Easy Integration**: Simple API designed for seamless integration into existing systems

## 🚀 Quick Start

### Basic Usage

```python
from question_validator import QuestionValidator

# Create a validator instance
validator = QuestionValidator()

# Add questions
questions = [
    "Tell me about yourself.",
    "What are your greatest strengths?",
    "Describe a challenging project.",
    "Where do you see yourself in 5 years?",
    "Why should we hire you?"
]

for question in questions:
    result = validator.add_question(question)
    print(f"Question {result['question_number']}: {result['remaining']} remaining")

# Check if interview is complete
if validator.is_complete():
    print("Interview complete!")
```

### Using Interview Manager (Recommended)

```python
from question_validator import create_interview_session

# Create an interview session
interview = create_interview_session()

# Ask questions and record responses
interview.ask_question("Tell me about yourself.")
interview.record_response("I'm a software engineer...")

# Check status
status = interview.get_status()
print(f"Questions asked: {status['questions_asked']}/5")
print(f"Can continue: {status['can_continue']}")

# Finalize when complete (requires exactly 5 questions)
if not interview.must_continue():
    results = interview.finalize_interview()
```

## 📚 API Reference

### QuestionValidator

Main validation class that enforces question count rules.

#### Methods

- **`add_question(question: str, metadata: dict = None)`**
  - Add a question to the session
  - Raises `QuestionValidationError` if limit exceeded or question is empty
  - Returns: `dict` with success status, question number, remaining count

- **`can_ask_question() -> bool`**
  - Check if more questions can be added
  - Returns: `True` if count < 5, `False` otherwise

- **`get_remaining_questions() -> int`**
  - Get number of questions remaining
  - Returns: Integer from 0 to 5

- **`get_questions_asked() -> int`**
  - Get number of questions already asked
  - Returns: Integer from 0 to 5

- **`is_complete() -> bool`**
  - Check if interview is complete (exactly 5 questions)
  - Returns: `True` if complete, `False` otherwise

- **`validate_session() -> ValidationStatus`**
  - Validate current session
  - Returns: `VALID`, `INVALID_TOO_FEW`, or `INVALID_TOO_MANY`

- **`get_session_summary() -> dict`**
  - Get complete session information
  - Returns: Dictionary with all session details

- **`reset_session()`**
  - Reset validator to start new interview
  - Generates new session ID

### InterviewManager

High-level manager for conducting interviews.

#### Methods

- **`ask_question(question: str, metadata: dict = None) -> dict`**
  - Ask a question with validation
  - Returns: Question info and session status

- **`record_response(response: str, question_number: int = None)`**
  - Record candidate's response to a question

- **`can_continue() -> bool`**
  - Check if interview can continue

- **`must_continue() -> bool`**
  - Check if interview must continue (incomplete)

- **`finalize_interview() -> dict`**
  - Finalize and get complete results
  - Raises error if not exactly 5 questions

- **`get_status() -> dict`**
  - Get current interview status

### Utility Functions

- **`create_interview_session(session_id: str = None) -> InterviewManager`**
  - Factory function to create new interview session

- **`validate_question_count(questions: list) -> dict`**
  - Standalone validation for question lists
  - Returns validation results

## 🛡️ Error Handling

The module raises `QuestionValidationError` in these scenarios:

1. **Too many questions**: Attempting to add more than 5 questions
2. **Empty question**: Trying to add blank or whitespace-only question
3. **Interview complete**: Adding questions after reaching limit
4. **Incomplete finalization**: Finalizing before 5 questions asked

### Example Error Handling

```python
from question_validator import QuestionValidator, QuestionValidationError

validator = QuestionValidator()

try:
    # Add questions
    for i in range(6):  # Intentionally trying to add 6
        validator.add_question(f"Question {i+1}")
except QuestionValidationError as e:
    print(f"Validation error: {e}")
    # Handle the error appropriately
```

## 🔧 Integration Example

```python
from question_validator import InterviewManager

class AIInterviewSystem:
    def __init__(self):
        self.interview = InterviewManager()
    
    def conduct_interview(self, candidate_id):
        questions = self.get_questions_for_candidate(candidate_id)
        
        for question in questions:
            # Check if we can ask more questions
            if not self.interview.can_continue():
                break
            
            # Ask the question
            self.interview.ask_question(question['text'], question['metadata'])
            
            # Get response from candidate (your implementation)
            response = self.get_candidate_response()
            
            # Record response
            self.interview.record_response(response)
        
        # Validate completion
        if self.interview.validator.is_complete():
            return self.interview.finalize_interview()
        else:
            remaining = self.interview.validator.get_remaining_questions()
            raise Exception(f"Interview incomplete: {remaining} questions remaining")
```

## 📊 Session Data Structure

The session summary includes:

```python
{
    "session_id": "interview_20260406_123456_789",
    "required_questions": 5,
    "questions_asked": 5,
    "questions_remaining": 0,
    "is_complete": True,
    "validation_status": "valid",
    "is_valid": True,
    "start_time": "2026-04-06T12:34:56.789",
    "questions": [
        {
            "question_number": 1,
            "question_text": "Tell me about yourself.",
            "timestamp": "2026-04-06T12:35:00.123",
            "metadata": {"category": "introduction"}
        },
        # ... more questions
    ]
}
```

## ✅ Validation Statuses

- **`VALID`**: Exactly 5 questions asked
- **`INVALID_TOO_FEW`**: Less than 5 questions
- **`INVALID_TOO_MANY`**: More than 5 questions (shouldn't happen with proper usage)
- **`INVALID_ALREADY_COMPLETE`**: Attempting to add after completion

## 🧪 Testing

Run the comprehensive test suite:

```bash
python test_question_validator.py
```

Run examples to see the module in action:

```bash
python examples.py
```

## 📝 Requirements

- Python 3.6+
- No external dependencies (uses only standard library)

## 🎯 Use Cases

1. **AI Interview Platforms**: Ensure consistent interview length
2. **Assessment Systems**: Standardize evaluation process
3. **Chatbot Workflows**: Control conversation flow
4. **Survey Systems**: Enforce question count limits
5. **Quality Assurance**: Validate interview completeness

## 🔒 Thread Safety

**Note**: This module is NOT thread-safe by default. If you need concurrent access:

```python
import threading

class ThreadSafeValidator:
    def __init__(self):
        self.validator = QuestionValidator()
        self.lock = threading.Lock()
    
    def add_question(self, question):
        with self.lock:
            return self.validator.add_question(question)
```

## 📈 Best Practices

1. **Always use try-except** when adding questions
2. **Check `can_continue()`** before asking next question
3. **Validate completion** before finalizing interview
4. **Store session_id** for audit trails
5. **Add metadata** for better analytics
6. **Use InterviewManager** for complete workflow

## 🤝 Contributing

When extending this module:

1. Maintain the strict 5-question limit
2. Add comprehensive tests for new features
3. Update documentation
4. Follow existing code style

## 📄 License

This module is part of the AI Interview System project.

## 🐛 Troubleshooting

### "Interview already complete" error
- Check if you've already added 5 questions
- Use `is_complete()` to verify status before adding

### "Question cannot be empty" error
- Ensure question text is not blank
- Strip whitespace before passing

### "Cannot finalize incomplete interview" error
- Verify exactly 5 questions have been asked
- Use `get_status()` to check current count

## 📞 Support

For issues or questions, please refer to the examples and test files included in this package.

---

**Version**: 1.0.0  
**Last Updated**: April 6, 2026
