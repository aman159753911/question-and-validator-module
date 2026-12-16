"""Question Count & Validation System for AI interviews.

The package guarantees that an interview asks exactly the configured number of
questions (5 by default), and can optionally generate and evaluate them with any
OpenAI-compatible LLM.

Example::

    from question_validator import LLMInterviewer
    from question_validator.llm import LLMConfig, build_client

    interviewer = LLMInterviewer(build_client(LLMConfig.from_env()))
    result = interviewer.run(lambda question: input(question))
"""

from __future__ import annotations

from .interviewer import EvaluationReport, LLMInterviewer, QuestionEvaluation
from .manager import InterviewManager, create_interview_session
from .models import (
    DuplicateResponseError,
    EmptyQuestionError,
    InterviewCompleteError,
    InvalidResponseError,
    QuestionRecord,
    QuestionValidationError,
    ResponseRecord,
    ValidationStatus,
)
from .question_bank import DEFAULT_QUESTION_BANK
from .validator import QuestionValidator, validate_question_count

__version__ = "2.0.0"

__all__ = [
    "DEFAULT_QUESTION_BANK",
    "DuplicateResponseError",
    "EmptyQuestionError",
    "EvaluationReport",
    "InterviewCompleteError",
    "InterviewManager",
    "InvalidResponseError",
    "LLMInterviewer",
    "QuestionEvaluation",
    "QuestionRecord",
    "QuestionValidationError",
    "QuestionValidator",
    "ResponseRecord",
    "ValidationStatus",
    "__version__",
    "create_interview_session",
    "validate_question_count",
]
