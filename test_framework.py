#!/usr/bin/env python3
"""
Testing Framework for TutorGPT

Provides comprehensive testing utilities, fixtures,
and test infrastructure for the application.
"""

import unittest
import asyncio
import tempfile
import shutil
import json
import os
import time
import logging
from typing import Dict, Any, Optional, List, Callable, Generator
from unittest.mock import Mock, MagicMock, patch
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

# Test configuration
TEST_CONFIG = {
    "redis": {
        "host": "localhost",
        "port": 6379,
        "db": 15,  # Use different DB for tests
        "decode_responses": True
    },
    "llm": {
        "default_model": "test-model",
        "fallback_models": ["test-fallback"],
        "timeout": 5,
        "max_retries": 1
    },
    "cache": {
        "default_ttl": 60,
        "max_size": 100
    },
    "test_mode": True
}

@dataclass
class TestResult:
    """Test result data"""
    test_name: str
    passed: bool
    duration: float
    error: Optional[str] = None
    output: Optional[str] = None

class MockLLMService:
    """Mock LLM service for testing"""
    
    def __init__(self):
        self.call_count = 0
        self.responses = {}
        self.default_response = {
            "content": "Test response",
            "model": "test-model",
            "usage": {"tokens": 100}
        }
    
    def set_response(self, operation_mode: str, response: Dict[str, Any]) -> None:
        """Set mock response for operation mode"""
        self.responses[operation_mode] = response
    
    def generate_structured_content(self, prompt: str, operation_mode: str, 
                                  **kwargs) -> Dict[str, Any]:
        """Mock structured content generation"""
        self.call_count += 1
        
        if operation_mode in self.responses:
            return self.responses[operation_mode]
        
        # Default responses based on operation mode
        if operation_mode == "VIDEO":
            return {
                "scenes": [
                    {
                        "type": "text",
                        "content": "Test scene",
                        "duration": 3.0
                    }
                ],
                "total_duration": 3.0
            }
        elif operation_mode == "AUDIO":
            return {
                "text": "Test audio content",
                "voice_settings": {"speed": 1.0}
            }
        else:
            return self.default_response
    
    def generate_content(self, prompt: str, **kwargs) -> str:
        """Mock content generation"""
        self.call_count += 1
        return "Test generated content"

class MockCacheManager:
    """Mock cache manager for testing"""
    
    def __init__(self):
        self.cache = {}
        self.call_count = 0
    
    def get(self, key: str) -> Optional[Any]:
        """Get from cache"""
        self.call_count += 1
        return self.cache.get(key)
    
    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """Set cache value"""
        self.call_count += 1
        self.cache[key] = value
    
    def delete(self, key: str) -> None:
        """Delete from cache"""
        self.call_count += 1
        self.cache.pop(key, None)
    
    def clear(self) -> None:
        """Clear cache"""
        self.cache.clear()
    
    def health_check(self) -> Dict[str, Any]:
        """Health check"""
        return {
            "status": "healthy",
            "cache_size": len(self.cache)
        }

class MockManimRenderer:
    """Mock Manim renderer for testing"""
    
    def __init__(self):
        self.render_count = 0
        self.should_fail = False
        self.render_time = 0.1
    
    def set_failure(self, should_fail: bool) -> None:
        """Set whether rendering should fail"""
        self.should_fail = should_fail
    
    def render_video(self, scenes: List[Dict[str, Any]], 
                    output_path: str, **kwargs) -> Dict[str, Any]:
        """Mock video rendering"""
        self.render_count += 1
        
        if self.should_fail:
            raise Exception("Mock rendering failure")
        
        time.sleep(self.render_time)  # Simulate rendering time
        
        # Create a dummy output file
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_text("mock video content")
        
        return {
            "output_path": output_path,
            "duration": 3.0,
            "file_size": 1024,
            "render_time": self.render_time
        }

class TestFixtures:
    """Test fixtures and utilities"""
    
    @staticmethod
    def create_temp_directory() -> str:
        """Create temporary directory for tests"""
        return tempfile.mkdtemp(prefix="tutorgpt_test_")
    
    @staticmethod
    def cleanup_temp_directory(path: str) -> None:
        """Clean up temporary directory"""
        if os.path.exists(path):
            shutil.rmtree(path)
    
    @staticmethod
    def create_test_config(overrides: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Create test configuration"""
        config = TEST_CONFIG.copy()
        if overrides:
            config.update(overrides)
        return config
    
    @staticmethod
    def create_mock_request_data(operation_type: str = "video") -> Dict[str, Any]:
        """Create mock request data"""
        base_data = {
            "topic": "Test Topic",
            "difficulty": "beginner",
            "duration": 60,
            "style": "educational"
        }
        
        if operation_type == "video":
            base_data.update({
                "video_style": "animated",
                "include_audio": True
            })
        elif operation_type == "audio":
            base_data.update({
                "voice": "default",
                "speed": 1.0
            })
        
        return base_data
    
    @staticmethod
    def create_test_scenes() -> List[Dict[str, Any]]:
        """Create test scene data"""
        return [
            {
                "type": "title",
                "content": "Test Title",
                "duration": 2.0
            },
            {
                "type": "text",
                "content": "Test content for the video",
                "duration": 5.0
            },
            {
                "type": "conclusion",
                "content": "Test conclusion",
                "duration": 2.0
            }
        ]

class BaseTestCase(unittest.TestCase):
    """Base test case with common setup"""
    
    def setUp(self):
        """Set up test case"""
        self.temp_dir = TestFixtures.create_temp_directory()
        self.test_config = TestFixtures.create_test_config()
        
        # Mock services
        self.mock_llm = MockLLMService()
        self.mock_cache = MockCacheManager()
        self.mock_manim = MockManimRenderer()
        
        # Disable logging during tests
        logging.disable(logging.CRITICAL)
    
    def tearDown(self):
        """Clean up test case"""
        TestFixtures.cleanup_temp_directory(self.temp_dir)
        logging.disable(logging.NOTSET)
    
    def assert_file_exists(self, file_path: str) -> None:
        """Assert that file exists"""
        self.assertTrue(os.path.exists(file_path), f"File does not exist: {file_path}")
    
    def assert_file_not_exists(self, file_path: str) -> None:
        """Assert that file does not exist"""
        self.assertFalse(os.path.exists(file_path), f"File should not exist: {file_path}")
    
    def assert_json_equal(self, actual: Dict[str, Any], expected: Dict[str, Any]) -> None:
        """Assert JSON objects are equal"""
        self.assertEqual(json.dumps(actual, sort_keys=True), 
                        json.dumps(expected, sort_keys=True))
    
    def assert_response_success(self, response: Dict[str, Any]) -> None:
        """Assert API response is successful"""
        self.assertIn("status", response)
        self.assertEqual(response["status"], "success")
    
    def assert_response_error(self, response: Dict[str, Any], error_type: Optional[str] = None) -> None:
        """Assert API response is error"""
        self.assertIn("status", response)
        self.assertEqual(response["status"], "error")
        if error_type:
            self.assertIn("error_type", response)
            self.assertEqual(response["error_type"], error_type)

class AsyncTestCase(BaseTestCase):
    """Base test case for async operations"""
    
    def setUp(self):
        super().setUp()
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
    
    def tearDown(self):
        self.loop.close()
        super().tearDown()
    
    def run_async(self, coro):
        """Run async coroutine in test"""
        return self.loop.run_until_complete(coro)

class PerformanceTestCase(BaseTestCase):
    """Base test case for performance testing"""
    
    def setUp(self):
        super().setUp()
        self.performance_data = []
    
    @contextmanager
    def measure_time(self, operation_name: str):
        """Measure operation time"""
        start_time = time.time()
        try:
            yield
        finally:
            duration = time.time() - start_time
            self.performance_data.append({
                "operation": operation_name,
                "duration": duration,
                "timestamp": time.time()
            })
    
    def assert_performance(self, operation_name: str, max_duration: float) -> None:
        """Assert operation performance"""
        matching_ops = [op for op in self.performance_data if op["operation"] == operation_name]
        self.assertTrue(matching_ops, f"No performance data for operation: {operation_name}")
        
        latest_op = max(matching_ops, key=lambda x: x["timestamp"])
        self.assertLessEqual(latest_op["duration"], max_duration,
                           f"Operation {operation_name} took {latest_op['duration']:.3f}s, "
                           f"expected <= {max_duration}s")

class IntegrationTestCase(BaseTestCase):
    """Base test case for integration testing"""
    
    def setUp(self):
        super().setUp()
        self.app = None
        self.client = None
    
    def create_test_app(self):
        """Create test Flask app"""
        # This would be implemented to create a test version of the Flask app
        # with test configuration and mock services
        pass
    
    def make_request(self, endpoint: str, method: str = "POST", 
                    data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Make test request to app"""
        if not self.client:
            raise ValueError("Test client not initialized")
        
        if method == "POST":
            response = self.client.post(endpoint, json=data)
        elif method == "GET":
            response = self.client.get(endpoint)
        else:
            raise ValueError(f"Unsupported method: {method}")
        
        return response.get_json()

class TestRunner:
    """Custom test runner with enhanced reporting"""
    
    def __init__(self):
        self.results: List[TestResult] = []
        self.start_time = None
        self.end_time = None
    
    def run_tests(self, test_suite: unittest.TestSuite) -> Dict[str, Any]:
        """Run test suite and collect results"""
        self.start_time = time.time()
        
        # Create custom test result collector
        result_collector = unittest.TestResult()
        
        # Run tests
        test_suite.run(result_collector)
        
        self.end_time = time.time()
        
        # Process results
        self._process_results(result_collector)
        
        return self._generate_report()
    
    def _process_results(self, result_collector: unittest.TestResult) -> None:
        """Process test results"""
        # Successful tests
        for test in result_collector.testsRun:
            if test not in [failure[0] for failure in result_collector.failures] and \
               test not in [error[0] for error in result_collector.errors]:
                self.results.append(TestResult(
                    test_name=str(test),
                    passed=True,
                    duration=0.0  # Would need to track individual test times
                ))
        
        # Failed tests
        for test, traceback in result_collector.failures:
            self.results.append(TestResult(
                test_name=str(test),
                passed=False,
                duration=0.0,
                error=traceback
            ))
        
        # Error tests
        for test, traceback in result_collector.errors:
            self.results.append(TestResult(
                test_name=str(test),
                passed=False,
                duration=0.0,
                error=traceback
            ))
    
    def _generate_report(self) -> Dict[str, Any]:
        """Generate test report"""
        total_tests = len(self.results)
        passed_tests = sum(1 for result in self.results if result.passed)
        failed_tests = total_tests - passed_tests
        
        return {
            "summary": {
                "total_tests": total_tests,
                "passed": passed_tests,
                "failed": failed_tests,
                "success_rate": (passed_tests / total_tests * 100) if total_tests > 0 else 0,
                "duration": self.end_time - self.start_time if self.start_time else 0
            },
            "results": [
                {
                    "test_name": result.test_name,
                    "passed": result.passed,
                    "duration": result.duration,
                    "error": result.error
                }
                for result in self.results
            ]
        }

# Test utilities
def create_test_suite() -> unittest.TestSuite:
    """Create comprehensive test suite"""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Add test modules here
    # suite.addTests(loader.loadTestsFromModule(test_llm_service))
    # suite.addTests(loader.loadTestsFromModule(test_cache_manager))
    # suite.addTests(loader.loadTestsFromModule(test_manim_renderer))
    
    return suite

def run_all_tests() -> Dict[str, Any]:
    """Run all tests and return report"""
    suite = create_test_suite()
    runner = TestRunner()
    return runner.run_tests(suite)

# Decorators for test utilities
def skip_if_no_redis(func):
    """Skip test if Redis is not available"""
    def wrapper(*args, **kwargs):
        try:
            import redis
            r = redis.Redis(**TEST_CONFIG["redis"])
            r.ping()
            return func(*args, **kwargs)
        except Exception:
            raise unittest.SkipTest("Redis not available")
    return wrapper

def timeout(seconds: int):
    """Timeout decorator for tests"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            import signal
            
            def timeout_handler(signum, frame):
                raise TimeoutError(f"Test timed out after {seconds} seconds")
            
            signal.signal(signal.SIGALRM, timeout_handler)
            signal.alarm(seconds)
            
            try:
                return func(*args, **kwargs)
            finally:
                signal.alarm(0)
        
        return wrapper
    return decorator

# Mock data generators
class MockDataGenerator:
    """Generate mock data for testing"""
    
    @staticmethod
    def generate_llm_response(operation_mode: str = "general") -> Dict[str, Any]:
        """Generate mock LLM response"""
        responses = {
            "VIDEO": {
                "scenes": TestFixtures.create_test_scenes(),
                "total_duration": 9.0,
                "metadata": {"style": "educational"}
            },
            "AUDIO": {
                "text": "This is test audio content for the tutorial.",
                "voice_settings": {"speed": 1.0, "pitch": 1.0}
            },
            "general": {
                "content": "This is a test response from the LLM service.",
                "model": "test-model",
                "usage": {"tokens": 150}
            }
        }
        
        return responses.get(operation_mode, responses["general"])
    
    @staticmethod
    def generate_user_request(request_type: str = "video") -> Dict[str, Any]:
        """Generate mock user request"""
        return TestFixtures.create_mock_request_data(request_type)
    
    @staticmethod
    def generate_error_response(error_type: str = "validation_error") -> Dict[str, Any]:
        """Generate mock error response"""
        errors = {
            "validation_error": {
                "status": "error",
                "error_type": "validation_error",
                "message": "Invalid input data",
                "details": {"field": "topic", "issue": "required"}
            },
            "service_error": {
                "status": "error",
                "error_type": "service_error",
                "message": "External service unavailable",
                "details": {"service": "llm_service"}
            },
            "timeout_error": {
                "status": "error",
                "error_type": "timeout_error",
                "message": "Operation timed out",
                "details": {"timeout": 30}
            }
        }
        
        return errors.get(error_type, errors["validation_error"])

if __name__ == "__main__":
    # Run tests if script is executed directly
    report = run_all_tests()
    print(json.dumps(report, indent=2))