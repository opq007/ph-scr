"""
Unit tests for utility modules.

Tests for retry decorator and other utility functions.
"""

import unittest
import time
from typing import Optional
from src.utils.retry import retry, simple_retry
from src.utils.logger import setup_logger, get_logger


class TestRetryDecorator(unittest.TestCase):
    """Test retry decorator functionality."""

    def test_retry_on_success_first_attempt(self):
        """Test that function succeeds on first attempt."""
        call_count = 0

        @retry(max_retries=2, delay=0.1)
        def successful_function():
            nonlocal call_count
            call_count += 1
            return "success"

        result = successful_function()
        self.assertEqual(result, "success")
        self.assertEqual(call_count, 1)

    def test_retry_on_failure_then_success(self):
        """Test that function retries and eventually succeeds."""
        call_count = 0

        @retry(max_retries=2, delay=0.1)
        def function_fails_once():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ValueError("Temporary failure")
            return "success"

        result = function_fails_once()
        self.assertEqual(result, "success")
        self.assertEqual(call_count, 2)

    def test_retry_exhausted(self):
        """Test that all retries are exhausted before raising."""
        call_count = 0

        @retry(max_retries=2, delay=0.1)
        def always_fails():
            nonlocal call_count
            call_count += 1
            raise ValueError("Always fails")

        with self.assertRaises(ValueError):
            always_fails()

        self.assertEqual(call_count, 3)  # 1 initial + 2 retries

    def test_retry_with_specific_exception(self):
        """Test that only specified exceptions trigger retry."""
        call_count = 0

        @retry(max_retries=2, delay=0.1, exceptions=(ValueError,))
        def function_with_different_errors():
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise ValueError("Retry this")
            elif call_count == 2:
                raise TypeError("Don't retry this")

        with self.assertRaises(TypeError):
            function_with_different_errors()

        self.assertEqual(call_count, 2)  # Should retry ValueError only

    def test_retry_with_backoff(self):
        """Test exponential backoff in retry delays."""
        call_times = []

        @retry(max_retries=2, delay=0.1, backoff=2.0)
        def function_with_delays():
            call_times.append(time.time())
            if len(call_times) < 3:
                raise ValueError("Retry")

        with self.assertRaises(ValueError):
            function_with_delays()

        # Check that delays increase (with some tolerance for timing)
        if len(call_times) >= 2:
            delay1 = call_times[1] - call_times[0]
            self.assertGreater(delay1, 0.05)  # At least some delay

    def test_simple_retry_decorator(self):
        """Test simplified retry decorator."""
        call_count = 0

        @simple_retry(max_retries=1, delay=0.1)
        def function():
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise ValueError("Fail once")
            return "success"

        result = function()
        self.assertEqual(result, "success")
        self.assertEqual(call_count, 2)


class TestLogger(unittest.TestCase):
    """Test logger configuration."""

    def test_setup_logger_default(self):
        """Test logger setup with default parameters."""
        logger = setup_logger("test_logger")
        self.assertIsNotNone(logger)
        self.assertEqual(logger.name, "test_logger")

    def test_setup_logger_with_file(self):
        """Test logger setup with file output."""
        import tempfile
        import os

        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.log') as f:
            log_file = f.name

        try:
            logger = setup_logger("test_file_logger", log_file=log_file)
            self.assertIsNotNone(logger)
            self.assertEqual(len(logger.handlers), 2)  # Console + File
        finally:
            if os.path.exists(log_file):
                os.remove(log_file)

    def test_get_logger_default(self):
        """Test getting default logger."""
        logger = get_logger()
        self.assertIsNotNone(logger)

    def test_get_logger_named(self):
        """Test getting named logger."""
        logger = get_logger("custom_logger")
        self.assertIsNotNone(logger)
        self.assertEqual(logger.name, "custom_logger")


if __name__ == '__main__':
    unittest.main()