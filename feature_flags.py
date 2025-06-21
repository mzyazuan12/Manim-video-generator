#!/usr/bin/env python3
"""
Feature Flags System for TutorGPT

Provides feature flag management for controlled rollouts,
A/B testing, and configuration management.
"""

import json
import logging
import hashlib
from typing import Dict, Any, Optional, List, Union, Callable
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timezone
from pathlib import Path

from interfaces import IFeatureFlags

logger = logging.getLogger(__name__)

class FlagType(Enum):
    """Types of feature flags"""
    BOOLEAN = "boolean"
    STRING = "string"
    INTEGER = "integer"
    FLOAT = "float"
    JSON = "json"

class RolloutStrategy(Enum):
    """Rollout strategies for feature flags"""
    ALL = "all"                    # All users
    NONE = "none"                  # No users
    PERCENTAGE = "percentage"      # Percentage of users
    USER_LIST = "user_list"        # Specific users
    USER_ATTRIBUTE = "user_attribute"  # Based on user attributes
    GRADUAL = "gradual"            # Gradual rollout over time

@dataclass
class FlagRule:
    """Rule for feature flag evaluation"""
    attribute: str
    operator: str  # eq, ne, gt, lt, gte, lte, in, not_in, contains
    value: Any
    
    def evaluate(self, context: Dict[str, Any]) -> bool:
        """Evaluate rule against context"""
        if self.attribute not in context:
            return False
        
        user_value = context[self.attribute]
        
        if self.operator == "eq":
            return user_value == self.value
        elif self.operator == "ne":
            return user_value != self.value
        elif self.operator == "gt":
            return user_value > self.value
        elif self.operator == "lt":
            return user_value < self.value
        elif self.operator == "gte":
            return user_value >= self.value
        elif self.operator == "lte":
            return user_value <= self.value
        elif self.operator == "in":
            return user_value in self.value
        elif self.operator == "not_in":
            return user_value not in self.value
        elif self.operator == "contains":
            return self.value in str(user_value)
        else:
            logger.warning(f"Unknown operator: {self.operator}")
            return False

@dataclass
class FeatureFlag:
    """Feature flag definition"""
    name: str
    description: str
    flag_type: FlagType
    default_value: Any
    enabled: bool = True
    
    # Rollout configuration
    rollout_strategy: RolloutStrategy = RolloutStrategy.ALL
    rollout_percentage: float = 100.0
    rollout_user_list: List[str] = field(default_factory=list)
    rollout_rules: List[FlagRule] = field(default_factory=list)
    
    # Variants for A/B testing
    variants: Dict[str, Any] = field(default_factory=dict)
    variant_weights: Dict[str, float] = field(default_factory=dict)
    
    # Scheduling
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    
    # Metadata
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    tags: List[str] = field(default_factory=list)
    
    def is_active(self) -> bool:
        """Check if flag is currently active"""
        if not self.enabled:
            return False
        
        now = datetime.now(timezone.utc)
        
        if self.start_date and now < self.start_date:
            return False
        
        if self.end_date and now > self.end_date:
            return False
        
        return True
    
    def evaluate(self, context: Optional[Dict[str, Any]] = None) -> Any:
        """Evaluate flag for given context"""
        if not self.is_active():
            return self.default_value
        
        context = context or {}
        
        # Check rollout strategy
        if not self._should_rollout(context):
            return self.default_value
        
        # Return variant if A/B testing is configured
        if self.variants:
            return self._get_variant(context)
        
        # Return the flag value based on type
        if self.flag_type == FlagType.BOOLEAN:
            return True  # If rollout passes, boolean flags are True
        else:
            return self.default_value
    
    def _should_rollout(self, context: Dict[str, Any]) -> bool:
        """Determine if flag should be rolled out for context"""
        if self.rollout_strategy == RolloutStrategy.ALL:
            return True
        
        elif self.rollout_strategy == RolloutStrategy.NONE:
            return False
        
        elif self.rollout_strategy == RolloutStrategy.PERCENTAGE:
            user_id = context.get("user_id", "anonymous")
            hash_value = int(hashlib.md5(f"{self.name}:{user_id}".encode()).hexdigest()[:8], 16)
            percentage = (hash_value % 100) + 1
            return percentage <= self.rollout_percentage
        
        elif self.rollout_strategy == RolloutStrategy.USER_LIST:
            user_id = context.get("user_id")
            return user_id in self.rollout_user_list
        
        elif self.rollout_strategy == RolloutStrategy.USER_ATTRIBUTE:
            return all(rule.evaluate(context) for rule in self.rollout_rules)
        
        elif self.rollout_strategy == RolloutStrategy.GRADUAL:
            # Gradual rollout based on time since creation
            if not self.start_date:
                return False
            
            now = datetime.now(timezone.utc)
            elapsed = (now - self.start_date).total_seconds()
            
            # Rollout over 7 days by default
            rollout_duration = 7 * 24 * 3600  # 7 days in seconds
            progress = min(elapsed / rollout_duration, 1.0)
            target_percentage = progress * self.rollout_percentage
            
            user_id = context.get("user_id", "anonymous")
            hash_value = int(hashlib.md5(f"{self.name}:{user_id}".encode()).hexdigest()[:8], 16)
            percentage = (hash_value % 100) + 1
            return percentage <= target_percentage
        
        return False
    
    def _get_variant(self, context: Dict[str, Any]) -> Any:
        """Get variant for A/B testing"""
        if not self.variants:
            return self.default_value
        
        # Use consistent hashing for variant assignment
        user_id = context.get("user_id", "anonymous")
        hash_value = int(hashlib.md5(f"{self.name}:variant:{user_id}".encode()).hexdigest()[:8], 16)
        
        # Calculate cumulative weights
        total_weight = sum(self.variant_weights.values())
        if total_weight == 0:
            # Equal distribution if no weights specified
            variant_names = list(self.variants.keys())
            variant_index = hash_value % len(variant_names)
            return self.variants[variant_names[variant_index]]
        
        # Weighted selection
        target = (hash_value % int(total_weight * 1000)) / 1000.0
        cumulative = 0.0
        
        for variant_name, weight in self.variant_weights.items():
            cumulative += weight
            if target <= cumulative:
                return self.variants.get(variant_name, self.default_value)
        
        return self.default_value

class FeatureFlagManager(IFeatureFlags):
    """Feature flag manager"""
    
    def __init__(self, config_file: Optional[str] = None):
        self.flags: Dict[str, FeatureFlag] = {}
        self.config_file = config_file
        self.listeners: List[Callable[[str, Any], None]] = []
        
        if config_file:
            self.load_from_file(config_file)
        
        logger.info(f"Feature flag manager initialized with {len(self.flags)} flags")
    
    def register_flag(self, flag: FeatureFlag) -> None:
        """Register a feature flag"""
        flag.updated_at = datetime.now(timezone.utc)
        self.flags[flag.name] = flag
        logger.debug(f"Registered feature flag: {flag.name}")
        
        # Notify listeners
        self._notify_listeners(flag.name, flag.evaluate())
    
    def is_enabled(self, flag_name: str, context: Optional[Dict[str, Any]] = None) -> bool:
        """Check if feature flag is enabled"""
        if flag_name not in self.flags:
            logger.warning(f"Feature flag '{flag_name}' not found, returning False")
            return False
        
        flag = self.flags[flag_name]
        result = flag.evaluate(context)
        
        # Convert result to boolean
        if isinstance(result, bool):
            return result
        else:
            return bool(result)
    
    def get_variant(self, flag_name: str, context: Optional[Dict[str, Any]] = None) -> str:
        """Get feature flag variant"""
        if flag_name not in self.flags:
            logger.warning(f"Feature flag '{flag_name}' not found, returning 'default'")
            return "default"
        
        flag = self.flags[flag_name]
        result = flag.evaluate(context)
        
        # If result is from variants, find the variant name
        if flag.variants:
            for variant_name, variant_value in flag.variants.items():
                if variant_value == result:
                    return variant_name
        
        return "default"
    
    def get_value(self, flag_name: str, context: Optional[Dict[str, Any]] = None) -> Any:
        """Get feature flag value"""
        if flag_name not in self.flags:
            logger.warning(f"Feature flag '{flag_name}' not found, returning None")
            return None
        
        flag = self.flags[flag_name]
        return flag.evaluate(context)
    
    def update_flag(self, flag_name: str, **kwargs) -> None:
        """Update feature flag properties"""
        if flag_name not in self.flags:
            raise ValueError(f"Feature flag '{flag_name}' not found")
        
        flag = self.flags[flag_name]
        
        for key, value in kwargs.items():
            if hasattr(flag, key):
                setattr(flag, key, value)
        
        flag.updated_at = datetime.now(timezone.utc)
        logger.info(f"Updated feature flag: {flag_name}")
        
        # Notify listeners
        self._notify_listeners(flag_name, flag.evaluate())
    
    def delete_flag(self, flag_name: str) -> None:
        """Delete feature flag"""
        if flag_name in self.flags:
            del self.flags[flag_name]
            logger.info(f"Deleted feature flag: {flag_name}")
    
    def get_all_flags(self) -> Dict[str, Dict[str, Any]]:
        """Get all feature flags with their current status"""
        return {
            name: {
                "name": flag.name,
                "description": flag.description,
                "enabled": flag.enabled,
                "flag_type": flag.flag_type.value,
                "rollout_strategy": flag.rollout_strategy.value,
                "rollout_percentage": flag.rollout_percentage,
                "has_variants": bool(flag.variants),
                "is_active": flag.is_active(),
                "created_at": flag.created_at.isoformat(),
                "updated_at": flag.updated_at.isoformat(),
                "tags": flag.tags
            }
            for name, flag in self.flags.items()
        }
    
    def evaluate_all(self, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Evaluate all flags for given context"""
        return {
            name: flag.evaluate(context)
            for name, flag in self.flags.items()
        }
    
    def load_from_file(self, file_path: str) -> None:
        """Load feature flags from JSON file"""
        try:
            with open(file_path, 'r') as f:
                data = json.load(f)
            
            for flag_data in data.get('flags', []):
                flag = self._deserialize_flag(flag_data)
                self.flags[flag.name] = flag
            
            logger.info(f"Loaded {len(self.flags)} feature flags from {file_path}")
        
        except FileNotFoundError:
            logger.warning(f"Feature flags file not found: {file_path}")
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in feature flags file: {e}")
        except Exception as e:
            logger.error(f"Error loading feature flags: {e}")
    
    def save_to_file(self, file_path: Optional[str] = None) -> None:
        """Save feature flags to JSON file"""
        file_path = file_path or self.config_file
        if not file_path:
            raise ValueError("No file path specified")
        
        try:
            data = {
                "flags": [self._serialize_flag(flag) for flag in self.flags.values()],
                "updated_at": datetime.now(timezone.utc).isoformat()
            }
            
            # Ensure directory exists
            Path(file_path).parent.mkdir(parents=True, exist_ok=True)
            
            with open(file_path, 'w') as f:
                json.dump(data, f, indent=2, default=str)
            
            logger.info(f"Saved {len(self.flags)} feature flags to {file_path}")
        
        except Exception as e:
            logger.error(f"Error saving feature flags: {e}")
    
    def _serialize_flag(self, flag: FeatureFlag) -> Dict[str, Any]:
        """Serialize feature flag to dictionary"""
        return {
            "name": flag.name,
            "description": flag.description,
            "flag_type": flag.flag_type.value,
            "default_value": flag.default_value,
            "enabled": flag.enabled,
            "rollout_strategy": flag.rollout_strategy.value,
            "rollout_percentage": flag.rollout_percentage,
            "rollout_user_list": flag.rollout_user_list,
            "rollout_rules": [
                {
                    "attribute": rule.attribute,
                    "operator": rule.operator,
                    "value": rule.value
                }
                for rule in flag.rollout_rules
            ],
            "variants": flag.variants,
            "variant_weights": flag.variant_weights,
            "start_date": flag.start_date.isoformat() if flag.start_date else None,
            "end_date": flag.end_date.isoformat() if flag.end_date else None,
            "created_at": flag.created_at.isoformat(),
            "updated_at": flag.updated_at.isoformat(),
            "tags": flag.tags
        }
    
    def _deserialize_flag(self, data: Dict[str, Any]) -> FeatureFlag:
        """Deserialize feature flag from dictionary"""
        # Parse dates
        start_date = None
        if data.get("start_date"):
            start_date = datetime.fromisoformat(data["start_date"])
        
        end_date = None
        if data.get("end_date"):
            end_date = datetime.fromisoformat(data["end_date"])
        
        created_at = datetime.fromisoformat(data["created_at"])
        updated_at = datetime.fromisoformat(data["updated_at"])
        
        # Parse rules
        rules = [
            FlagRule(
                attribute=rule_data["attribute"],
                operator=rule_data["operator"],
                value=rule_data["value"]
            )
            for rule_data in data.get("rollout_rules", [])
        ]
        
        return FeatureFlag(
            name=data["name"],
            description=data["description"],
            flag_type=FlagType(data["flag_type"]),
            default_value=data["default_value"],
            enabled=data["enabled"],
            rollout_strategy=RolloutStrategy(data["rollout_strategy"]),
            rollout_percentage=data.get("rollout_percentage", 100.0),
            rollout_user_list=data.get("rollout_user_list", []),
            rollout_rules=rules,
            variants=data.get("variants", {}),
            variant_weights=data.get("variant_weights", {}),
            start_date=start_date,
            end_date=end_date,
            created_at=created_at,
            updated_at=updated_at,
            tags=data.get("tags", [])
        )
    
    def add_listener(self, listener: Callable[[str, Any], None]) -> None:
        """Add flag change listener"""
        self.listeners.append(listener)
    
    def remove_listener(self, listener: Callable[[str, Any], None]) -> None:
        """Remove flag change listener"""
        if listener in self.listeners:
            self.listeners.remove(listener)
    
    def _notify_listeners(self, flag_name: str, value: Any) -> None:
        """Notify listeners of flag changes"""
        for listener in self.listeners:
            try:
                listener(flag_name, value)
            except Exception as e:
                logger.error(f"Error in flag change listener: {e}")
    
    def health_check(self) -> Dict[str, Any]:
        """Get health status"""
        active_flags = sum(1 for flag in self.flags.values() if flag.is_active())
        
        return {
            "total_flags": len(self.flags),
            "active_flags": active_flags,
            "inactive_flags": len(self.flags) - active_flags,
            "config_file": self.config_file,
            "listeners": len(self.listeners)
        }

# Global feature flag manager
_feature_flags: Optional[FeatureFlagManager] = None

def get_feature_flags(config_file: Optional[str] = None) -> FeatureFlagManager:
    """Get the global feature flag manager"""
    global _feature_flags
    
    if _feature_flags is None:
        _feature_flags = FeatureFlagManager(config_file)
    
    return _feature_flags

# Convenience functions
def is_feature_enabled(flag_name: str, context: Optional[Dict[str, Any]] = None) -> bool:
    """Check if feature is enabled"""
    return get_feature_flags().is_enabled(flag_name, context)

def get_feature_variant(flag_name: str, context: Optional[Dict[str, Any]] = None) -> str:
    """Get feature variant"""
    return get_feature_flags().get_variant(flag_name, context)

def feature_flag(flag_name: str, default: bool = False):
    """Decorator for feature flag protection"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            if not is_feature_enabled(flag_name):
                if default:
                    return func(*args, **kwargs)
                else:
                    raise ValueError(f"Feature '{flag_name}' is not enabled")
            return func(*args, **kwargs)
        return wrapper
    return decorator