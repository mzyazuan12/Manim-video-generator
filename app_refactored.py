#!/usr/bin/env python3
"""
Refactored TutorGPT Application

This is a refactored version of the original app.py that addresses:
- Monolithic class decomposition
- Configuration centralization
- LLM interaction consolidation
- Error handling standardization
- Performance optimizations
"""

import os
import sys
import json
import time
import base64
import tempfile
import logging
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Union, Tuple
from dataclasses import dataclass, field
from enum import Enum
from concurrent.futures import ThreadPoolExecutor
import hashlib
import re
import ast
import subprocess
import shutil
import gc

# Flask and related imports
from flask import Flask, request, jsonify, send_file
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_cors import CORS

# Optional imports with fallbacks
try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    redis = None

try:
    from celery import Celery
    CELERY_AVAILABLE = True
except ImportError:
    CELERY_AVAILABLE = False
    Celery = None

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.text import Text
    from rich.syntax import Syntax
    from rich.progress import Progress, SpinnerColumn, TextColumn
    RICH_AVAILABLE = True
    console = Console()
except ImportError:
    RICH_AVAILABLE = False
    console = None

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False
    requests = None

try:
    from gtts import gTTS
    GTTS_AVAILABLE = True
except ImportError:
    GTTS_AVAILABLE = False
    gTTS = None

try:
    import PyPDF2
    from docx import Document
    DOCUMENT_PARSING_AVAILABLE = True
except ImportError:
    DOCUMENT_PARSING_AVAILABLE = False
    PyPDF2 = None
    Document = None

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False
    psutil = None

try:
    from duckduckgo_search import DDGS
    WEB_SEARCH_AVAILABLE = True
except ImportError:
    WEB_SEARCH_AVAILABLE = False
    DDGS = None

# Configuration Management
@dataclass
class Config:
    """Centralized configuration management"""
    # API Configuration
    openrouter_api_key: str = field(default_factory=lambda: os.getenv('OPENROUTER_API_KEY', ''))
    openrouter_base_url: str = 'https://openrouter.ai/api/v1/chat/completions'
    
    # Redis Configuration
    redis_url: str = field(default_factory=lambda: os.getenv('REDIS_URL', 'redis://localhost:6379/0'))
    
    # Celery Configuration
    celery_broker_url: str = field(default_factory=lambda: os.getenv('CELERY_BROKER_URL', 'redis://localhost:6379/0'))
    celery_result_backend: str = field(default_factory=lambda: os.getenv('CELERY_RESULT_BACKEND', 'redis://localhost:6379/0'))
    
    # Performance Configuration
    max_workers: int = 4
    cache_size_limit: int = 1000
    request_timeout: int = 30
    manim_timeout: int = 45
    
    # Rate Limiting
    rate_limit_default: str = "100 per minute"
    rate_limit_generate: str = "10 per minute"
    rate_limit_async: str = "5 per minute"
    
    # File paths
    temp_dir: str = field(default_factory=lambda: tempfile.mkdtemp(prefix="tutorgpt_"))
    
    def __post_init__(self):
        """Validate configuration after initialization"""
        if not self.openrouter_api_key:
            logging.warning("OpenRouter API key not found. Some features may not work.")

# Operation Modes
class OperationMode(Enum):
    """Enumeration for different operation modes"""
    VIDEO = "video"
    FLASHCARD = "flashcard"
    PRACTICE_EXAM = "practice_exam"
    TEXT_CHAT = "text_chat"
    VOICE_CHAT = "voice_chat"

# Error Handling
class TutorGPTError(Exception):
    """Base exception for TutorGPT application"""
    pass

class LLMError(TutorGPTError):
    """LLM-related errors"""
    pass

class RenderError(TutorGPTError):
    """Video rendering errors"""
    pass

class ValidationError(TutorGPTError):
    """Input validation errors"""
    pass

# Utility Functions
def log_rich_message(message: str, level: str = "info", title: str = None):
    """Centralized rich logging"""
    if RICH_AVAILABLE:
        if level == "error":
            console.print(Panel(f"[bold red]{message}[/bold red]", 
                               title=f"[bold red]{title or 'Error'}[/bold red]", 
                               border_style="red"))
        elif level == "success":
            console.print(f"[bold green]✓ {message}[/bold green]")
        elif level == "warning":
            console.print(f"[bold yellow]⚠ {message}[/bold yellow]")
        else:
            console.print(f"[bold blue]{message}[/bold blue]")

def create_error_response(error_msg: str, status_code: int = 500) -> Tuple[Dict, int]:
    """Standardized error response creation"""
    log_rich_message(error_msg, "error")
    logging.error(error_msg)
    return jsonify({'error': error_msg}), status_code

def validate_mode_params(data: Dict) -> OperationMode:
    """Validate and determine operation mode from request data"""
    video_mode = data.get('video_mode', False)
    flashcard_mode = data.get('flashcard_mode', False)
    practice_exam_mode = data.get('practice_exam_mode', False)
    
    # Ensure only one mode is active
    active_modes = sum([video_mode, flashcard_mode, practice_exam_mode])
    if active_modes > 1:
        raise ValidationError("Only one operation mode can be active at a time")
    
    if video_mode:
        return OperationMode.VIDEO
    elif flashcard_mode:
        return OperationMode.FLASHCARD
    elif practice_exam_mode:
        return OperationMode.PRACTICE_EXAM
    else:
        return OperationMode.TEXT_CHAT

# LLM Service
class LLMService:
    """Centralized LLM interaction service"""
    
    def __init__(self, config: Config):
        self.config = config
        self.session = requests.Session() if REQUESTS_AVAILABLE else None
        self._setup_session()
    
    def _setup_session(self):
        """Setup HTTP session with proper headers"""
        if self.session:
            self.session.headers.update({
                'Authorization': f'Bearer {self.config.openrouter_api_key}',
                'Content-Type': 'application/json',
                'HTTP-Referer': 'https://tutorgpt.app',
                'X-Title': 'TutorGPT'
            })
    
    def make_request(self, messages: List[Dict], model: str = "deepseek/deepseek-r1-0528:free", 
                    temperature: float = 0.7, max_tokens: int = 4000) -> Dict:
        """Make a request to the LLM API with retry logic"""
        if not self.session:
            raise LLMError("HTTP session not available")
        
        payload = {
            'model': model,
            'messages': messages,
            'temperature': temperature,
            'max_tokens': max_tokens
        }
        
        max_retries = 3
        for attempt in range(max_retries):
            try:
                response = self.session.post(
                    self.config.openrouter_base_url,
                    json=payload,
                    timeout=self.config.request_timeout
                )
                response.raise_for_status()
                return response.json()
            
            except requests.exceptions.RequestException as e:
                if attempt == max_retries - 1:
                    raise LLMError(f"LLM request failed after {max_retries} attempts: {str(e)}")
                time.sleep(2 ** attempt)  # Exponential backoff
    
    def extract_json_from_response(self, response_text: str) -> Dict:
        """Extract and parse JSON from LLM response"""
        # Try direct JSON parsing first
        try:
            return json.loads(response_text)
        except json.JSONDecodeError:
            pass
        
        # Try to find JSON in the response
        json_patterns = [
            r'```json\s*({.*?})\s*```',
            r'```\s*({.*?})\s*```',
            r'({.*?})',
        ]
        
        for pattern in json_patterns:
            matches = re.findall(pattern, response_text, re.DOTALL)
            for match in matches:
                try:
                    return json.loads(match)
                except json.JSONDecodeError:
                    continue
        
        raise LLMError(f"Could not extract valid JSON from response: {response_text[:200]}...")

# Cache Manager
class CacheManager:
    """Centralized cache management"""
    
    def __init__(self, config: Config):
        self.config = config
        self._caches = {
            'main': {},
            'decode': {},
            'video': {},
            'template': {}
        }
        self._cache_stats = {
            'hits': 0,
            'misses': 0,
            'total_requests': 0
        }
        self._lock = threading.Lock()
    
    def get(self, cache_name: str, key: str) -> Optional[Any]:
        """Get item from cache"""
        with self._lock:
            self._cache_stats['total_requests'] += 1
            if key in self._caches.get(cache_name, {}):
                self._cache_stats['hits'] += 1
                return self._caches[cache_name][key]
            else:
                self._cache_stats['misses'] += 1
                return None
    
    def set(self, cache_name: str, key: str, value: Any):
        """Set item in cache with size management"""
        with self._lock:
            cache = self._caches.get(cache_name, {})
            
            # Manage cache size
            if len(cache) >= self.config.cache_size_limit:
                # Remove oldest entries (simple FIFO)
                keys_to_remove = list(cache.keys())[:len(cache) // 2]
                for k in keys_to_remove:
                    del cache[k]
            
            cache[key] = value
            self._caches[cache_name] = cache
    
    def clear_all(self):
        """Clear all caches"""
        with self._lock:
            for cache in self._caches.values():
                cache.clear()
    
    def get_stats(self) -> Dict:
        """Get cache statistics"""
        with self._lock:
            hit_rate = (self._cache_stats['hits'] / max(self._cache_stats['total_requests'], 1)) * 100
            return {
                **self._cache_stats,
                'hit_rate': hit_rate,
                'cache_sizes': {name: len(cache) for name, cache in self._caches.items()}
            }

# Manim Helper
class ManimHelper:
    """Helper class for Manim-related operations"""
    
    def __init__(self, config: Config, cache_manager: CacheManager):
        self.config = config
        self.cache_manager = cache_manager
        self._compile_regex_patterns()
    
    def _compile_regex_patterns(self):
        """Pre-compile frequently used regex patterns"""
        self.patterns = {
            'scene_class': re.compile(r'class\s+(\w+)\s*\([^)]*(?:Scene|VoiceoverScene)[^)]*\)'),
            'json_extract': re.compile(r'```json\s*({.*?})\s*```', re.DOTALL),
            'latex_frac': re.compile(r'\\frac\{([^}]*)\}\{([^}]*)\}'),
            'malformed_unicode': re.compile(r'\\u[0-9a-fA-F]{0,3}(?![0-9a-fA-F])'),
        }
    
    def extract_scene_name(self, code: str) -> str:
        """Extract scene class name from Manim code"""
        match = self.patterns['scene_class'].search(code)
        return match.group(1) if match else "GeneratedScene"
    
    def validate_python_syntax(self, code: str) -> bool:
        """Validate Python syntax using AST"""
        try:
            ast.parse(code)
            return True
        except SyntaxError:
            return False
    
    def fix_common_issues(self, code: str) -> str:
        """Apply common Manim code fixes"""
        # Cache key for this code
        cache_key = hashlib.md5(code.encode()).hexdigest()
        cached_result = self.cache_manager.get('template', f"fix_{cache_key}")
        if cached_result:
            return cached_result
        
        fixed_code = code
        
        # Fix common issues
        fixes = [
            (r'\bcolour\b', 'color'),  # British to American spelling
            (r'\bcentre\b', 'center'),
            (r'Text\(([^)]+)\)', r'Text(\1, font_size=24)'),  # Add default font size
            (r'MathTex\(([^r][^"\'])', r'MathTex(r"\1'),  # Ensure raw strings
            (r'\\frac([0-9]+)', r'\\frac{\1}'),  # Fix malformed fractions
        ]
        
        for pattern, replacement in fixes:
            fixed_code = re.sub(pattern, replacement, fixed_code)
        
        # Ensure proper imports
        if 'from manim import *' not in fixed_code:
            fixed_code = 'from manim import *\n\n' + fixed_code
        
        self.cache_manager.set('template', f"fix_{cache_key}", fixed_code)
        return fixed_code

# Media Processor
class MediaProcessor:
    """Handle audio, video, and subtitle processing"""
    
    def __init__(self, config: Config):
        self.config = config
    
    def generate_audio(self, text: str, language: str = 'en') -> Optional[str]:
        """Generate audio from text using gTTS"""
        if not GTTS_AVAILABLE:
            raise TutorGPTError("gTTS not available for audio generation")
        
        try:
            # Language mapping
            lang_map = {
                'en': 'en', 'es': 'es', 'fr': 'fr', 'de': 'de',
                'it': 'it', 'pt': 'pt', 'ru': 'ru', 'ja': 'ja',
                'ko': 'ko', 'zh': 'zh', 'ar': 'ar', 'hi': 'hi'
            }
            
            tts_lang = lang_map.get(language, 'en')
            tts = gTTS(text=text, lang=tts_lang, slow=False)
            
            audio_path = os.path.join(self.config.temp_dir, "narration.mp3")
            tts.save(audio_path)
            
            return audio_path if os.path.exists(audio_path) else None
            
        except Exception as e:
            logging.error(f"Audio generation failed: {e}")
            return None
    
    def generate_srt(self, script: str) -> Optional[str]:
        """Generate SRT subtitle file from script"""
        try:
            sentences = re.split(r'[.!?]+', script)
            sentences = [s.strip() for s in sentences if s.strip()]
            
            srt_content = []
            start_time = 0
            
            for i, sentence in enumerate(sentences, 1):
                duration = max(2, len(sentence) * 0.1)  # Rough timing
                end_time = start_time + duration
                
                srt_content.append(f"{i}")
                srt_content.append(f"{self._format_time(start_time)} --> {self._format_time(end_time)}")
                srt_content.append(sentence)
                srt_content.append("")
                
                start_time = end_time
            
            srt_path = os.path.join(self.config.temp_dir, "narration.srt")
            with open(srt_path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(srt_content))
            
            return srt_path if os.path.exists(srt_path) else None
            
        except Exception as e:
            logging.error(f"SRT generation failed: {e}")
            return None
    
    def _format_time(self, seconds: float) -> str:
        """Format time for SRT format"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"
    
    def merge_video_audio(self, video_path: str, audio_path: str) -> Optional[str]:
        """Merge video and audio using FFmpeg"""
        try:
            output_path = os.path.join(self.config.temp_dir, "final_video.mp4")
            
            cmd = [
                'ffmpeg', '-y',
                '-i', video_path,
                '-i', audio_path,
                '-c:v', 'copy',
                '-c:a', 'aac',
                '-strict', 'experimental',
                output_path
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            
            if result.returncode == 0 and os.path.exists(output_path):
                return output_path
            else:
                logging.error(f"FFmpeg merge failed: {result.stderr}")
                return None
                
        except Exception as e:
            logging.error(f"Video/audio merge failed: {e}")
            return None

# Main Video Generator (Refactored)
class VideoGenerator:
    """Refactored video generator with separated concerns"""
    
    def __init__(self, config: Config):
        self.config = config
        self.llm_service = LLMService(config)
        self.cache_manager = CacheManager(config)
        self.manim_helper = ManimHelper(config, self.cache_manager)
        self.media_processor = MediaProcessor(config)
        
        # Performance monitoring
        self.stats = {
            'total_requests': 0,
            'successful_renders': 0,
            'failed_renders': 0,
            'avg_processing_time': 0,
            'cache_hits': 0
        }
        
        # Start monitoring thread
        self._start_monitoring()
    
    def _start_monitoring(self):
        """Start performance monitoring thread"""
        def monitor():
            while True:
                try:
                    # Cleanup old cache entries
                    if self.stats['total_requests'] % 100 == 0:
                        gc.collect()
                    time.sleep(60)  # Monitor every minute
                except Exception as e:
                    logging.error(f"Monitoring error: {e}")
        
        monitor_thread = threading.Thread(target=monitor, daemon=True)
        monitor_thread.start()
    
    def generate_content(self, prompt: str, mode: OperationMode, 
                        language: str = 'en', **kwargs) -> Dict:
        """Main content generation method"""
        start_time = time.time()
        self.stats['total_requests'] += 1
        
        try:
            # Generate cache key
            cache_key = self._generate_cache_key(prompt, mode, language, kwargs)
            
            # Check cache first
            cached_result = self.cache_manager.get('main', cache_key)
            if cached_result:
                self.stats['cache_hits'] += 1
                log_rich_message("Using cached result", "success")
                return cached_result
            
            # Generate system message based on mode
            system_message = self._get_system_message(mode, language)
            
            # Prepare messages
            messages = [
                {"role": "system", "content": system_message},
                {"role": "user", "content": prompt}
            ]
            
            # Add web search results if available
            if kwargs.get('web_search_results'):
                search_context = "\n\nWeb search results:\n" + str(kwargs['web_search_results'])
                messages[-1]['content'] += search_context
            
            # Make LLM request
            response = self.llm_service.make_request(messages)
            
            # Extract content
            content = response['choices'][0]['message']['content']
            
            # Parse based on mode
            if mode == OperationMode.VIDEO:
                result = self._parse_video_response(content)
            elif mode == OperationMode.FLASHCARD:
                result = self._parse_flashcard_response(content)
            elif mode == OperationMode.PRACTICE_EXAM:
                result = self._parse_exam_response(content)
            else:
                result = {'text_response': content}
            
            # Cache the result
            self.cache_manager.set('main', cache_key, result)
            
            # Update stats
            processing_time = time.time() - start_time
            self.stats['avg_processing_time'] = (
                (self.stats['avg_processing_time'] * (self.stats['total_requests'] - 1) + processing_time) /
                self.stats['total_requests']
            )
            
            return result
            
        except Exception as e:
            logging.error(f"Content generation failed: {e}", exc_info=True)
            return {'error': str(e)}
    
    def _generate_cache_key(self, prompt: str, mode: OperationMode, 
                           language: str, kwargs: Dict) -> str:
        """Generate cache key for request"""
        key_data = f"{prompt}_{mode.value}_{language}_{str(sorted(kwargs.items()))}"
        return hashlib.md5(key_data.encode()).hexdigest()
    
    def _get_system_message(self, mode: OperationMode, language: str) -> str:
        """Get system message based on mode"""
        base_prompt = f"You are TutorGPT, an AI tutor. Respond in {language}."
        
        if mode == OperationMode.VIDEO:
            return base_prompt + """
            
Generate educational video content with Manim code.
            
RETURN JSON: {"manim_code": "base64_encoded_code", "script": "narration", "title": "title", "duration": seconds}
            
Manim code requirements:
            - Use 'from manim import *'
            - Create a Scene class with construct method
            - Use proper Manim syntax and objects
            - Keep animations simple and educational
            - Encode the code in base64
            """
        
        elif mode == OperationMode.FLASHCARD:
            return base_prompt + """
            
Generate educational flashcards.
            
RETURN JSON: {"flashcards": [{"front": "question", "back": "answer"}], "title": "title", "total_cards": number}
            """
        
        elif mode == OperationMode.PRACTICE_EXAM:
            return base_prompt + """
            
Generate practice exam questions.
            
RETURN JSON: {"questions": [{"question": "text", "options": ["A", "B", "C", "D"], "correct_answer": 0, "explanation": "text"}], "exam_title": "title", "total_questions": number}
            """
        
        else:
            return base_prompt + " Provide helpful, educational responses."
    
    def _parse_video_response(self, content: str) -> Dict:
        """Parse video mode response"""
        try:
            data = self.llm_service.extract_json_from_response(content)
            
            # Validate required fields
            required_fields = ['manim_code', 'script', 'title']
            for field in required_fields:
                if field not in data:
                    raise ValidationError(f"Missing required field: {field}")
            
            # Decode Manim code
            try:
                decoded_code = base64.b64decode(data['manim_code']).decode('utf-8')
                data['manim_code'] = self.manim_helper.fix_common_issues(decoded_code)
            except Exception as e:
                logging.warning(f"Base64 decode failed, using raw code: {e}")
                data['manim_code'] = self.manim_helper.fix_common_issues(data['manim_code'])
            
            return data
            
        except Exception as e:
            logging.error(f"Video response parsing failed: {e}")
            return self._generate_fallback_video_response()
    
    def _parse_flashcard_response(self, content: str) -> Dict:
        """Parse flashcard mode response"""
        try:
            return self.llm_service.extract_json_from_response(content)
        except Exception as e:
            logging.error(f"Flashcard response parsing failed: {e}")
            return {
                'flashcards': [{'front': 'Error', 'back': 'Failed to generate flashcards'}],
                'title': 'Error',
                'total_cards': 1
            }
    
    def _parse_exam_response(self, content: str) -> Dict:
        """Parse exam mode response"""
        try:
            return self.llm_service.extract_json_from_response(content)
        except Exception as e:
            logging.error(f"Exam response parsing failed: {e}")
            return {
                'questions': [{
                    'question': 'Error generating exam',
                    'options': ['A', 'B', 'C', 'D'],
                    'correct_answer': 0,
                    'explanation': 'Failed to generate exam questions'
                }],
                'exam_title': 'Error',
                'total_questions': 1
            }
    
    def _generate_fallback_video_response(self) -> Dict:
        """Generate fallback video response"""
        fallback_code = """
from manim import *

class GeneratedScene(Scene):
    def construct(self):
        title = Text("Educational Content", font_size=48)
        subtitle = Text("Generated by TutorGPT", font_size=24)
        subtitle.next_to(title, DOWN)
        
        self.play(Write(title))
        self.play(Write(subtitle))
        self.wait(2)
"""
        
        return {
            'manim_code': fallback_code,
            'script': 'This is a simple educational animation generated by TutorGPT.',
            'title': 'Educational Content',
            'duration': 5
        }
    
    def render_video(self, manim_code: str, scene_name: str = None) -> str:
        """Render video from Manim code"""
        try:
            if not scene_name:
                scene_name = self.manim_helper.extract_scene_name(manim_code)
            
            # Validate syntax
            if not self.manim_helper.validate_python_syntax(manim_code):
                manim_code = self.manim_helper.fix_common_issues(manim_code)
            
            # Write code to temporary file
            code_file = os.path.join(self.config.temp_dir, "scene.py")
            with open(code_file, 'w', encoding='utf-8') as f:
                f.write(manim_code)
            
            # Render with Manim
            output_dir = os.path.join(self.config.temp_dir, "videos")
            os.makedirs(output_dir, exist_ok=True)
            
            cmd = [
                'manim', code_file, scene_name,
                '--format', 'mp4',
                '-ql',  # Low quality for speed
                '--progress_bar', 'none',
                '--verbosity', 'ERROR',
                '-o', output_dir
            ]
            
            result = subprocess.run(
                cmd, 
                capture_output=True, 
                text=True, 
                timeout=self.config.manim_timeout,
                cwd=self.config.temp_dir
            )
            
            if result.returncode == 0:
                # Find the generated video file
                for file in os.listdir(output_dir):
                    if file.endswith('.mp4'):
                        video_path = os.path.join(output_dir, file)
                        self.stats['successful_renders'] += 1
                        log_rich_message(f"Video rendered successfully: {video_path}", "success")
                        return video_path
            
            # If we get here, rendering failed
            self.stats['failed_renders'] += 1
            error_msg = f"Manim rendering failed: {result.stderr}"
            log_rich_message(error_msg, "error")
            raise RenderError(error_msg)
            
        except subprocess.TimeoutExpired:
            self.stats['failed_renders'] += 1
            raise RenderError(f"Manim rendering timed out after {self.config.manim_timeout} seconds")
        except Exception as e:
            self.stats['failed_renders'] += 1
            raise RenderError(f"Video rendering failed: {str(e)}")
    
    def get_stats(self) -> Dict:
        """Get performance statistics"""
        cache_stats = self.cache_manager.get_stats()
        return {
            **self.stats,
            **cache_stats
        }
    
    def cleanup(self):
        """Cleanup temporary files"""
        try:
            if os.path.exists(self.config.temp_dir):
                shutil.rmtree(self.config.temp_dir)
                log_rich_message(f"Cleaned up temp directory: {self.config.temp_dir}", "success")
        except Exception as e:
            logging.error(f"Cleanup failed: {e}")

# Initialize configuration and services
config = Config()
video_generator = VideoGenerator(config)

# Flask app setup
app = Flask(__name__)
CORS(app)

# Rate limiting
if REDIS_AVAILABLE:
    redis_client = redis.from_url(config.redis_url)
    limiter = Limiter(
        app,
        key_func=get_remote_address,
        storage_uri=config.redis_url,
        default_limits=[config.rate_limit_default]
    )
else:
    limiter = Limiter(
        app,
        key_func=get_remote_address,
        default_limits=[config.rate_limit_default]
    )

# Celery setup
if CELERY_AVAILABLE:
    celery = Celery(
        app.import_name,
        broker=config.celery_broker_url,
        backend=config.celery_result_backend
    )
else:
    celery = None

# Logging setup
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('app.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Routes
@app.route('/')
def index():
    """Main page"""
    return "TutorGPT API - Refactored Version"

@app.route('/api/generate', methods=['POST'])
@limiter.limit(config.rate_limit_generate)
def generate_content_endpoint():
    """Main content generation endpoint"""
    try:
        data = request.get_json()
        if not data:
            return create_error_response('No JSON data provided', 400)
        
        prompt = data.get('prompt', '').strip()
        if not prompt:
            return create_error_response('Prompt is required', 400)
        
        # Validate and determine mode
        try:
            mode = validate_mode_params(data)
        except ValidationError as e:
            return create_error_response(str(e), 400)
        
        language = data.get('language', 'en')
        
        # Generate content
        log_rich_message(f"Generating {mode.value} content...")
        result = video_generator.generate_content(
            prompt=prompt,
            mode=mode,
            language=language,
            web_search_results=data.get('web_search_results'),
            duration=data.get('duration', 30)
        )
        
        if 'error' in result:
            return create_error_response(result['error'], 502)
        
        # Handle video mode - render video
        if mode == OperationMode.VIDEO:
            try:
                scene_name = video_generator.manim_helper.extract_scene_name(result['manim_code'])
                video_path = video_generator.render_video(result['manim_code'], scene_name)
                
                # Generate audio and SRT
                audio_path = video_generator.media_processor.generate_audio(
                    result['script'], language
                )
                srt_path = video_generator.media_processor.generate_srt(result['script'])
                
                # Merge video and audio
                if audio_path:
                    final_video_path = video_generator.media_processor.merge_video_audio(
                        video_path, audio_path
                    )
                else:
                    final_video_path = video_path
                
                return jsonify({
                    'success': True,
                    'title': result.get('title'),
                    'script': result.get('script'),
                    'video_ready': bool(final_video_path),
                    'audio_ready': bool(audio_path),
                    'srt_ready': bool(srt_path),
                    'video_url': '/stream/video' if final_video_path else None,
                    'video_mode': True
                })
                
            except RenderError as e:
                return create_error_response(str(e), 500)
        
        # Handle other modes
        elif mode == OperationMode.PRACTICE_EXAM:
            if 'questions' in result:
                # Transform questions for frontend
                transformed_questions = []
                for q in result['questions']:
                    options = [{'id': chr(65 + i), 'text': opt} 
                              for i, opt in enumerate(q.get('options', []))]
                    correct_answer_id = chr(65 + q.get('correct_answer', 0))
                    
                    transformed_questions.append({
                        'question_text': q.get('question', ''),
                        'question_type': 'multiple_choice',
                        'options': options,
                        'correct_answer_id': correct_answer_id,
                        'explanation': q.get('explanation', '')
                    })
                
                return jsonify({
                    'success': True,
                    'exam_title': result.get('exam_title', 'Practice Exam'),
                    'questions': transformed_questions,
                    'total_questions': len(transformed_questions),
                    'passing_score_percentage': 70,
                    'practice_exam_mode': True
                })
            else:
                return create_error_response('Failed to generate practice exam questions', 500)
        
        elif mode == OperationMode.FLASHCARD:
            if 'flashcards' in result:
                return jsonify({
                    'success': True,
                    'flashcards': result['flashcards'],
                    'title': result.get('title', 'Flashcard Set'),
                    'total_cards': len(result['flashcards']),
                    'flashcard_mode': True
                })
            else:
                return jsonify({'success': True, 'text_response': str(result)})
        
        else:  # Text mode
            return jsonify({
                'success': True,
                'text_response': result.get('text_response', str(result))
            })
    
    except Exception as e:
        logger.error(f"Error in /generate endpoint: {e}", exc_info=True)
        return create_error_response(str(e), 500)

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    try:
        health_status = {
            'status': 'healthy',
            'timestamp': datetime.now().isoformat(),
            'services': {
                'redis': 'unknown',
                'celery': 'unknown'
            }
        }
        
        # Check Redis
        if REDIS_AVAILABLE:
            try:
                redis_client.ping()
                health_status['services']['redis'] = 'healthy'
            except Exception:
                health_status['services']['redis'] = 'unhealthy'
                health_status['status'] = 'degraded'
        
        # Check Celery
        if celery:
            try:
                inspect = celery.control.inspect()
                active_workers = inspect.active()
                if active_workers:
                    health_status['services']['celery'] = 'healthy'
                else:
                    health_status['services']['celery'] = 'no_workers'
                    health_status['status'] = 'degraded'
            except Exception:
                health_status['services']['celery'] = 'unhealthy'
                health_status['status'] = 'degraded'
        
        # Add system metrics if available
        if PSUTIL_AVAILABLE:
            try:
                health_status['metrics'] = {
                    'memory_percent': psutil.virtual_memory().percent,
                    'cpu_percent': psutil.cpu_percent(interval=0.1),
                    'disk_free_gb': round(psutil.disk_usage('/').free / (1024**3), 2)
                }
            except Exception:
                pass
        
        status_code = 200 if health_status['status'] == 'healthy' else 503
        return jsonify(health_status), status_code
        
    except Exception as e:
        logger.error(f"Health check failed: {e}", exc_info=True)
        return jsonify({
            'status': 'unhealthy',
            'error': str(e),
            'timestamp': datetime.now().isoformat()
        }), 503

@app.route('/api/stats', methods=['GET'])
@limiter.limit("60 per minute")
def get_performance_stats():
    """Get performance statistics"""
    try:
        stats = video_generator.get_stats()
        return jsonify({
            'success': True,
            'stats': stats,
            'timestamp': datetime.now().isoformat()
        })
    except Exception as e:
        logger.error(f"Error getting stats: {e}", exc_info=True)
        return create_error_response(f'Error getting stats: {str(e)}', 500)

@app.route('/api/cache-clear', methods=['POST'])
@limiter.limit("5 per minute")
def clear_cache():
    """Clear all caches"""
    try:
        video_generator.cache_manager.clear_all()
        gc.collect()
        
        return jsonify({
            'success': True,
            'message': 'All caches cleared successfully',
            'timestamp': datetime.now().isoformat()
        })
    except Exception as e:
        logger.error(f"Error clearing cache: {e}", exc_info=True)
        return create_error_response(f'Error clearing cache: {str(e)}', 500)

@app.route('/stream/video')
@limiter.limit("30 per minute")
def stream_video():
    """Stream generated video"""
    final_video_path = os.path.join(config.temp_dir, "final_video.mp4")
    if not os.path.exists(final_video_path):
        logger.warning(f"Video not found for streaming: {final_video_path}")
        return "Video not found", 404
    return send_file(final_video_path, mimetype="video/mp4", as_attachment=False, conditional=True)

# Error handlers
@app.errorhandler(429)
def ratelimit_handler(e):
    return create_error_response("Rate limit exceeded. Please try again later.", 429)

@app.errorhandler(500)
def internal_error(e):
    return create_error_response("Internal server error", 500)

# Cleanup on exit
import atexit
atexit.register(video_generator.cleanup)

if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Run the refactored Flask application')
    parser.add_argument('--port', type=int, default=int(os.environ.get('PORT', 5001)),
                       help='Port to run the Flask app on (default: 5001)')
    parser.add_argument('--debug', action='store_true',
                       help='Enable debug mode')
    args = parser.parse_args()
    
    port = args.port
    debug_mode = args.debug or os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'
    
    log_rich_message(f"Starting refactored TutorGPT on port {port}...", "success")
    app.run(host='0.0.0.0', port=port, debug=debug_mode)