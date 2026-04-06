"""
Unit Tests for Question Count & Validation System
==================================================
Comprehensive test suite to ensure the module works correctly.
"""

import unittest
from question_validator import (
    QuestionValidator,
    InterviewManager,
    QuestionValidationError,
    ValidationStatus,
    validate_question_count,
    create_interview_session
)


class TestQuestionValidator(unittest.TestCase):
    """Test cases for QuestionValidator class"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.validator = QuestionValidator()
    
    def test_initial_state(self):
        """Test initial state of validator"""
        self.assertEqual(self.validator.get_questions_asked(), 0)
        self.assertEqual(self.validator.get_remaining_questions(), 5)
        self.assertTrue(self.validator.can_ask_question())
        self.assertFalse(self.validator.is_complete())
    
    def test_add_single_question(self):
        """Test adding a single question"""
        result = self.validator.add_question("Test question?")
        
        self.assertTrue(result['success'])
        self.assertEqual(result['question_number'], 1)
        self.assertEqual(result['remaining'], 4)
        self.assertFalse(result['is_complete'])
    
    def test_add_exactly_five_questions(self):
        """Test adding exactly 5 questions"""
        questions = [f"Question {i}?" for i in range(1, 6)]
        
        for i, question in enumerate(questions, 1):
            result = self.validator.add_question(question)
            self.assertEqual(result['question_number'], i)
            self.assertEqual(result['remaining'], 5 - i)
        
        self.assertTrue(self.validator.is_complete())
        self.assertEqual(self.validator.get_questions_asked(), 5)
        self.assertFalse(self.validator.can_ask_question())
    
    def test_exceed_question_limit(self):
        """Test that adding more than 5 questions raises error"""
        # Add 5 questions
        for i in range(1, 6):
            self.validator.add_question(f"Question {i}?")
        
        # Try to add 6th question
        with self.assertRaises(QuestionValidationError) as context:
            self.validator.add_question("Question 6?")
        
        self.assertIn("already complete", str(context.exception).lower())
    
    def test_empty_question(self):
        """Test that empty questions are rejected"""
        with self.assertRaises(QuestionValidationError):
            self.validator.add_question("")
        
        with self.assertRaises(QuestionValidationError):
            self.validator.add_question("   ")
    
    def test_validation_status(self):
        """Test validation status at different stages"""
        # Too few questions
        self.validator.add_question("Q1")
        self.assertEqual(
            self.validator.validate_session(),
            ValidationStatus.INVALID_TOO_FEW
        )
        
        # Exactly 5 questions
        for i in range(2, 6):
            self.validator.add_question(f"Q{i}")
        self.assertEqual(
            self.validator.validate_session(),
            ValidationStatus.VALID
        )
    
    def test_session_summary(self):
        """Test session summary generation"""
        self.validator.add_question("Test question?")
        summary = self.validator.get_session_summary()
        
        self.assertIn('session_id', summary)
        self.assertIn('questions_asked', summary)
        self.assertIn('is_complete', summary)
        self.assertIn('validation_status', summary)
        self.assertEqual(summary['questions_asked'], 1)
        self.assertFalse(summary['is_complete'])
    
    def test_reset_session(self):
        """Test session reset functionality"""
        # Add some questions
        for i in range(1, 4):
            self.validator.add_question(f"Question {i}?")
        
        old_session_id = self.validator.session_id
        
        # Reset
        self.validator.reset_session()
        
        # Verify reset
        self.assertEqual(self.validator.get_questions_asked(), 0)
        self.assertFalse(self.validator.is_complete())
        self.assertNotEqual(self.validator.session_id, old_session_id)
    
    def test_question_metadata(self):
        """Test adding questions with metadata"""
        metadata = {"category": "technical", "difficulty": "hard"}
        result = self.validator.add_question("Test question?", metadata)
        
        summary = self.validator.get_session_summary()
        self.assertEqual(summary['questions'][0]['metadata'], metadata)
    
    def test_force_complete(self):
        """Test force complete functionality"""
        # Should fail with less than 5 questions
        self.validator.add_question("Q1")
        self.assertFalse(self.validator.force_complete())
        
        # Should succeed with exactly 5 questions
        for i in range(2, 6):
            self.validator.add_question(f"Q{i}")
        self.assertTrue(self.validator.force_complete())
        self.assertTrue(self.validator.is_complete())


class TestInterviewManager(unittest.TestCase):
    """Test cases for InterviewManager class"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.manager = InterviewManager()
    
    def test_ask_question(self):
        """Test asking a question through manager"""
        result = self.manager.ask_question("Test question?")
        
        self.assertTrue(result['success'])
        self.assertEqual(result['question_number'], 1)
        self.assertIn('session_id', result)
    
    def test_record_response(self):
        """Test recording responses"""
        self.manager.ask_question("Test question?")
        self.manager.record_response("Test response")
        
        # Response should be recorded
        self.assertEqual(len(self.manager._responses), 1)
        self.assertEqual(self.manager._responses[0]['response'], "Test response")
    
    def test_can_continue(self):
        """Test can_continue flag"""
        self.assertTrue(self.manager.can_continue())
        
        # Add 5 questions
        for i in range(1, 6):
            self.manager.ask_question(f"Question {i}?")
        
        self.assertFalse(self.manager.can_continue())
    
    def test_must_continue(self):
        """Test must_continue flag"""
        self.assertTrue(self.manager.must_continue())
        
        # Add 5 questions
        for i in range(1, 6):
            self.manager.ask_question(f"Question {i}?")
        
        self.assertFalse(self.manager.must_continue())
    
    def test_finalize_incomplete_interview(self):
        """Test that finalizing incomplete interview raises error"""
        self.manager.ask_question("Only one question")
        
        with self.assertRaises(QuestionValidationError) as context:
            self.manager.finalize_interview()
        
        self.assertIn("incomplete", str(context.exception).lower())
    
    def test_finalize_complete_interview(self):
        """Test successful finalization"""
        # Complete the interview
        for i in range(1, 6):
            self.manager.ask_question(f"Question {i}?")
            self.manager.record_response(f"Response {i}")
        
        result = self.manager.finalize_interview()
        
        self.assertEqual(result['completion_status'], 'complete')
        self.assertIn('session_summary', result)
        self.assertIn('responses', result)
        self.assertEqual(len(result['responses']), 5)
    
    def test_get_status(self):
        """Test status retrieval"""
        status = self.manager.get_status()
        
        self.assertIn('questions_asked', status)
        self.assertIn('questions_remaining', status)
        self.assertIn('can_continue', status)
        self.assertIn('must_continue', status)
        self.assertIn('is_complete', status)


class TestUtilityFunctions(unittest.TestCase):
    """Test cases for utility functions"""
    
    def test_create_interview_session(self):
        """Test session creation factory"""
        session = create_interview_session()
        
        self.assertIsInstance(session, InterviewManager)
        self.assertIsNotNone(session.validator.session_id)
    
    def test_create_interview_session_with_id(self):
        """Test session creation with custom ID"""
        custom_id = "test_session_123"
        session = create_interview_session(custom_id)
        
        self.assertEqual(session.validator.session_id, custom_id)
    
    def test_validate_question_count_valid(self):
        """Test validation with valid question count"""
        questions = [f"Question {i}?" for i in range(1, 6)]
        result = validate_question_count(questions)
        
        self.assertTrue(result['valid'])
        self.assertEqual(result['questions_count'], 5)
    
    def test_validate_question_count_too_few(self):
        """Test validation with too few questions"""
        questions = ["Q1?", "Q2?", "Q3?"]
        result = validate_question_count(questions)
        
        self.assertFalse(result['valid'])
        self.assertEqual(result['questions_count'], 3)
    
    def test_validate_question_count_too_many(self):
        """Test validation with too many questions"""
        questions = [f"Question {i}?" for i in range(1, 8)]
        result = validate_question_count(questions)
        
        self.assertFalse(result['valid'])
        self.assertIn('error', result)


class TestEdgeCases(unittest.TestCase):
    """Test edge cases and boundary conditions"""
    
    def test_unicode_questions(self):
        """Test questions with unicode characters"""
        validator = QuestionValidator()
        
        unicode_question = "你好吗？ (How are you?)"
        result = validator.add_question(unicode_question)
        
        self.assertTrue(result['success'])
        self.assertEqual(
            validator.get_question_list()[0],
            unicode_question
        )
    
    def test_very_long_question(self):
        """Test very long question text"""
        validator = QuestionValidator()
        
        long_question = "This is a very long question " * 100
        result = validator.add_question(long_question)
        
        self.assertTrue(result['success'])
    
    def test_session_id_uniqueness(self):
        """Test that session IDs are unique"""
        validator1 = QuestionValidator()
        validator2 = QuestionValidator()
        
        self.assertNotEqual(validator1.session_id, validator2.session_id)
    
    def test_concurrent_validators(self):
        """Test multiple validators can work independently"""
        v1 = QuestionValidator()
        v2 = QuestionValidator()
        
        v1.add_question("V1 Q1")
        v2.add_question("V2 Q1")
        v2.add_question("V2 Q2")
        
        self.assertEqual(v1.get_questions_asked(), 1)
        self.assertEqual(v2.get_questions_asked(), 2)


def run_tests():
    """Run all tests and print results"""
    # Create test suite
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Add all test cases
    suite.addTests(loader.loadTestsFromTestCase(TestQuestionValidator))
    suite.addTests(loader.loadTestsFromTestCase(TestInterviewManager))
    suite.addTests(loader.loadTestsFromTestCase(TestUtilityFunctions))
    suite.addTests(loader.loadTestsFromTestCase(TestEdgeCases))
    
    # Run tests with verbose output
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # Print summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    print(f"Tests run: {result.testsRun}")
    print(f"Successes: {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print("=" * 60)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_tests()
    exit(0 if success else 1)
