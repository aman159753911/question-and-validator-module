"""
Example Usage and Tests for Question Count & Validation System
===============================================================
This file demonstrates how to use the question_validator module
in your AI interview system.
"""

from question_validator import (
    QuestionValidator,
    InterviewManager,
    QuestionValidationError,
    create_interview_session,
    validate_question_count
)


def example_basic_usage():
    """Example 1: Basic usage with QuestionValidator"""
    print("=" * 60)
    print("EXAMPLE 1: Basic QuestionValidator Usage")
    print("=" * 60)
    
    validator = QuestionValidator()
    
    questions = [
        "Tell me about yourself.",
        "What are your greatest strengths?",
        "Describe a challenging project you worked on.",
        "Where do you see yourself in 5 years?",
        "Why should we hire you?"
        "What is your name?"
    ]
    
    for i, question in enumerate(questions, 1):
        print(f"\nAsking question {i}...")
        result = validator.add_question(question)
        print(f"  ✓ Question added: {result['question_number']}")
        print(f"  Remaining: {result['remaining']}")
        print(f"  Complete: {result['is_complete']}")
    
    print("\n" + "-" * 60)
    print("Session Summary:")
    summary = validator.get_session_summary()
    print(f"  Session ID: {summary['session_id']}")
    print(f"  Questions Asked: {summary['questions_asked']}/{summary['required_questions']}")
    print(f"  Status: {summary['validation_status']}")
    print(f"  Valid: {summary['is_valid']}")


def example_too_many_questions():
    """Example 2: Attempting to add more than 5 questions"""
    print("\n" + "=" * 60)
    print("EXAMPLE 2: Attempting Too Many Questions")
    print("=" * 60)
    
    validator = QuestionValidator()
    
    questions = [
        "Question 1",
        "Question 2",
        "Question 3",
        "Question 4",
        "Question 5",
        "Question 6"  # This should fail
    ]
    
    for i, question in enumerate(questions, 1):
        try:
            result = validator.add_question(question)
            print(f"✓ Question {i} added successfully")
        except QuestionValidationError as e:
            print(f"✗ Question {i} REJECTED: {e}")


def example_interview_manager():
    """Example 3: Using InterviewManager for complete workflow"""
    print("\n" + "=" * 60)
    print("EXAMPLE 3: Complete Interview Workflow with InterviewManager")
    print("=" * 60)
    
    # Create interview session
    interview = create_interview_session()
    
    questions = [
        ("Tell me about yourself.", {"category": "introduction", "difficulty": "easy"}),
        ("What programming languages are you proficient in?", {"category": "technical", "difficulty": "medium"}),
        ("Explain OOP principles.", {"category": "technical", "difficulty": "medium"}),
        ("Describe your ideal work environment.", {"category": "cultural_fit", "difficulty": "easy"}),
        ("What are your salary expectations?", {"category": "closing", "difficulty": "easy"}),
    ]
    
    responses = [
        "I'm a software engineer with 5 years of experience...",
        "I'm proficient in Python, Java, and JavaScript...",
        "OOP stands for Object-Oriented Programming...",
        "I thrive in collaborative environments...",
        "I'm looking for a competitive salary in the range of..."
    ]
    
    # Conduct interview
    for idx, (question, metadata) in enumerate(questions):
        print(f"\n--- Question {idx + 1} ---")
        
        # Check if we can continue
        if not interview.can_continue():
            print("Cannot ask more questions - limit reached!")
            break
        
        # Ask question
        result = interview.ask_question(question, metadata)
        print(f"Asked: {question}")
        print(f"Remaining: {result['remaining']}")
        
        # Record response
        interview.record_response(responses[idx])
        print(f"Response recorded: {responses[idx][:50]}...")
    
    # Check status
    print("\n" + "-" * 60)
    status = interview.get_status()
    print(f"Interview Status:")
    print(f"  Complete: {status['is_complete']}")
    print(f"  Can Continue: {status['can_continue']}")
    print(f"  Must Continue: {status['must_continue']}")
    
    # Finalize
    if not interview.must_continue():
        print("\n" + "-" * 60)
        print("Finalizing interview...")
        final_results = interview.finalize_interview()
        print(f"✓ Interview finalized successfully!")
        print(f"  Session: {final_results['session_summary']['session_id']}")
        print(f"  Status: {final_results['completion_status']}")


def example_validation_checks():
    """Example 4: Using validation functions"""
    print("\n" + "=" * 60)
    print("EXAMPLE 4: Standalone Validation Functions")
    print("=" * 60)
    
    # Test valid question list
    valid_questions = [f"Question {i}" for i in range(1, 6)]
    result = validate_question_count(valid_questions)
    print(f"\nValidating 5 questions:")
    print(f"  Valid: {result['valid']}")
    print(f"  Count: {result['questions_count']}/{result['required_count']}")
    
    # Test invalid question list (too few)
    invalid_questions = [f"Question {i}" for i in range(1, 4)]
    result = validate_question_count(invalid_questions)
    print(f"\nValidating 3 questions:")
    print(f"  Valid: {result['valid']}")
    print(f"  Count: {result['questions_count']}/{result['required_count']}")


def example_error_handling():
    """Example 5: Proper error handling"""
    print("\n" + "=" * 60)
    print("EXAMPLE 5: Error Handling Best Practices")
    print("=" * 60)
    
    validator = QuestionValidator()
    
    # Add 5 questions successfully
    for i in range(1, 6):
        validator.add_question(f"Question {i}")
    
    print(f"✓ Successfully added 5 questions")
    print(f"  Is complete: {validator.is_complete()}")
    
    # Try to add another question
    print("\nAttempting to add 6th question...")
    try:
        validator.add_question("Extra question")
        print("✗ Should have raised an error!")
    except QuestionValidationError as e:
        print(f"✓ Correctly caught error: {e}")
    
    # Try to add empty question
    print("\nAttempting to add empty question...")
    validator.reset_session()
    try:
        validator.add_question("")
        print("✗ Should have raised an error!")
    except QuestionValidationError as e:
        print(f"✓ Correctly caught error: {e}")


def example_real_world_integration():
    """Example 6: Real-world integration pattern"""
    print("\n" + "=" * 60)
    print("EXAMPLE 6: Real-World Integration Pattern")
    print("=" * 60)
    
    # Simulate AI-powered interview system
    class AIInterviewSystem:
        def __init__(self):
            self.interview = create_interview_session()
            self.question_bank = [
                "Tell me about yourself.",
                "What are your technical skills?",
                "Describe a challenging problem you solved.",
                "How do you handle team conflicts?",
                "What are your career goals?"
            ]
        
        def conduct_interview(self):
            print("Starting AI Interview System...")
            print(f"Session ID: {self.interview.validator.session_id}\n")
            
            for question in self.question_bank:
                # Pre-check validation
                if not self.interview.can_continue():
                    print("Interview complete - no more questions allowed")
                    break
                
                # Ask question
                print(f"Q{self.interview.validator.get_questions_asked() + 1}: {question}")
                self.interview.ask_question(question)
                
                # Simulate getting response (in real system, this would come from user)
                response = f"Sample response to: {question[:30]}..."
                self.interview.record_response(response)
                print(f"A: {response}\n")
            
            # Validate completion
            if self.interview.validator.is_complete():
                print("✓ Interview successfully completed!")
                final = self.interview.finalize_interview()
                return final
            else:
                remaining = self.interview.validator.get_remaining_questions()
                print(f"✗ Interview incomplete! {remaining} questions remaining.")
                return None
    
    # Run the system
    ai_system = AIInterviewSystem()
    results = ai_system.conduct_interview()
    
    if results:
        print("\n" + "-" * 60)
        print("Final Results:")
        print(f"  Total Questions: {results['session_summary']['questions_asked']}")
        print(f"  Total Responses: {len(results['responses'])}")
        print(f"  Validation: {results['session_summary']['validation_status']}")


if __name__ == "__main__":
    # Run all examples
    example_basic_usage()
    example_too_many_questions()
    example_interview_manager()
    example_validation_checks()
    example_error_handling()
    example_real_world_integration()
    
    print("\n" + "=" * 60)
    print("All examples completed successfully!")
    print("=" * 60)
