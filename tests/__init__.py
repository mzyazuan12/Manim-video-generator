#!/usr/bin/env python3
"""
Test package for TutorGPT

Provides comprehensive test suite for all application components.
"""

# Test configuration
TEST_CONFIG = {
    'TESTING': True,
    'DEBUG': True,
    'WTF_CSRF_ENABLED': False,
    'REDIS_URL': 'redis://localhost:6379/15',  # Use different DB for tests
    'CACHE_TYPE': 'simple',
    'SECRET_KEY': 'test-secret-key'
}