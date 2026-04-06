"""
Question Count & Validation System for AI Interview
====================================================
This module ensures that exactly 5 questions are asked during an AI interview.
It provides validation logic and tracking mechanisms to enforce strict limits.

Author: AI Interview System
Version: 1.0.0
"""

from typing import List, Optional, Dict, Any
from enum import Enum
from datetime import datetime


class ValidationStatus(Enum):
    """Enum for validation status"""
    VALID = "valid"
    INVALID_TOO_FEW = "invalid_too_few"
    INVALID_TOO_MANY = "invalid_too_many"
    INVALID_ALREADY_COMPLETE = "invalid_already_complete"


class QuestionValidationError(Exception):
    """Custom exception for question validation errors"""
    pass


class QuestionValidator:
    """
    Validates and tracks question count during AI interviews.
    Ensures exactly 5 questions are asked - no more, no less.
    """
    
    REQUIRED_QUESTION_COUNT = 5
    
    def __init__(self, session_id: Optional[str] = None):
        """
        Initialize the question validator.
        
        Args:
            session_id: Optional unique identifier for the interview session
        """
        self.session_id = session_id or self._generate_session_id()
        self._questions_asked: List[Dict[str, Any]] = []
        self._is_complete = False
        self._start_time = datetime.now()
        
    def _generate_session_id(self) -> str:
        """Generate a unique session ID"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        return f"interview_{timestamp}"
    
    def can_ask_question(self) -> bool:
        """
        Check if another question can be asked.
        
        Returns:
            bool: True if more questions can be asked, False otherwise
        """
        return len(self._questions_asked) < self.REQUIRED_QUESTION_COUNT and not self._is_complete
    
    def get_remaining_questions(self) -> int:
        """
        Get the number of remaining questions.
        
        Returns:
            int: Number of questions remaining
        """
        return max(0, self.REQUIRED_QUESTION_COUNT - len(self._questions_asked))
    
    def get_questions_asked(self) -> int:
        """
        Get the number of questions already asked.
        
        Returns:
            int: Number of questions asked so far
        """
        return len(self._questions_asked)
    
    def add_question(self, question: str, metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Add a question to the interview session with validation.
        
        Args:
            question: The question text to add
            metadata: Optional metadata about the question (e.g., category, difficulty)
            
        Returns:
            dict: Status information about the addition
            
        Raises:
            QuestionValidationError: If adding the question violates the limit
        """
        if self._is_complete:
            raise QuestionValidationError(
                f"Interview already complete. Cannot ask more questions. "
                f"Already asked {self.REQUIRED_QUESTION_COUNT} questions."
            )
        
        if len(self._questions_asked) >= self.REQUIRED_QUESTION_COUNT:
            raise QuestionValidationError(
                f"Question limit reached. Cannot ask more than {self.REQUIRED_QUESTION_COUNT} questions."
            )
        
        if not question or not question.strip():
            raise QuestionValidationError("Question cannot be empty")
        
        # Add the question
        question_data = {
            "question_number": len(self._questions_asked) + 1,
            "question_text": question.strip(),
            "timestamp": datetime.now().isoformat(),
            "metadata": metadata or {}
        }
        
        self._questions_asked.append(question_data)
        
        # Check if we've reached the limit
        if len(self._questions_asked) == self.REQUIRED_QUESTION_COUNT:
            self._is_complete = True
        
        return {
            "success": True,
            "question_number": question_data["question_number"],
            "remaining": self.get_remaining_questions(),
            "is_complete": self._is_complete
        }
    
    def validate_session(self) -> ValidationStatus:
        """
        Validate the current session status.
        
        Returns:
            ValidationStatus: The validation status of the session
        """
        count = len(self._questions_asked)
        
        if count == self.REQUIRED_QUESTION_COUNT:
            return ValidationStatus.VALID
        elif count < self.REQUIRED_QUESTION_COUNT:
            return ValidationStatus.INVALID_TOO_FEW
        else:
            return ValidationStatus.INVALID_TOO_MANY
    
    def is_complete(self) -> bool:
        """
        Check if the interview is complete (exactly 5 questions asked).
        
        Returns:
            bool: True if complete, False otherwise
        """
        return self._is_complete and len(self._questions_asked) == self.REQUIRED_QUESTION_COUNT
    
    def force_complete(self) -> bool:
        """
        Force mark the interview as complete (use with caution).
        Only succeeds if exactly 5 questions have been asked.
        
        Returns:
            bool: True if successfully marked complete, False otherwise
        """
        if len(self._questions_asked) == self.REQUIRED_QUESTION_COUNT:
            self._is_complete = True
            return True
        return False
    
    def get_session_summary(self) -> Dict[str, Any]:
        """
        Get a summary of the interview session.
        
        Returns:
            dict: Summary information about the session
        """
        validation_status = self.validate_session()
        
        return {
            "session_id": self.session_id,
            "required_questions": self.REQUIRED_QUESTION_COUNT,
            "questions_asked": len(self._questions_asked),
            "questions_remaining": self.get_remaining_questions(),
            "is_complete": self._is_complete,
            "validation_status": validation_status.value,
            "is_valid": validation_status == ValidationStatus.VALID,
            "start_time": self._start_time.isoformat(),
            "questions": self._questions_asked
        }
    
    def reset_session(self) -> None:
        """
        Reset the session (clear all questions and start fresh).
        Use this to start a new interview with the same validator instance.
        """
        self._questions_asked = []
        self._is_complete = False
        self.session_id = self._generate_session_id()
        self._start_time = datetime.now()
    
    def get_question_list(self) -> List[str]:
        """
        Get list of all questions asked.
        
        Returns:
            list: List of question texts
        """
        return [q["question_text"] for q in self._questions_asked]


class InterviewManager:
    """
    High-level manager for conducting AI interviews with strict question validation.
    Integrates with the QuestionValidator to ensure compliance.
    """
    
    def __init__(self, session_id: Optional[str] = None):
        """
        Initialize the interview manager.
        
        Args:
            session_id: Optional unique identifier for the interview session
        """
        self.validator = QuestionValidator(session_id)
        self._responses: List[Dict[str, Any]] = []
    
    def ask_question(self, question: str, metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Ask a question during the interview (with validation).
        
        Args:
            question: The question to ask
            metadata: Optional metadata about the question
            
        Returns:
            dict: Information about the question and session status
        """
        result = self.validator.add_question(question, metadata)
        
        return {
            **result,
            "session_id": self.validator.session_id,
            "question_text": question
        }
    
    def record_response(self, response: str, question_number: Optional[int] = None) -> None:
        """
        Record a candidate's response to a question.
        
        Args:
            response: The candidate's response text
            question_number: Optional question number (defaults to last question)
        """
        if question_number is None:
            question_number = self.validator.get_questions_asked()
        
        self._responses.append({
            "question_number": question_number,
            "response": response,
            "timestamp": datetime.now().isoformat()
        })
    
    def can_continue(self) -> bool:
        """Check if the interview can continue (more questions available)"""
        return self.validator.can_ask_question()
    
    def must_continue(self) -> bool:
        """Check if the interview must continue (haven't reached required count)"""
        return not self.validator.is_complete()
    
    def finalize_interview(self) -> Dict[str, Any]:
        """
        Finalize the interview and get complete results.
        
        Returns:
            dict: Complete interview data with validation results
            
        Raises:
            QuestionValidationError: If interview is incomplete
        """
        if not self.validator.is_complete():
            raise QuestionValidationError(
                f"Cannot finalize incomplete interview. "
                f"Asked {self.validator.get_questions_asked()}/{self.validator.REQUIRED_QUESTION_COUNT} questions."
            )
        
        return {
            "session_summary": self.validator.get_session_summary(),
            "responses": self._responses,
            "completion_status": "complete",
            "finalized_at": datetime.now().isoformat()
        }
    
    def get_status(self) -> Dict[str, Any]:
        """
        Get current interview status.
        
        Returns:
            dict: Current status information
        """
        return {
            "session_id": self.validator.session_id,
            "questions_asked": self.validator.get_questions_asked(),
            "questions_remaining": self.validator.get_remaining_questions(),
            "can_continue": self.can_continue(),
            "must_continue": self.must_continue(),
            "is_complete": self.validator.is_complete()
        }


# Utility functions for easy integration

def create_interview_session(session_id: Optional[str] = None) -> InterviewManager:
    """
    Factory function to create a new interview session.
    
    Args:
        session_id: Optional session identifier
        
    Returns:
        InterviewManager: New interview manager instance
    """
    return InterviewManager(session_id)


def validate_question_count(questions: List[str]) -> Dict[str, Any]:
    """
    Standalone function to validate a list of questions.
    
    Args:
        questions: List of question strings to validate
        
    Returns:
        dict: Validation results
    """
    validator = QuestionValidator()
    
    try:
        for question in questions:
            validator.add_question(question)
    except QuestionValidationError as e:
        return {
            "valid": False,
            "error": str(e),
            "questions_count": len(questions),
            "required_count": QuestionValidator.REQUIRED_QUESTION_COUNT
        }
    
    is_valid = validator.is_complete()
    
    return {
        "valid": is_valid,
        "questions_count": len(questions),
        "required_count": QuestionValidator.REQUIRED_QUESTION_COUNT,
        "status": "valid" if is_valid else "incomplete"
    }
