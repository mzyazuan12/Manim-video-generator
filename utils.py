#!/usr/bin/env python3
"""
Utilities for TutorGPT

Common utility functions, file operations, validation helpers,
and other shared functionality.
"""

import os
import re
import json
import hashlib
import tempfile
import shutil
import uuid
import time
import mimetypes
from typing import Dict, Any, Optional, List, Union, Tuple, Callable
from datetime import datetime, timedelta
from pathlib import Path
from functools import wraps
import logging

logger = logging.getLogger(__name__)

# Constants
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB
ALLOWED_EXTENSIONS = {'.txt', '.md', '.json', '.py', '.js', '.html', '.css', '.xml', '.yaml', '.yml'}
SAFE_FILENAME_PATTERN = re.compile(r'^[a-zA-Z0-9._-]+$')
EMAIL_PATTERN = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
URL_PATTERN = re.compile(r'^https?://[^\s/$.?#].[^\s]*$')

# File operations
def ensure_directory(path: Union[str, Path]) -> Path:
    """Ensure directory exists, create if it doesn't"""
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    return path

def safe_filename(filename: str, max_length: int = 255) -> str:
    """Create a safe filename by removing/replacing unsafe characters"""
    # Remove or replace unsafe characters
    filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
    filename = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', filename)  # Remove control characters
    filename = filename.strip('. ')  # Remove leading/trailing dots and spaces
    
    # Ensure it's not empty
    if not filename:
        filename = 'unnamed_file'
    
    # Truncate if too long
    if len(filename) > max_length:
        name, ext = os.path.splitext(filename)
        max_name_length = max_length - len(ext)
        filename = name[:max_name_length] + ext
    
    return filename

def get_file_hash(file_path: Union[str, Path], algorithm: str = 'sha256') -> str:
    """Calculate hash of a file"""
    hash_func = hashlib.new(algorithm)
    
    with open(file_path, 'rb') as f:
        for chunk in iter(lambda: f.read(4096), b''):
            hash_func.update(chunk)
    
    return hash_func.hexdigest()

def get_content_hash(content: Union[str, bytes], algorithm: str = 'sha256') -> str:
    """Calculate hash of content"""
    if isinstance(content, str):
        content = content.encode('utf-8')
    
    hash_func = hashlib.new(algorithm)
    hash_func.update(content)
    return hash_func.hexdigest()

def cleanup_old_files(directory: Union[str, Path], max_age_hours: int = 24, 
                     pattern: str = '*', dry_run: bool = False) -> List[str]:
    """Clean up old files in a directory"""
    directory = Path(directory)
    if not directory.exists():
        return []
    
    cutoff_time = datetime.now() - timedelta(hours=max_age_hours)
    removed_files = []
    
    try:
        for file_path in directory.glob(pattern):
            if file_path.is_file():
                file_time = datetime.fromtimestamp(file_path.stat().st_mtime)
                if file_time < cutoff_time:
                    if not dry_run:
                        file_path.unlink()
                    removed_files.append(str(file_path))
                    logger.debug(f"{'Would remove' if dry_run else 'Removed'} old file: {file_path}")
    except Exception as e:
        logger.error(f"Error cleaning up files in {directory}: {e}")
    
    return removed_files

def get_file_size_human(size_bytes: int) -> str:
    """Convert file size to human readable format"""
    if size_bytes == 0:
        return "0 B"
    
    size_names = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    while size_bytes >= 1024 and i < len(size_names) - 1:
        size_bytes /= 1024.0
        i += 1
    
    return f"{size_bytes:.1f} {size_names[i]}"

def is_safe_path(path: Union[str, Path], base_path: Union[str, Path]) -> bool:
    """Check if path is safe (within base_path, no directory traversal)"""
    try:
        path = Path(path).resolve()
        base_path = Path(base_path).resolve()
        return str(path).startswith(str(base_path))
    except Exception:
        return False

def copy_file_safe(src: Union[str, Path], dst: Union[str, Path], 
                  overwrite: bool = False) -> bool:
    """Safely copy a file with validation"""
    try:
        src = Path(src)
        dst = Path(dst)
        
        if not src.exists():
            logger.error(f"Source file does not exist: {src}")
            return False
        
        if dst.exists() and not overwrite:
            logger.error(f"Destination file exists and overwrite=False: {dst}")
            return False
        
        # Ensure destination directory exists
        dst.parent.mkdir(parents=True, exist_ok=True)
        
        shutil.copy2(src, dst)
        logger.debug(f"Copied file from {src} to {dst}")
        return True
        
    except Exception as e:
        logger.error(f"Error copying file from {src} to {dst}: {e}")
        return False

# Validation utilities
def validate_email(email: str) -> bool:
    """Validate email address format"""
    return bool(EMAIL_PATTERN.match(email))

def validate_url(url: str) -> bool:
    """Validate URL format"""
    return bool(URL_PATTERN.match(url))

def validate_json(json_str: str) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
    """Validate JSON string and return parsed data"""
    try:
        data = json.loads(json_str)
        return True, data, None
    except json.JSONDecodeError as e:
        return False, None, str(e)

def validate_file_extension(filename: str, allowed_extensions: Optional[set] = None) -> bool:
    """Validate file extension"""
    if allowed_extensions is None:
        allowed_extensions = ALLOWED_EXTENSIONS
    
    ext = Path(filename).suffix.lower()
    return ext in allowed_extensions

def validate_file_size(file_path: Union[str, Path], max_size: int = MAX_FILE_SIZE) -> bool:
    """Validate file size"""
    try:
        size = Path(file_path).stat().st_size
        return size <= max_size
    except Exception:
        return False

def sanitize_input(text: str, max_length: int = 10000, 
                  allowed_chars: Optional[str] = None) -> str:
    """Sanitize user input"""
    if not text:
        return ""
    
    # Truncate if too long
    text = text[:max_length]
    
    # Remove null bytes and other control characters
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    
    # If allowed_chars specified, filter to only those
    if allowed_chars:
        text = ''.join(c for c in text if c in allowed_chars)
    
    return text.strip()

# String utilities
def truncate_string(text: str, max_length: int, suffix: str = '...') -> str:
    """Truncate string with suffix"""
    if len(text) <= max_length:
        return text
    
    return text[:max_length - len(suffix)] + suffix

def extract_json_from_text(text: str) -> Optional[Dict[str, Any]]:
    """Extract JSON object from text that may contain other content"""
    # Try to find JSON object in text
    json_patterns = [
        r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}',  # Simple nested JSON
        r'\{.*?\}',  # Basic JSON object
    ]
    
    for pattern in json_patterns:
        matches = re.findall(pattern, text, re.DOTALL)
        for match in matches:
            try:
                return json.loads(match)
            except json.JSONDecodeError:
                continue
    
    return None

def clean_text(text: str, remove_extra_whitespace: bool = True, 
              remove_special_chars: bool = False) -> str:
    """Clean and normalize text"""
    if not text:
        return ""
    
    # Remove extra whitespace
    if remove_extra_whitespace:
        text = re.sub(r'\s+', ' ', text)
        text = text.strip()
    
    # Remove special characters (keep alphanumeric, spaces, basic punctuation)
    if remove_special_chars:
        text = re.sub(r'[^a-zA-Z0-9\s.,!?;:()\[\]{}"\'-]', '', text)
    
    return text

def generate_random_string(length: int = 8, charset: str = 'alphanumeric') -> str:
    """Generate random string"""
    import random
    import string
    
    charsets = {
        'alphanumeric': string.ascii_letters + string.digits,
        'alpha': string.ascii_letters,
        'numeric': string.digits,
        'hex': string.hexdigits.lower(),
        'safe': string.ascii_letters + string.digits + '-_'
    }
    
    chars = charsets.get(charset, charset)
    return ''.join(random.choice(chars) for _ in range(length))

# Time utilities
def format_duration(seconds: float) -> str:
    """Format duration in human readable format"""
    if seconds < 1:
        return f"{seconds*1000:.0f}ms"
    elif seconds < 60:
        return f"{seconds:.1f}s"
    elif seconds < 3600:
        minutes = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{minutes}m {secs}s"
    else:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        return f"{hours}h {minutes}m"

def get_timestamp(format_str: str = '%Y-%m-%d %H:%M:%S') -> str:
    """Get current timestamp as formatted string"""
    return datetime.now().strftime(format_str)

def parse_timestamp(timestamp_str: str, format_str: str = '%Y-%m-%d %H:%M:%S') -> Optional[datetime]:
    """Parse timestamp string to datetime"""
    try:
        return datetime.strptime(timestamp_str, format_str)
    except ValueError:
        return None

# Retry utilities
def retry_with_backoff(max_retries: int = 3, base_delay: float = 1.0, 
                      max_delay: float = 60.0, backoff_factor: float = 2.0,
                      exceptions: Tuple = (Exception,)):
    """Decorator for retrying functions with exponential backoff"""
    def retry_decorator(func: Callable):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    
                    if attempt == max_retries:
                        logger.error(f"Function {func.__name__} failed after {max_retries + 1} attempts")
                        raise e
                    
                    delay = min(base_delay * (backoff_factor ** attempt), max_delay)
                    logger.warning(f"Function {func.__name__} failed (attempt {attempt + 1}/{max_retries + 1}), "
                                 f"retrying in {delay:.1f}s: {e}")
                    time.sleep(delay)
            
            raise last_exception
        
        return wrapper
    return retry_decorator

# Rate limiting utilities
class RateLimiter:
    """Simple rate limiter using token bucket algorithm"""
    
    def __init__(self, max_tokens: int, refill_rate: float):
        self.max_tokens = max_tokens
        self.refill_rate = refill_rate  # tokens per second
        self.tokens = max_tokens
        self.last_refill = time.time()
    
    def acquire(self, tokens: int = 1) -> bool:
        """Try to acquire tokens, return True if successful"""
        now = time.time()
        
        # Refill tokens based on time elapsed
        elapsed = now - self.last_refill
        self.tokens = min(self.max_tokens, self.tokens + elapsed * self.refill_rate)
        self.last_refill = now
        
        # Check if we have enough tokens
        if self.tokens >= tokens:
            self.tokens -= tokens
            return True
        
        return False
    
    def time_until_available(self, tokens: int = 1) -> float:
        """Get time in seconds until tokens are available"""
        if self.tokens >= tokens:
            return 0.0
        
        needed_tokens = tokens - self.tokens
        return needed_tokens / self.refill_rate

# Memory utilities
def get_memory_usage() -> Dict[str, float]:
    """Get current memory usage information"""
    try:
        import psutil
        process = psutil.Process()
        memory_info = process.memory_info()
        
        return {
            'rss_mb': memory_info.rss / 1024 / 1024,  # Resident Set Size
            'vms_mb': memory_info.vms / 1024 / 1024,  # Virtual Memory Size
            'percent': process.memory_percent(),
            'available_mb': psutil.virtual_memory().available / 1024 / 1024
        }
    except ImportError:
        return {'error': 'psutil not available'}
    except Exception as e:
        return {'error': str(e)}

# Configuration utilities
def load_config_file(file_path: Union[str, Path], 
                    default_config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Load configuration from file with fallback to defaults"""
    file_path = Path(file_path)
    
    if not file_path.exists():
        logger.warning(f"Config file not found: {file_path}")
        return default_config or {}
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            if file_path.suffix.lower() in ['.yaml', '.yml']:
                import yaml
                config = yaml.safe_load(f)
            else:
                config = json.load(f)
        
        # Merge with defaults if provided
        if default_config:
            merged_config = default_config.copy()
            merged_config.update(config)
            return merged_config
        
        return config
        
    except Exception as e:
        logger.error(f"Error loading config file {file_path}: {e}")
        return default_config or {}

def save_config_file(config: Dict[str, Any], file_path: Union[str, Path], 
                    format_type: str = 'json') -> bool:
    """Save configuration to file"""
    try:
        file_path = Path(file_path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(file_path, 'w', encoding='utf-8') as f:
            if format_type.lower() in ['yaml', 'yml']:
                import yaml
                yaml.safe_dump(config, f, default_flow_style=False, indent=2)
            else:
                json.dump(config, f, indent=2, ensure_ascii=False)
        
        logger.debug(f"Saved config to {file_path}")
        return True
        
    except Exception as e:
        logger.error(f"Error saving config to {file_path}: {e}")
        return False

# Temporary file utilities
class TemporaryDirectory:
    """Context manager for temporary directory with automatic cleanup"""
    
    def __init__(self, prefix: str = 'tutorgpt_', suffix: str = '', 
                 base_dir: Optional[str] = None):
        self.prefix = prefix
        self.suffix = suffix
        self.base_dir = base_dir
        self.path = None
    
    def __enter__(self) -> Path:
        self.path = Path(tempfile.mkdtemp(prefix=self.prefix, suffix=self.suffix, dir=self.base_dir))
        logger.debug(f"Created temporary directory: {self.path}")
        return self.path
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.path and self.path.exists():
            try:
                shutil.rmtree(self.path)
                logger.debug(f"Cleaned up temporary directory: {self.path}")
            except Exception as e:
                logger.error(f"Error cleaning up temporary directory {self.path}: {e}")

class TemporaryFile:
    """Context manager for temporary file with automatic cleanup"""
    
    def __init__(self, suffix: str = '', prefix: str = 'tutorgpt_', 
                 base_dir: Optional[str] = None, mode: str = 'w+b'):
        self.suffix = suffix
        self.prefix = prefix
        self.base_dir = base_dir
        self.mode = mode
        self.file = None
        self.path = None
    
    def __enter__(self):
        self.file = tempfile.NamedTemporaryFile(
            mode=self.mode, suffix=self.suffix, prefix=self.prefix,
            dir=self.base_dir, delete=False
        )
        self.path = Path(self.file.name)
        logger.debug(f"Created temporary file: {self.path}")
        return self.file
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.file:
            self.file.close()
        
        if self.path and self.path.exists():
            try:
                self.path.unlink()
                logger.debug(f"Cleaned up temporary file: {self.path}")
            except Exception as e:
                logger.error(f"Error cleaning up temporary file {self.path}: {e}")

# Logging utilities
def setup_logging(level: str = 'INFO', log_file: Optional[str] = None, 
                 format_string: Optional[str] = None) -> logging.Logger:
    """Setup logging configuration"""
    if format_string is None:
        format_string = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    
    # Configure root logger
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format=format_string,
        handlers=[
            logging.StreamHandler(),
            *([logging.FileHandler(log_file)] if log_file else [])
        ]
    )
    
    return logging.getLogger(__name__)

# Performance utilities
class Timer:
    """Context manager for timing operations"""
    
    def __init__(self, name: str = 'Operation', logger_func: Optional[Callable] = None):
        self.name = name
        self.logger_func = logger_func or logger.info
        self.start_time = None
        self.end_time = None
    
    def __enter__(self):
        self.start_time = time.time()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.end_time = time.time()
        duration = self.end_time - self.start_time
        self.logger_func(f"{self.name} completed in {format_duration(duration)}")
    
    @property
    def duration(self) -> Optional[float]:
        """Get duration if timing is complete"""
        if self.start_time and self.end_time:
            return self.end_time - self.start_time
        return None

def measure_time(func: Callable) -> Callable:
    """Decorator to measure function execution time"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.time()
        try:
            result = func(*args, **kwargs)
            duration = time.time() - start_time
            logger.debug(f"Function {func.__name__} executed in {format_duration(duration)}")
            return result
        except Exception as e:
            duration = time.time() - start_time
            logger.error(f"Function {func.__name__} failed after {format_duration(duration)}: {e}")
            raise
    
    return wrapper

# Data utilities
def deep_merge_dicts(dict1: Dict[str, Any], dict2: Dict[str, Any]) -> Dict[str, Any]:
    """Deep merge two dictionaries"""
    result = dict1.copy()
    
    for key, value in dict2.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge_dicts(result[key], value)
        else:
            result[key] = value
    
    return result

def flatten_dict(d: Dict[str, Any], parent_key: str = '', sep: str = '.') -> Dict[str, Any]:
    """Flatten nested dictionary"""
    items = []
    for k, v in d.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        if isinstance(v, dict):
            items.extend(flatten_dict(v, new_key, sep=sep).items())
        else:
            items.append((new_key, v))
    return dict(items)

def chunk_list(lst: List[Any], chunk_size: int) -> List[List[Any]]:
    """Split list into chunks of specified size"""
    return [lst[i:i + chunk_size] for i in range(0, len(lst), chunk_size)]

# Security utilities
def generate_secure_token(length: int = 32) -> str:
    """Generate cryptographically secure random token"""
    import secrets
    return secrets.token_urlsafe(length)

def hash_password(password: str, salt: Optional[str] = None) -> Tuple[str, str]:
    """Hash password with salt"""
    import secrets
    
    if salt is None:
        salt = secrets.token_hex(16)
    
    # Use PBKDF2 for password hashing
    import hashlib
    password_hash = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), 
                                       salt.encode('utf-8'), 100000)
    
    return password_hash.hex(), salt

def verify_password(password: str, password_hash: str, salt: str) -> bool:
    """Verify password against hash"""
    computed_hash, _ = hash_password(password, salt)
    return computed_hash == password_hash

if __name__ == '__main__':
    # Example usage and testing
    import logging
    logging.basicConfig(level=logging.INFO)
    
    # Test file operations
    with TemporaryDirectory() as temp_dir:
        print(f"Created temp directory: {temp_dir}")
        
        # Test file creation
        test_file = temp_dir / "test.txt"
        test_file.write_text("Hello, World!")
        
        # Test file hash
        file_hash = get_file_hash(test_file)
        print(f"File hash: {file_hash}")
        
        # Test file size
        size = test_file.stat().st_size
        print(f"File size: {get_file_size_human(size)}")
    
    # Test validation
    print(f"Email validation: {validate_email('test@example.com')}")
    print(f"URL validation: {validate_url('https://example.com')}")
    
    # Test string utilities
    text = "This is a very long text that needs to be truncated"
    print(f"Truncated: {truncate_string(text, 20)}")
    
    # Test timing
    with Timer("Test operation"):
        time.sleep(0.1)
    
    # Test rate limiter
    limiter = RateLimiter(max_tokens=5, refill_rate=1.0)
    print(f"Rate limit test: {limiter.acquire(3)}")
    print(f"Rate limit test: {limiter.acquire(3)}")
    
    # Test memory usage
    memory = get_memory_usage()
    print(f"Memory usage: {memory}")
    
    print("Utils test completed")