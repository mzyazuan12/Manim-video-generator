#!/usr/bin/env python3
"""
Unit tests for core TutorGPT components

Demonstrates comprehensive testing using the test framework.
"""

import unittest
import time
import json
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timezone

# Import test framework
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from test_framework import (
    BaseTestCase, AsyncTestCase, PerformanceTestCase, IntegrationTestCase,
    MockLLMService, MockCacheManager, MockManimRenderer,
    create_test_suite, timeout
)

# Import components to test
from dependency_container import ServiceContainer
from validation import RequestValidator, ValidationError
from circuit_breaker import CircuitBreaker, CircuitBreakerState
from rate_limiter import TokenBucketRateLimiter, SlidingWindowRateLimiter
from feature_flags import FeatureFlagManager, RolloutStrategy
from health_check import HealthCheck, HealthStatus, HealthCheckService
from monitoring import MonitoringService

class TestDependencyContainer(BaseTestCase):
    """Test dependency injection container"""
    
    def setUp(self):
        super().setUp()
        self.container = ServiceContainer()
    
    def test_singleton_registration(self):
        """Test singleton service registration"""
        # Register a singleton service
        self.container.register_singleton('test_service', lambda: {'value': 42})
        
        # Resolve twice and verify same instance
        service1 = self.container.resolve('test_service')
        service2 = self.container.resolve('test_service')
        
        self.assertIs(service1, service2)
        self.assertEqual(service1['value'], 42)
    
    def test_transient_registration(self):
        """Test transient service registration"""
        # Register a transient service
        self.container.register_transient('test_service', lambda: {'value': 42})
        
        # Resolve twice and verify different instances
        service1 = self.container.resolve('test_service')
        service2 = self.container.resolve('test_service')
        
        self.assertIsNot(service1, service2)
        self.assertEqual(service1['value'], 42)
        self.assertEqual(service2['value'], 42)
    
    def test_dependency_injection(self):
        """Test dependency injection between services"""
        # Register dependencies
        self.container.register_singleton('config', lambda: {'api_key': 'test'})
        self.container.register_singleton('service', lambda: {
            'config': self.container.resolve('config'),
            'name': 'test_service'
        })
        
        # Resolve and verify injection
        service = self.container.resolve('service')
        self.assertEqual(service['config']['api_key'], 'test')
        self.assertEqual(service['name'], 'test_service')
    
    def test_unregistered_service(self):
        """Test resolving unregistered service raises error"""
        with self.assertRaises(ValueError):
            self.container.resolve('nonexistent_service')
    
    def test_health_check(self):
        """Test container health check"""
        # Register healthy service
        mock_service = Mock()
        mock_service.health_check.return_value = {'status': 'healthy'}
        self.container.register_singleton('healthy_service', lambda: mock_service)
        
        # Check health
        health = self.container.health_check()
        self.assertEqual(health['status'], 'healthy')
        self.assertIn('services', health)

class TestValidation(BaseTestCase):
    """Test request validation"""
    
    def setUp(self):
        super().setUp()
        self.validator = RequestValidator()
    
    def test_valid_request(self):
        """Test validation of valid request"""
        schema = {
            'type': 'object',
            'properties': {
                'name': {'type': 'string', 'minLength': 1},
                'age': {'type': 'integer', 'minimum': 0}
            },
            'required': ['name']
        }
        
        data = {'name': 'John', 'age': 30}
        
        # Should not raise exception
        validated = self.validator.validate_request(data, schema)
        self.assertEqual(validated['name'], 'John')
        self.assertEqual(validated['age'], 30)
    
    def test_invalid_request(self):
        """Test validation of invalid request"""
        schema = {
            'type': 'object',
            'properties': {
                'name': {'type': 'string', 'minLength': 1},
                'age': {'type': 'integer', 'minimum': 0}
            },
            'required': ['name']
        }
        
        # Missing required field
        data = {'age': 30}
        
        with self.assertRaises(ValidationError):
            self.validator.validate_request(data, schema)
    
    def test_sanitization(self):
        """Test input sanitization"""
        # Test HTML sanitization
        dirty_html = '<script>alert("xss")</script><p>Clean text</p>'
        clean_html = self.validator.sanitize_html(dirty_html)
        
        self.assertNotIn('<script>', clean_html)
        self.assertIn('Clean text', clean_html)
    
    def test_sql_injection_prevention(self):
        """Test SQL injection prevention"""
        malicious_input = "'; DROP TABLE users; --"
        
        with self.assertRaises(ValidationError):
            self.validator.validate_sql_safe(malicious_input)

class TestCircuitBreaker(BaseTestCase):
    """Test circuit breaker functionality"""
    
    def setUp(self):
        super().setUp()
        self.circuit_breaker = CircuitBreaker(
            name='test_breaker',
            failure_threshold=3,
            timeout=1.0,
            recovery_timeout=2.0
        )
    
    def test_closed_state(self):
        """Test circuit breaker in closed state"""
        self.assertEqual(self.circuit_breaker.state, CircuitBreakerState.CLOSED)
        
        # Successful calls should keep it closed
        for _ in range(5):
            with self.circuit_breaker:
                pass  # Successful operation
        
        self.assertEqual(self.circuit_breaker.state, CircuitBreakerState.CLOSED)
    
    def test_open_state(self):
        """Test circuit breaker opening on failures"""
        # Cause failures to open the circuit
        for _ in range(3):
            try:
                with self.circuit_breaker:
                    raise Exception("Test failure")
            except Exception:
                pass
        
        self.assertEqual(self.circuit_breaker.state, CircuitBreakerState.OPEN)
        
        # Further calls should be rejected
        with self.assertRaises(Exception):
            with self.circuit_breaker:
                pass
    
    def test_half_open_state(self):
        """Test circuit breaker half-open state"""
        # Open the circuit
        for _ in range(3):
            try:
                with self.circuit_breaker:
                    raise Exception("Test failure")
            except Exception:
                pass
        
        # Wait for recovery timeout
        time.sleep(2.1)
        
        # Next call should put it in half-open state
        try:
            with self.circuit_breaker:
                pass  # Successful operation
        except Exception:
            pass
        
        # Should be closed again after successful operation
        self.assertEqual(self.circuit_breaker.state, CircuitBreakerState.CLOSED)

class TestRateLimiter(BaseTestCase):
    """Test rate limiting functionality"""
    
    def test_token_bucket_rate_limiter(self):
        """Test token bucket rate limiter"""
        limiter = TokenBucketRateLimiter(
            capacity=5,
            refill_rate=1.0,  # 1 token per second
            refill_period=1.0
        )
        
        # Should allow initial requests up to capacity
        for _ in range(5):
            self.assertTrue(limiter.is_allowed('test_key'))
        
        # Should reject further requests
        self.assertFalse(limiter.is_allowed('test_key'))
        
        # Wait for refill and test again
        time.sleep(1.1)
        self.assertTrue(limiter.is_allowed('test_key'))
    
    def test_sliding_window_rate_limiter(self):
        """Test sliding window rate limiter"""
        limiter = SlidingWindowRateLimiter(
            max_requests=3,
            window_size=2.0  # 2 seconds
        )
        
        # Should allow requests within limit
        for _ in range(3):
            self.assertTrue(limiter.is_allowed('test_key'))
        
        # Should reject further requests
        self.assertFalse(limiter.is_allowed('test_key'))
        
        # Wait for window to slide and test again
        time.sleep(2.1)
        self.assertTrue(limiter.is_allowed('test_key'))

class TestFeatureFlags(BaseTestCase):
    """Test feature flag functionality"""
    
    def setUp(self):
        super().setUp()
        self.feature_manager = FeatureFlagManager()
    
    def test_simple_flag(self):
        """Test simple boolean feature flag"""
        # Define a simple flag
        self.feature_manager.define_flag(
            'test_feature',
            enabled=True,
            description='Test feature'
        )
        
        # Test flag evaluation
        self.assertTrue(self.feature_manager.is_enabled('test_feature', 'user123'))
        
        # Disable flag
        self.feature_manager.define_flag(
            'test_feature',
            enabled=False,
            description='Test feature'
        )
        
        self.assertFalse(self.feature_manager.is_enabled('test_feature', 'user123'))
    
    def test_percentage_rollout(self):
        """Test percentage-based rollout"""
        # Define flag with 50% rollout
        self.feature_manager.define_flag(
            'percentage_feature',
            enabled=True,
            rollout_strategy=RolloutStrategy.PERCENTAGE,
            rollout_percentage=50,
            description='Percentage rollout test'
        )
        
        # Test with multiple users
        enabled_count = 0
        total_users = 100
        
        for i in range(total_users):
            if self.feature_manager.is_enabled('percentage_feature', f'user{i}'):
                enabled_count += 1
        
        # Should be approximately 50% (allow some variance)
        self.assertGreater(enabled_count, 30)
        self.assertLess(enabled_count, 70)
    
    def test_user_whitelist(self):
        """Test user whitelist rollout"""
        # Define flag with user whitelist
        self.feature_manager.define_flag(
            'whitelist_feature',
            enabled=True,
            rollout_strategy=RolloutStrategy.USER_LIST,
            user_whitelist=['user1', 'user2', 'user3'],
            description='Whitelist rollout test'
        )
        
        # Test whitelisted users
        self.assertTrue(self.feature_manager.is_enabled('whitelist_feature', 'user1'))
        self.assertTrue(self.feature_manager.is_enabled('whitelist_feature', 'user2'))
        
        # Test non-whitelisted user
        self.assertFalse(self.feature_manager.is_enabled('whitelist_feature', 'user999'))

class TestHealthCheck(BaseTestCase):
    """Test health check functionality"""
    
    def setUp(self):
        super().setUp()
        self.health_service = HealthCheckService()
    
    def test_healthy_check(self):
        """Test healthy component check"""
        def healthy_check():
            from health_check import HealthCheckResult, HealthStatus, CheckType
            return HealthCheckResult(
                name='test_check',
                status=HealthStatus.HEALTHY,
                check_type=CheckType.LIVENESS,
                message='All good'
            )
        
        check = HealthCheck(
            name='test_check',
            check_func=healthy_check
        )
        
        result = check.execute()
        self.assertTrue(result.is_healthy())
        self.assertEqual(result.message, 'All good')
    
    def test_unhealthy_check(self):
        """Test unhealthy component check"""
        def unhealthy_check():
            raise Exception("Service is down")
        
        check = HealthCheck(
            name='test_check',
            check_func=unhealthy_check
        )
        
        result = check.execute()
        self.assertFalse(result.is_healthy())
        self.assertIn('Service is down', result.message)
    
    def test_health_service_overall_status(self):
        """Test overall health service status"""
        # Register healthy check
        def healthy_check():
            from health_check import HealthCheckResult, HealthStatus, CheckType
            return HealthCheckResult(
                name='healthy_check',
                status=HealthStatus.HEALTHY,
                check_type=CheckType.LIVENESS,
                message='OK'
            )
        
        self.health_service.register_check(
            HealthCheck('healthy_check', healthy_check)
        )
        
        # Get overall health
        health = self.health_service.health_check()
        self.assertEqual(health['status'], 'healthy')
        self.assertIn('checks', health)

class TestMonitoring(BaseTestCase):
    """Test monitoring functionality"""
    
    def setUp(self):
        super().setUp()
        self.monitoring = MonitoringService()
    
    def test_request_metrics(self):
        """Test request metrics collection"""
        # Record some requests
        self.monitoring.record_request('GET', '/api/test', 200, 0.1)
        self.monitoring.record_request('POST', '/api/test', 201, 0.2)
        self.monitoring.record_request('GET', '/api/test', 500, 0.3)
        
        # Get metrics
        metrics = self.monitoring.get_metrics()
        
        self.assertIn('requests', metrics)
        self.assertEqual(metrics['requests']['total'], 3)
        self.assertIn('200', metrics['requests']['by_status'])
        self.assertIn('500', metrics['requests']['by_status'])
    
    def test_generation_metrics(self):
        """Test content generation metrics"""
        # Record generation attempts
        self.monitoring.record_generation_attempt('text')
        self.monitoring.record_generation_success('text', 1.5)
        self.monitoring.record_generation_failure('video', 'Timeout error')
        
        # Get metrics
        metrics = self.monitoring.get_metrics()
        
        self.assertIn('generations', metrics)
        self.assertEqual(metrics['generations']['total_attempts'], 2)
        self.assertEqual(metrics['generations']['total_successes'], 1)
        self.assertEqual(metrics['generations']['total_failures'], 1)
    
    def test_custom_metrics(self):
        """Test custom metrics"""
        # Record custom metrics
        self.monitoring.record_custom_metric('cache_hits', 10)
        self.monitoring.record_custom_metric('cache_misses', 2)
        
        # Get metrics
        metrics = self.monitoring.get_metrics()
        
        self.assertIn('custom', metrics)
        self.assertEqual(metrics['custom']['cache_hits'], 10)
        self.assertEqual(metrics['custom']['cache_misses'], 2)

class TestPerformance(PerformanceTestCase):
    """Performance tests for core components"""
    
    def test_validation_performance(self):
        """Test validation performance"""
        validator = RequestValidator()
        schema = {
            'type': 'object',
            'properties': {
                'name': {'type': 'string'},
                'age': {'type': 'integer'}
            }
        }
        
        data = {'name': 'John', 'age': 30}
        
        # Measure validation performance
        def validate_data():
            return validator.validate_request(data, schema)
        
        duration = self.measure_performance(validate_data, iterations=1000)
        
        # Should complete 1000 validations in reasonable time
        self.assertLess(duration, 1.0)  # Less than 1 second
    
    def test_rate_limiter_performance(self):
        """Test rate limiter performance"""
        limiter = TokenBucketRateLimiter(capacity=1000, refill_rate=100)
        
        def check_rate_limit():
            return limiter.is_allowed('test_key')
        
        duration = self.measure_performance(check_rate_limit, iterations=1000)
        
        # Should handle 1000 checks quickly
        self.assertLess(duration, 0.5)  # Less than 0.5 seconds
    
    @timeout(5)
    def test_circuit_breaker_performance(self):
        """Test circuit breaker performance with timeout"""
        breaker = CircuitBreaker('test', failure_threshold=10)
        
        def use_circuit_breaker():
            with breaker:
                pass  # Successful operation
        
        duration = self.measure_performance(use_circuit_breaker, iterations=1000)
        
        # Should handle 1000 operations quickly
        self.assertLess(duration, 1.0)

class TestIntegration(IntegrationTestCase):
    """Integration tests for component interactions"""
    
    def setUp(self):
        super().setUp()
        self.container = ServiceContainer()
        
        # Register mock services
        self.container.register_singleton('llm_service', MockLLMService)
        self.container.register_singleton('cache_manager', MockCacheManager)
        self.container.register_singleton('manim_renderer', MockManimRenderer)
    
    def test_service_integration(self):
        """Test integration between services"""
        # Get services
        llm_service = self.container.resolve('llm_service')
        cache_manager = self.container.resolve('cache_manager')
        
        # Test interaction
        prompt = "Test prompt"
        
        # Should use cache if available
        cached_result = cache_manager.get(f"llm:{prompt}")
        if cached_result is None:
            result = llm_service.generate_text(prompt)
            cache_manager.set(f"llm:{prompt}", result)
        else:
            result = cached_result
        
        self.assertIsNotNone(result)
        self.assertIsInstance(result, str)
    
    def test_health_check_integration(self):
        """Test health check integration with services"""
        health_service = HealthCheckService()
        
        # Register services for health checking
        llm_service = self.container.resolve('llm_service')
        health_service.register_component(llm_service, 'llm_service')
        
        # Check overall health
        health = health_service.health_check()
        
        self.assertIn('status', health)
        self.assertIn('checks', health)
        self.assertGreater(len(health['checks']), 0)
    
    def test_monitoring_integration(self):
        """Test monitoring integration with services"""
        monitoring = MonitoringService()
        
        # Simulate service usage
        monitoring.record_request('GET', '/api/test', 200, 0.1)
        monitoring.record_generation_attempt('text')
        monitoring.record_generation_success('text', 1.0)
        
        # Check metrics
        metrics = monitoring.get_metrics()
        
        self.assertIn('requests', metrics)
        self.assertIn('generations', metrics)
        self.assertGreater(metrics['requests']['total'], 0)
        self.assertGreater(metrics['generations']['total_attempts'], 0)

if __name__ == '__main__':
    # Create test suite
    suite = create_test_suite([
        TestDependencyContainer,
        TestValidation,
        TestCircuitBreaker,
        TestRateLimiter,
        TestFeatureFlags,
        TestHealthCheck,
        TestMonitoring,
        TestPerformance,
        TestIntegration
    ])
    
    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # Exit with appropriate code
    exit(0 if result.wasSuccessful() else 1)