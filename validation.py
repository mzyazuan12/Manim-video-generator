#!/usr/bin/env python3
"""
Input Validation and Sanitization for TutorGPT

Provides comprehensive input validation, sanitization,
and schema validation capabilities.
"""

import re
import json
import html
import logging
from typing import Dict, Any, Optional, List, Union, Type
from dataclasses import dataclass
from enum import Enum
from datetime import datetime

from interfaces import IValidator

logger = logging.getLogger(__name__)

class ValidationError(Exception):
    """Custom validation error"""
    
    def __init__(self, message: str, field: Optional[str] = None, value: Any = None):
        self.message = message
        self.field = field
        self.value = value
        super().__init__(message)

class FieldType(Enum):
    """Supported field types for validation"""
    STRING = "string"
    INTEGER = "integer"
    FLOAT = "float"
    BOOLEAN = "boolean"
    EMAIL = "email"
    URL = "url"
    UUID = "uuid"
    DATE = "date"
    DATETIME = "datetime"
    JSON = "json"
    LIST = "list"
    DICT = "dict"

@dataclass
class ValidationRule:
    """Validation rule definition"""
    field_type: FieldType
    required: bool = False
    min_length: Optional[int] = None
    max_length: Optional[int] = None
    min_value: Optional[Union[int, float]] = None
    max_value: Optional[Union[int, float]] = None
    pattern: Optional[str] = None
    allowed_values: Optional[List[Any]] = None
    custom_validator: Optional[callable] = None
    sanitize: bool = True
    default: Any = None

class InputValidator(IValidator):
    """Comprehensive input validator"""
    
    # Common regex patterns
    EMAIL_PATTERN = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
    URL_PATTERN = re.compile(r'^https?://(?:[-\w.])+(?:[:\d]+)?(?:/(?:[\w/_.])*(?:\?(?:[\w&=%.])*)?(?:#(?:\w*))?)?$')
    UUID_PATTERN = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$', re.I)
    
    # Dangerous patterns to sanitize
    SCRIPT_PATTERN = re.compile(r'<script[^>]*>.*?</script>', re.IGNORECASE | re.DOTALL)
    SQL_INJECTION_PATTERNS = [
        re.compile(r"(union|select|insert|update|delete|drop|create|alter)\s", re.IGNORECASE),
        re.compile(r"[';]\s*(union|select|insert|update|delete|drop|create|alter)\s", re.IGNORECASE)
    ]
    
    def __init__(self):
        self.schemas: Dict[str, Dict[str, ValidationRule]] = {}
        logger.info("Input validator initialized")
    
    def register_schema(self, schema_name: str, schema: Dict[str, ValidationRule]) -> None:
        """Register a validation schema"""
        self.schemas[schema_name] = schema
        logger.debug(f"Registered validation schema: {schema_name}")
    
    def validate(self, data: Any, schema: Union[str, Dict[str, ValidationRule]]) -> Dict[str, Any]:
        """Validate data against schema"""
        if isinstance(schema, str):
            if schema not in self.schemas:
                raise ValidationError(f"Schema '{schema}' not found")
            schema = self.schemas[schema]
        
        if not isinstance(data, dict):
            raise ValidationError("Data must be a dictionary")
        
        validated_data = {}
        errors = []
        
        # Validate each field in schema
        for field_name, rule in schema.items():
            try:
                value = data.get(field_name)
                validated_value = self._validate_field(field_name, value, rule)
                if validated_value is not None:
                    validated_data[field_name] = validated_value
            except ValidationError as e:
                errors.append(f"{field_name}: {e.message}")
        
        # Check for unexpected fields
        unexpected_fields = set(data.keys()) - set(schema.keys())
        if unexpected_fields:
            logger.warning(f"Unexpected fields in input: {unexpected_fields}")
        
        if errors:
            raise ValidationError(f"Validation failed: {'; '.join(errors)}")
        
        return validated_data
    
    def _validate_field(self, field_name: str, value: Any, rule: ValidationRule) -> Any:
        """Validate a single field"""
        # Handle None values
        if value is None:
            if rule.required:
                raise ValidationError(f"Field is required", field_name, value)
            return rule.default
        
        # Sanitize if requested
        if rule.sanitize and isinstance(value, str):
            value = self.sanitize(value)
        
        # Type validation
        validated_value = self._validate_type(value, rule.field_type, field_name)
        
        # Length validation
        if rule.min_length is not None or rule.max_length is not None:
            self._validate_length(validated_value, rule, field_name)
        
        # Value range validation
        if rule.min_value is not None or rule.max_value is not None:
            self._validate_range(validated_value, rule, field_name)
        
        # Pattern validation
        if rule.pattern and isinstance(validated_value, str):
            if not re.match(rule.pattern, validated_value):
                raise ValidationError(f"Value does not match required pattern", field_name, value)
        
        # Allowed values validation
        if rule.allowed_values and validated_value not in rule.allowed_values:
            raise ValidationError(f"Value must be one of: {rule.allowed_values}", field_name, value)
        
        # Custom validation
        if rule.custom_validator:
            try:
                if not rule.custom_validator(validated_value):
                    raise ValidationError(f"Custom validation failed", field_name, value)
            except Exception as e:
                raise ValidationError(f"Custom validation error: {str(e)}", field_name, value)
        
        return validated_value
    
    def _validate_type(self, value: Any, field_type: FieldType, field_name: str) -> Any:
        """Validate field type"""
        try:
            if field_type == FieldType.STRING:
                return str(value)
            
            elif field_type == FieldType.INTEGER:
                if isinstance(value, bool):  # bool is subclass of int in Python
                    raise ValidationError(f"Expected integer, got boolean", field_name, value)
                return int(value)
            
            elif field_type == FieldType.FLOAT:
                return float(value)
            
            elif field_type == FieldType.BOOLEAN:
                if isinstance(value, bool):
                    return value
                if isinstance(value, str):
                    if value.lower() in ('true', '1', 'yes', 'on'):
                        return True
                    elif value.lower() in ('false', '0', 'no', 'off'):
                        return False
                raise ValidationError(f"Invalid boolean value", field_name, value)
            
            elif field_type == FieldType.EMAIL:
                email = str(value).strip().lower()
                if not self.EMAIL_PATTERN.match(email):
                    raise ValidationError(f"Invalid email format", field_name, value)
                return email
            
            elif field_type == FieldType.URL:
                url = str(value).strip()
                if not self.URL_PATTERN.match(url):
                    raise ValidationError(f"Invalid URL format", field_name, value)
                return url
            
            elif field_type == FieldType.UUID:
                uuid_str = str(value).strip()
                if not self.UUID_PATTERN.match(uuid_str):
                    raise ValidationError(f"Invalid UUID format", field_name, value)
                return uuid_str
            
            elif field_type == FieldType.JSON:
                if isinstance(value, str):
                    return json.loads(value)
                return value
            
            elif field_type == FieldType.LIST:
                if not isinstance(value, list):
                    raise ValidationError(f"Expected list", field_name, value)
                return value
            
            elif field_type == FieldType.DICT:
                if not isinstance(value, dict):
                    raise ValidationError(f"Expected dictionary", field_name, value)
                return value
            
            else:
                raise ValidationError(f"Unsupported field type: {field_type}", field_name, value)
        
        except (ValueError, TypeError, json.JSONDecodeError) as e:
            raise ValidationError(f"Type conversion failed: {str(e)}", field_name, value)
    
    def _validate_length(self, value: Any, rule: ValidationRule, field_name: str) -> None:
        """Validate length constraints"""
        try:
            length = len(value)
            
            if rule.min_length is not None and length < rule.min_length:
                raise ValidationError(f"Minimum length is {rule.min_length}", field_name, value)
            
            if rule.max_length is not None and length > rule.max_length:
                raise ValidationError(f"Maximum length is {rule.max_length}", field_name, value)
        
        except TypeError:
            # Value doesn't support len()
            pass
    
    def _validate_range(self, value: Any, rule: ValidationRule, field_name: str) -> None:
        """Validate numeric range constraints"""
        if not isinstance(value, (int, float)):
            return
        
        if rule.min_value is not None and value < rule.min_value:
            raise ValidationError(f"Minimum value is {rule.min_value}", field_name, value)
        
        if rule.max_value is not None and value > rule.max_value:
            raise ValidationError(f"Maximum value is {rule.max_value}", field_name, value)
    
    def sanitize(self, data: Any) -> Any:
        """Sanitize input data"""
        if isinstance(data, str):
            return self._sanitize_string(data)
        elif isinstance(data, dict):
            return {k: self.sanitize(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [self.sanitize(item) for item in data]
        else:
            return data
    
    def _sanitize_string(self, text: str) -> str:
        """Sanitize string input"""
        # Remove script tags
        text = self.SCRIPT_PATTERN.sub('', text)
        
        # Check for SQL injection patterns
        for pattern in self.SQL_INJECTION_PATTERNS:
            if pattern.search(text):
                logger.warning(f"Potential SQL injection attempt detected: {text[:100]}")
                # Don't modify, just log - let application decide
        
        # HTML escape
        text = html.escape(text)
        
        # Remove null bytes
        text = text.replace('\x00', '')
        
        # Normalize whitespace
        text = ' '.join(text.split())
        
        return text.strip()

# Predefined schemas
COMMON_SCHEMAS = {
    'generate_request': {
        'prompt': ValidationRule(
            field_type=FieldType.STRING,
            required=True,
            min_length=1,
            max_length=10000
        ),
        'mode': ValidationRule(
            field_type=FieldType.STRING,
            required=True,
            allowed_values=['text', 'video', 'audio', 'practice']
        ),
        'language': ValidationRule(
            field_type=FieldType.STRING,
            required=False,
            allowed_values=['en', 'es', 'fr', 'de', 'it', 'pt', 'zh', 'ja', 'ko'],
            default='en'
        ),
        'include_audio': ValidationRule(
            field_type=FieldType.BOOLEAN,
            required=False,
            default=False
        ),
        'quality': ValidationRule(
            field_type=FieldType.STRING,
            required=False,
            allowed_values=['low', 'medium', 'high'],
            default='medium'
        )
    },
    
    'user_preferences': {
        'theme': ValidationRule(
            field_type=FieldType.STRING,
            allowed_values=['light', 'dark', 'auto'],
            default='auto'
        ),
        'language': ValidationRule(
            field_type=FieldType.STRING,
            allowed_values=['en', 'es', 'fr', 'de', 'it', 'pt', 'zh', 'ja', 'ko'],
            default='en'
        ),
        'notifications': ValidationRule(
            field_type=FieldType.BOOLEAN,
            default=True
        )
    },
    
    'chat_message': {
        'session_id': ValidationRule(
            field_type=FieldType.STRING,
            required=True,
            min_length=1,
            max_length=100
        ),
        'message': ValidationRule(
            field_type=FieldType.STRING,
            required=True,
            min_length=1,
            max_length=5000
        ),
        'user_id': ValidationRule(
            field_type=FieldType.STRING,
            required=False,
            min_length=1,
            max_length=100
        )
    }
}

# Global validator instance
_validator: Optional[InputValidator] = None

def get_validator() -> InputValidator:
    """Get the global validator instance"""
    global _validator
    
    if _validator is None:
        _validator = InputValidator()
        
        # Register common schemas
        for schema_name, schema in COMMON_SCHEMAS.items():
            _validator.register_schema(schema_name, schema)
    
    return _validator

# Convenience functions
def validate_request(data: Dict[str, Any]) -> Dict[str, Any]:
    """Validate a generate request"""
    return get_validator().validate(data, 'generate_request')

def sanitize_input(data: Any) -> Any:
    """Sanitize input data"""
    return get_validator().sanitize(data)