import re
from flask import Flask, request, jsonify, render_template, send_file
import os
import sys
import subprocess
import tempfile
import json
from pathlib import Path
import requests
import shutil
import logging
from logging.handlers import RotatingFileHandler
import time
from datetime import datetime
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import base64
from functools import wraps
from typing import Any, Dict, Optional, Tuple
import atexit
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_cors import CORS
import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
import gc
import urllib.parse

# Initialize logger first
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
handler = RotatingFileHandler('app.log', maxBytes=10000000, backupCount=5)
handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
logger.addHandler(handler)

from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from gtts import gTTS
import redis
from celery import Celery
import psutil
import structlog
from performance_monitor import get_performance_monitor

# Rich console imports for better output formatting
try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.markdown import Markdown
    from rich.progress import Progress, SpinnerColumn, TextColumn
    from rich.syntax import Syntax
    from rich.table import Table
    from rich.text import Text
    from rich.logging import RichHandler
    RICH_AVAILABLE = True
    # Create a global console instance
    console = Console()
    # Configure rich logging handler
    rich_handler = RichHandler(console=console, rich_tracebacks=True)
    rich_handler.setFormatter(logging.Formatter("%(message)s"))
except ImportError:
    RICH_AVAILABLE = False
    print("Rich library not available. Install with: pip install rich")
    # Fallback console class
    class Console:
        def print(self, *args, **kwargs):
            print(*args)
        def rule(self, *args, **kwargs):
            print("=" * 50)
        def clear(self):
            pass
    # Create a fallback console instance
    console = Console()
# Document parsing imports
try:
    import PyPDF2
    from docx import Document
    DOCUMENT_PARSING_AVAILABLE = True
except ImportError:
    DOCUMENT_PARSING_AVAILABLE = False
    logger.warning("Document parsing libraries not available. Install PyPDF2 and python-docx for document upload functionality.")

# Removed manual syntax_fixer import - using LLM-based correction only

# Enhanced performance monitoring decorator with rich formatting
def monitor_performance(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        self = args[0] # Assuming first argument is self for instance methods
        start_time = time.time()
        
        # Execute function without Progress to avoid conflicts
        try:
            result = func(*args, **kwargs)
            end_time = time.time()
            duration = end_time - start_time
            
            # Log performance without Progress context to avoid conflicts
            if RICH_AVAILABLE:
                # Create performance summary table
                table = Table(title=f"Performance Summary: {func.__name__}")
                table.add_column("Metric", style="cyan")
                table.add_column("Value", style="green")
                table.add_row("Duration", f"{duration:.4f} seconds")
                table.add_row("Status", "[bold green]Success[/bold green]")
                
                console.print(table)
                self.logger.info(f"Performance: {func.__name__} executed in {duration:.4f} seconds.")
            else:
                self.logger.info(f"Performance: {func.__name__} executed in {duration:.4f} seconds.")
            return result
        except Exception as e:
            end_time = time.time()
            duration = end_time - start_time
            
            if RICH_AVAILABLE:
                # Create error summary panel
                error_panel = Panel(
                    f"[bold red]Function:[/bold red] {func.__name__}\n"
                    f"[bold red]Duration:[/bold red] {duration:.4f} seconds\n"
                    f"[bold red]Error:[/bold red] {str(e)}",
                    title="[bold red]Performance Error[/bold red]",
                    border_style="red"
                )
                console.print(error_panel)
            
            self.logger.error(f"Performance: {func.__name__} failed in {duration:.4f} seconds with error: {e}", exc_info=True)
            raise # Re-raise the exception after logging
    return wrapper

# Initialize rich console
console = Console() if RICH_AVAILABLE else Console()

# Enhanced logging configuration with QueueHandler for Celery safety
import queue
import threading
from logging.handlers import QueueHandler, QueueListener

log_file_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'app.log')

class SafeRichHandler(logging.Handler):
    """Thread-safe logging handler that uses rich console for better formatting."""
    def __init__(self, console):
        super().__init__()
        self.console = console
        self._lock = threading.Lock()
    
    def emit(self, record):
        try:
            with self._lock:
                msg = self.format(record)
                if record.levelno >= logging.ERROR:
                    self.console.print(f"[bold red]ERROR:[/bold red] {msg}")
                elif record.levelno >= logging.WARNING:
                    self.console.print(f"[bold yellow]WARNING:[/bold yellow] {msg}")
                elif record.levelno >= logging.INFO:
                    self.console.print(f"[bold blue]INFO:[/bold blue] {msg}")
                else:
                    self.console.print(f"[dim]DEBUG:[/dim] {msg}")
        except Exception:
            self.handleError(record)

# Setup logging with QueueHandler for Celery safety
log_queue = queue.Queue(-1)  # Unlimited queue size
queue_handler = QueueHandler(log_queue)

# Create target handlers
file_handler = RotatingFileHandler(log_file_path, maxBytes=10*1024*1024, backupCount=5)
file_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))

handlers = [file_handler]
if RICH_AVAILABLE:
    rich_handler = SafeRichHandler(console)
    rich_handler.setLevel(logging.INFO)
    handlers.append(rich_handler)
else:
    handlers.append(logging.StreamHandler(sys.stdout))

# Start QueueListener in a separate thread
queue_listener = QueueListener(log_queue, *handlers, respect_handler_level=True)
queue_listener.start()

# Setup root logger with QueueHandler
logging.basicConfig(
    level=logging.INFO,
    handlers=[queue_handler]
)
logger = logging.getLogger(__name__)

console.print(f"[bold green]Logger '{logger.name}' initialized successfully with rich formatting.[/bold green]")

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'
CORS(app) # Enable CORS for all routes

# Initialize performance monitor
app.performance_monitor = get_performance_monitor()

# Redis configuration
REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
try:
    redis_client = redis.from_url(REDIS_URL)
    redis_client.ping()  # Test connection
    REDIS_AVAILABLE = True
    console.print("[bold green]✓ Redis connection established[/bold green]")
except Exception as e:
    REDIS_AVAILABLE = False
    console.print(f"[bold yellow]⚠ Redis not available, falling back to memory storage: {e}[/bold yellow]")
    redis_client = None

# Celery configuration
app.config['CELERY_BROKER_URL'] = REDIS_URL
app.config['result_backend'] = REDIS_URL
app.config['task_serializer'] = 'json'
app.config['accept_content'] = ['json']
app.config['result_serializer'] = 'json'
app.config['timezone'] = 'UTC'

# Initialize Celery
celery = Celery(app.name, broker=app.config['CELERY_BROKER_URL'])
celery.conf.update(app.config)

# Initialize Flask-Limiter with Redis if available
if REDIS_AVAILABLE:
    limiter = Limiter(
        app=app,
        key_func=get_remote_address,
        default_limits=["500 per day", "100 per hour"],  # Increased limits for production
        storage_uri=REDIS_URL,
    )
else:
    limiter = Limiter(
        app=app,
        key_func=get_remote_address,
        default_limits=["200 per day", "50 per hour"],
        storage_uri="memory://",
    )

# Load environment variables from .env file if it exists
env_file = Path('.env')
if env_file.exists():
    with open(env_file, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                os.environ[key.strip()] = value.strip()

# OpenRouter API configuration
OPENROUTER_API_KEY = os.getenv('OPENROUTER_API_KEY', 'REMOVED_KEY')
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

if not OPENROUTER_API_KEY:
    print("❌ OPENROUTER_API_KEY not found")
    print("   Please set your OpenRouter API key")
    sys.exit(1)

# Configure requests session for connection pooling and retries with exponential backoff
REQUESTS_SESSION = requests.Session()
retries = Retry(
    total=5,
    backoff_factor=1,  # Increased backoff factor
    status_forcelist=[500, 502, 503, 504, 429],  # Added 429 for rate limiting
    allowed_methods=["HEAD", "GET", "POST"],
    raise_on_status=False
)
REQUESTS_SESSION.mount('http://', HTTPAdapter(max_retries=retries, pool_connections=20, pool_maxsize=20))
REQUESTS_SESSION.mount('https://', HTTPAdapter(max_retries=retries, pool_connections=20, pool_maxsize=20))
REQUESTS_SESSION.headers.update({'Content-Type': 'application/json'})

# Enhanced retry logic for OpenRouter API
def make_openrouter_request(payload, timeout=60, max_retries=3):
    """Make OpenRouter API request with exponential backoff retry logic."""
    for attempt in range(max_retries):
        try:
            # OpenRouter uses standard OpenAI format
            openrouter_payload = {
                "model": "deepseek/deepseek-r1-0528:free",
                "messages": payload.get("messages", []),
                "temperature": payload.get("temperature", 0.7),
                "max_tokens": payload.get("max_tokens", 80000)
            }
            
            response = REQUESTS_SESSION.post(
                f"{OPENROUTER_BASE_URL}/chat/completions",
                headers={
                    "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://localhost:3000",
                    "X-Title": "AI Tutor"
                },
                json=openrouter_payload,
                timeout=timeout
            )
            
            if response.status_code == 200:
                try:
                    # OpenRouter returns standard OpenAI format
                    openrouter_response = response.json()
                    logger.info(f"OpenRouter API response received successfully")
                    # OpenRouter already returns OpenAI format, just return the response
                    return response
                    
                except (json.JSONDecodeError, ValueError) as e:
                    logger.error(f"Error parsing OpenRouter JSON response: {e}")
                    logger.error(f"Raw response content: {response.text[:1000]}...")  # Log first 1000 chars
                    # Return a fallback response
                    fallback_format = {
                        "choices": [{
                            "message": {
                                "content": "Error: Received malformed JSON response from OpenRouter API. Please try again."
                            }
                        }]
                    }
                    class MockResponse:
                        def __init__(self, data, status_code):
                            self._data = data
                            self.status_code = status_code
                        def json(self):
                            return self._data
                    return MockResponse(fallback_format, 200)
            elif response.status_code in [502, 503, 504, 429]:
                wait_time = (2 ** attempt) + (0.1 * attempt)  # Exponential backoff
                logger.warning(f"OpenRouter API error {response.status_code}, retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})")
                time.sleep(wait_time)
                continue
            else:
                # For other errors, don't retry
                return response
                
        except requests.exceptions.Timeout:
            wait_time = (2 ** attempt) + (0.1 * attempt)
            logger.warning(f"OpenRouter API timeout, retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})")
            time.sleep(wait_time)
            continue
        except Exception as e:
            logger.error(f"OpenRouter API request failed: {e}")
            if attempt == max_retries - 1:
                raise
            time.sleep(2 ** attempt)
            continue
    
    raise Exception(f"OpenRouter API failed after {max_retries} attempts")

# Supported languages for TTS
SUPPORTED_LANGUAGES = {
    'en': 'English',
    'es': 'Spanish',
    'fr': 'French',
    'de': 'German',
    'it': 'Italian',
    'pt': 'Portuguese',
    'ru': 'Russian',
    'ja': 'Japanese',
    'ko': 'Korean',
    'zh': 'Chinese',
    'ar': 'Arabic',
    'hi': 'Hindi'
}


class VideoGenerator:
    def __init__(self, logger, make_openrouter_request_func):
        self.logger = logger
        self._cache = {}  # Add back cache initialization
        self._video_cache = {}  # Add back video cache initialization
        self.make_openrouter_request = make_openrouter_request_func
        self.temp_dir = tempfile.mkdtemp()
        self.logger.info(f"Created temporary directory: {self.temp_dir}")
        atexit.register(self.cleanup)
        
        # Ultra-fast performance optimizations
        self._performance_stats = {
            'total_requests': 0,
            'cache_hits': 0,
            'syntax_fixes': 0,
            'fallback_uses': 0,
            'avg_processing_time': 0,
            'error_recovery_success': 0,
            'animation_errors_fixed': 0,
            'unicode_errors_fixed': 0,
            'file_path_errors_fixed': 0,
            'emergency_fallbacks': 0,
            'name_errors_prevented': 0
        }
        
        # Advanced caching and processing
        self._decode_cache = {}
        self._regex_cache = None
        self._lang_cache = None
        self._template_cache = {}
        self._thread_pool = ThreadPoolExecutor(max_workers=4)
        self._memory_threshold = 0.8
        self.cache_size = 100
        
        # Start performance monitoring
        self._start_monitoring()

    def extract_json(self, raw: str) -> dict:
        """
        Pull the first valid JSON object out of an arbitrary
        string that may contain markdown or chit-chat.
        Enhanced to handle partial/truncated JSON.
        """
        import json, re

        # 1. Drop fences/backticks and warning comments
        raw = re.sub(r"```(?:json)?|```", "", raw)
        raw = re.sub(r"//.*?\n", "", raw)  # Remove warning comments

        # 2. Find first { and last } for more robust extraction
        first_brace = raw.find('{')
        last_brace = raw.rfind('}')
        
        if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
            json_text = raw[first_brace:last_brace + 1]
            try:
                parsed = json.loads(json_text)
                # Validate it's a dictionary
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError as e:
                self.logger.warning(f"JSON decode error with brace method: {e}")
        
        # 3. Fallback: try original regex method
        match = re.search(r"(\{.*\}|\[.*\])", raw, re.DOTALL)
        if match:
            json_blob = match.group(0)
            try:
                parsed = json.loads(json_blob)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError as e:
                self.logger.warning(f"JSON decode error with regex method: {e}")
        
        # 4. Last resort: try to find any JSON-like structure
        json_pattern = r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}'
        matches = re.findall(json_pattern, raw, re.DOTALL)
        
        for match in matches:
            try:
                parsed = json.loads(match)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                continue
        
        raise ValueError(f"No valid JSON found. Raw response (first 500 chars): {raw[:500]}...")

    def _call_llm(self, messages, temperature=0.7, max_tokens=80000, model="deepseek/deepseek-r1-0528:free"):
        """Helper to call the OpenRouter LLM with retry logic."""
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens
        }

        try:
            response = self.make_openrouter_request(payload)
            if response.status_code == 200:
                return response.json()
            else:
                self.logger.error(f"LLM API error: {response.status_code} - {response.text}")
                return {"error": f"LLM API failed: {response.status_code} - {response.text}"}
        except Exception as e:
            self.logger.error(f"Error during LLM API call: {e}", exc_info=True)
            return {"error": f"Error calling LLM API: {str(e)}"}
    
    def _call_openrouter_continuation(self, partial_content: str) -> str:
        """Attempt to complete truncated JSON by calling OpenRouter with the partial content."""
        try:
            continuation_messages = [
                {"role": "system", "content": "You are completing a truncated JSON response. Return ONLY the missing JSON content to complete the structure. Do not include explanations or markdown."},
                {"role": "user", "content": f"Complete this truncated JSON:\n{partial_content[-500:]}"}
            ]
            
            response = self._call_llm(
                messages=continuation_messages,
                temperature=0,
                max_tokens=512,
                model="deepseek/deepseek-r1-0528:free"
            )
            
            if response and "choices" in response and len(response["choices"]) > 0:
                continuation = response["choices"][0]["message"]["content"]
                return continuation.strip()
            else:
                self.logger.warning("Failed to get continuation response")
                return ""
                
        except Exception as e:
            self.logger.error(f"Error in continuation call: {e}")
            return ""

    def generate_manim_code(self, prompt: str, language: str = 'en', video_mode: bool = True, flashcard_mode: bool = False, practice_exam_mode: bool = False, web_search_mode: bool = False, duration: str = 'medium', image_data: str = None, image_filename: str = None, web_search_results: str = None) -> dict:
        # Performance tracking
        start_time = time.time()
        self._performance_stats['total_requests'] += 1
        
        try:
            # Create a cache key based on the input parameters
            cache_key = f"{prompt}_{language}_{video_mode}_{flashcard_mode}_{practice_exam_mode}_{web_search_mode}_{duration}_{image_filename}_{hash(web_search_results if web_search_results else '')}"
            if cache_key in self._cache:
                self._performance_stats['cache_hits'] += 1
                self.logger.info("Returning cached response")
                return self._cache[cache_key]

            # Map duration to seconds
            duration_map = {'short': 30, 'medium': 60, 'long': 120}
            duration_seconds = duration_map.get(duration, 60)
            
            # Determine the mode and set appropriate system message
            if video_mode:
                system_message = (
                    f"### ROLE ###\n"
                    f"You are a senior Python/Manim engineer who writes SHORT, syntactically perfect animations for education.\n"
                    "ALWAYS answer with a single JSON object, no markdown, no chat.\n\n"
                    "REQUIRED JSON KEYS\n"
                    "{\n"
                    '"manim_code" : "<base64-encoded .py source>",   # one class, one construct\n'
                    '"script"     : "<narration in the target language>",\n'
                    '"title"      : "<≤60 chars>",\n'
                    f'"duration"   : {duration_seconds}                    # 30 = short, 60 = medium, 120 = long\n'
                    "}\n\n"
                    "LANGUAGE\n"
                    f"The value of `script` **must be only in the requested language** ({language}).\n\n"
                    "QUALITY / SAFETY CHECKLIST\n"
                    "✓ starts with `from manim import *`\n"
                    "✓ single class `GeneratedScene(Scene)` or `(ThreeDScene)`\n"
                    "✓ valid Python; compile() must succeed\n"
                    "✓ raw-string LaTeX `MathTex(r\"…\")`\n"
                    "✓ no unknown kwargs (`axis_config`, `stroke_width`, …)\n"
                    "✓ balanced (), {}, [], '', \"\"\n"
                    "✓ footer\n"
                    "```\n"
                    "if __name__==\"__main__\":\n"
                    "    from manim import cli\n"
                    "    cli.main()\n"
                    "```\n\n"
                    "DURATION\n"
                    f"Scale the complexity so the real run time ≈ {duration_seconds} seconds.\n"
                    "6. Proper imports at the top\n"
                    "7. Valid Python syntax throughout\n"
                    "8. **CRITICAL PARAMETER NAMES** (common error source):\n"
                    "   - Use 'axis_config' NOT 'axic_config', 'axi_config', 'axes_config'\n"
                    "   - Use 'stroke_width' NOT 'stroke_widthB'\n"
                    "   - Use 'fill_opacity' NOT 'fill_opacityB'\n"
                    "   - Use 'run_time' NOT 'run_timeB'\n"
                    "   - Use 'rate_func' NOT 'rate_funcB'\n"
                    "   - Use 'color' NOT 'coolor' or 'colour'\n"
                    "9. **MANIM OBJECT VALIDATION**:\n"
                    "   - Axes() uses 'axis_config', not 'axic_config'\n"
                    "   - Text() uses 'color', 'font_size'\n"
                    "   - Circle() uses 'radius', 'color', 'stroke_width'\n"
                    "   - Always double-check parameter spelling\n\n"
                    "### TEMPLATE STRUCTURE ###\n"
                    "```python\n"
                    "from manim import *\n\n"
                    "class GeneratedScene(Scene):  # or ThreeDScene for 3D\n"
                    "    def construct(self):\n"
                    "        # 1. Setup ----------------------------------------------------------\n"
                    "        # Define constants and create objects\n"
                    "        # 2. Layout (no overlap) -------------------------------------------\n"
                    "        # Use VGroup().arrange() for sequential items\n"
                    "        # Use .next_to() for positioning\n"
                    "        # 3. Animation ------------------------------------------------------\n"
                    "        # self.play() calls for animations\n"
                    "        # 4. Camera tweaks (3-D only) --------------------------------------\n"
                    "        # if isinstance(self, ThreeDScene): self.move_camera(...)\n\n"
                    "if __name__ == '__main__':\n"
                    "    from manim import cli\n"
                    "    cli.main()\n"
                    "```\n\n"
                    "STAY ON TOPIC. Create concise content directly related to the user's question. RESPOND ONLY IN JSON FORMAT."
                )
            elif flashcard_mode:
                system_message = (
                    f"You are FlashcardGPT. Generate focused flashcards in {language}.\n"
                    "CRITICAL: You MUST respond ONLY with valid JSON. No conversational text.\n"
                    "STAY ON TOPIC. Create concise cards directly related to the user's question.\n"
                    "REQUIRED JSON FORMAT: {{\"flashcards\": [{{\"question\": \"text\", \"answer\": \"text\", \"explanation\": \"brief\"}}], \"title\": \"title\"}}"
                )
            elif practice_exam_mode:
                system_message = (
                    f"You are ExamGPT. Generate focused exam questions in {language}.\n"
                    "CRITICAL: You MUST respond ONLY with valid JSON. No conversational text.\n"
                    "STAY ON TOPIC. Create concise questions directly related to the user's request.\n"
                    "REQUIRED JSON FORMAT: {{\"questions\": [{{\"question\": \"text\", \"options\": [\"A\", \"B\", \"C\", \"D\"], \"correct_answer\": \"A\", \"explanation\": \"brief\"}}], \"title\": \"title\"}}"
                )
            else:
                system_message = (
                    f"You are a helpful AI tutor. Provide focused, concise responses in {language}.\n"
                    "CRITICAL: You MUST respond ONLY with valid JSON. No conversational text.\n"
                    "STAY ON TOPIC. Answer directly without unnecessary elaboration.\n"
                    "REQUIRED JSON FORMAT: {{\"response\": \"concise_explanation\", \"title\": \"topic\"}}"
                )

            # Create the messages for the LLM
            messages = [
                {"role": "system", "content": system_message},
                {"role": "user", "content": prompt}
            ]
            
            if web_search_mode and web_search_results:
                messages.append({"role": "user", "content": f"Here are some web search results to incorporate: {web_search_results}"})
            
            if image_data:
                messages.append({
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Analyze this image for context:"},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_data}"}}
                    ]
                })

            # Call the LLM
            self.logger.info("Calling LLM for content generation...")
            llm_response = self._call_llm(messages, temperature=0.7, max_tokens=80000)

            if "error" in llm_response:
                self.logger.error(f"LLM API error: {llm_response['error']}")
                return {"error": f"LLM API error: {llm_response['error']}"}

            # Attempt to parse the JSON response
            try:
                generated_content = llm_response['choices'][0]['message']['content']
                self.logger.info(f"Raw LLM response length: {len(generated_content)} chars")
                self.logger.debug(f"Raw LLM response (first 1000 chars): {generated_content[:1000]}")
                
                # Clean and validate JSON response
                cleaned_content = self._clean_json_response(generated_content)
                self.logger.debug(f"Cleaned content (first 1000 chars): {cleaned_content[:1000]}")
                parsed_response = self.extract_json(cleaned_content)
                self.logger.info(f"Successfully parsed LLM response with keys: {list(parsed_response.keys()) if parsed_response else 'None'}")

            except (json.JSONDecodeError, ValueError, KeyError) as e:
                self.logger.error(f"Failed to parse LLM response JSON or missing key: {e}. Raw response (first 500 chars): {generated_content[:500]}...")
                
                # Check if this might be a truncated response due to MAX_TOKENS
                if "No valid JSON found" in str(e) and len(generated_content) > 1000:
                    self.logger.info("Attempting to complete truncated JSON response...")
                    continuation = self._call_openrouter_continuation(generated_content)
                    if continuation:
                        try:
                            completed_content = generated_content + continuation
                            cleaned_content = self._clean_json_response(completed_content)
                            parsed_response = self.extract_json(cleaned_content)
                            self.logger.info("Successfully completed truncated JSON response")
                        except Exception as continuation_error:
                            self.logger.warning(f"Failed to parse completed JSON: {continuation_error}")
                            parsed_response = None
                    else:
                        parsed_response = None
                else:
                    parsed_response = None
                
                # If continuation failed or wasn't attempted, try fallback
                if parsed_response is None:
                    if video_mode:
                        try:
                            self.logger.info(f"Attempting fallback response generation for language: {language}")
                            fallback_response = self._generate_fallback_response(language, prompt, 'video')
                            if fallback_response and isinstance(fallback_response, dict):
                                parsed_response = fallback_response
                                self.logger.info(f"Successfully generated fallback response for video mode in language: {language}")
                            else:
                                self.logger.error(f"Fallback response is invalid: {type(fallback_response)} - {fallback_response}")
                                return {"error": f"Failed to generate fallback response for video content: {e}. Raw: {generated_content[:100]}..."}
                        except Exception as fallback_error:
                            self.logger.error(f"Exception in fallback response generation: {fallback_error}", exc_info=True)
                            return {"error": f"Fallback generation failed: {fallback_error}. Original error: {e}"}
                    else:
                        return {"error": f"Failed to parse LLM response: {e}. Raw: {generated_content[:100]}..."}

            # Check if parsed_response is valid before proceeding
            if parsed_response is None:
                self.logger.error("parsed_response is None - all parsing and fallback attempts failed")
                return {"error": "Failed to generate valid response - all attempts failed"}

            # Validate required fields based on mode
            if video_mode:
                required_fields = ['manim_code', 'script', 'title', 'duration']
                # Validate duration format and value from LLM response
                if 'duration' in parsed_response:
                    try:
                        llm_proposed_duration = int(parsed_response['duration'])
                        # Compare with the initially requested duration_seconds
                        # Allow some flexibility: at least 5s, or 50% of target up to 150% of target + 30s leeway
                        min_acceptable_llm_duration = max(5, int(duration_seconds * 0.5))
                        max_acceptable_llm_duration = int(duration_seconds * 1.5) + 30 

                        if not (min_acceptable_llm_duration <= llm_proposed_duration <= max_acceptable_llm_duration):
                            self.logger.warning(f"LLM proposed duration {llm_proposed_duration}s is significantly different from target {duration_seconds}s (acceptable range: {min_acceptable_llm_duration}-{max_acceptable_llm_duration}s). Overriding with target duration: {duration_seconds}s.")
                            parsed_response['duration'] = duration_seconds # Override with our target
                        else:
                            # If LLM's duration is acceptable, use it, but ensure it's an int for later processing
                            parsed_response['duration'] = llm_proposed_duration
                            self.logger.info(f"LLM proposed duration {llm_proposed_duration}s accepted (target: {duration_seconds}s).")

                    except ValueError:
                        self.logger.error(f"LLM returned non-integer duration: {parsed_response['duration']}. Overriding with target {duration_seconds}s.")
                        parsed_response['duration'] = duration_seconds # Override with our target if format is invalid
                else:
                    self.logger.warning(f"LLM response missing 'duration' field. Using target {duration_seconds}s.")
                    parsed_response['duration'] = duration_seconds # Add if missing

            elif flashcard_mode:
                required_fields = ['flashcards', 'title']
            elif practice_exam_mode:
                required_fields = ['questions', 'title']
            else:
                required_fields = ['response', 'title']

            missing_fields = [field for field in required_fields if field not in parsed_response]
            if missing_fields:
                self.logger.error(f"Missing required fields in LLM response: {missing_fields}")
                # If duration was the only missing field and we've just added it, re-check
                if video_mode and 'duration' in required_fields and 'duration' in parsed_response and 'duration' in missing_fields:
                    missing_fields.remove('duration') # remove it if we just added it
                    if not missing_fields: # if that was the only one, we are good
                        self.logger.info("Successfully added missing 'duration' field.")
                    else:
                        return {"error": f"LLM response still missing required fields after duration fix: {missing_fields}"}
                else:
                    return {"error": f"LLM response missing required fields: {missing_fields}"}

            # Ultra-fast Manim code processing with advanced error recovery
            if video_mode:
                manim_code_raw = parsed_response.get('manim_code')
                if manim_code_raw:
                    # Performance optimization: Cache decoded results
                    cache_key_code = f"decoded_{hash(manim_code_raw)}"
                    if hasattr(self, '_decode_cache') and cache_key_code in self._decode_cache:
                        parsed_response['manim_code'] = self._decode_cache[cache_key_code]
                        self.logger.info(f"Using cached decoded Manim code for language: {language}")
                    else:
                        # Initialize decode cache if not exists
                        if not hasattr(self, '_decode_cache'):
                            self._decode_cache = {}
                        
                        manim_code_raw_cleaned = manim_code_raw.replace('\n', '').replace('\\n', '')
                        
                        # Multi-stage error recovery system
                        recovery_attempts = [
                            self._attempt_direct_decode,
                            self._attempt_fixed_decode,
                            self._attempt_emergency_decode,
                            self._attempt_fallback_generation
                        ]
                        
                        manim_code = None
                        for i, attempt_func in enumerate(recovery_attempts):
                            try:
                                manim_code = attempt_func(manim_code_raw_cleaned, language, parsed_response)
                                if manim_code:
                                    # Validate the code
                                    compile(manim_code, '<manim>', 'exec')
                                    
                                    # Track performance stats
                                    if i == 1:  # _attempt_fixed_decode
                                        self._performance_stats['syntax_fixes'] += 1
                                    elif i == 3:  # _attempt_fallback_generation
                                        self._performance_stats['fallback_uses'] += 1
                                    
                                    self._performance_stats['error_recovery_success'] += 1
                                    break
                            except Exception as e:
                                self.logger.debug(f"Recovery attempt {attempt_func.__name__} failed: {e}")
                                continue
                        
                        if manim_code:
                            # Pre-validate and fix the code before caching
                            try:
                                validated_code = self._pre_validate_and_fix_code(manim_code)
                                if validated_code:
                                    manim_code = validated_code
                                    self.logger.info("Pre-validation successful - code enhanced")
                                else:
                                    self.logger.warning("Pre-validation failed - using original code")
                            except Exception as e:
                                self.logger.warning(f"Pre-validation error: {e} - using original code")
                            
                            # Cache successful result
                            self._decode_cache[cache_key_code] = manim_code
                            parsed_response['manim_code'] = manim_code
                            self.logger.info(f"Successfully processed Manim code for language: {language}")
                        else:
                            return {"error": "All Manim code recovery attempts failed"}
                else:
                    self.logger.warning("manim_code field is missing or empty for video_mode.")
                    return {"error": "Manim code missing from LLM response for video mode."}

            # Cache the response
            self._cache[cache_key] = parsed_response
            
            # Update performance stats
            processing_time = time.time() - start_time
            self._performance_stats['avg_processing_time'] = (
                (self._performance_stats['avg_processing_time'] * (self._performance_stats['total_requests'] - 1) + processing_time) / 
                self._performance_stats['total_requests']
            )
            
            return parsed_response

        except Exception as e:
            self.logger.error(f"Error from generate_manim_code: {e}", exc_info=True)
            
            # Update performance stats for errors
            processing_time = time.time() - start_time
            self._performance_stats['avg_processing_time'] = (
                (self._performance_stats['avg_processing_time'] * (self._performance_stats['total_requests'] - 1) + processing_time) / 
                self._performance_stats['total_requests']
            )
            
            return {"error": f"Error generating content: {str(e)}"}

    def _fix_manim_code_syntax(self, code: str) -> str:
        """Ultra-fast comprehensive Manim syntax error fixer."""
        try:
            import re
            from functools import lru_cache
            
            # Validate input
            if not isinstance(code, str):
                self.logger.warning(f"Invalid code input type for syntax fixer: {type(code)}. Returning empty string.")
                return ""
            if not code.strip(): # Check if code is empty or just whitespace
                self.logger.warning("Empty code input for syntax fixer. Returning empty string.")
                return ""
            
            # Performance optimization: Cache regex patterns
            if not hasattr(self, '_regex_cache'):
                self._regex_cache = {
                    'triple_double': re.compile(r'"""([^"]*?)"""'),
                    'triple_single': re.compile(r"'''([^']*?)'''"),
                    'unterminated_text': re.compile(r'Text\s*\(\s*["\']([^"\']*)$', re.MULTILINE),
                    'unterminated_mathtex': re.compile(r'MathTex\s*\(\s*["\']([^"\']*)$', re.MULTILINE),
                    'missing_parens': re.compile(r'(Text|MathTex|Circle|Square|Rectangle|Arrow|VGroup)\s*\([^)]*$', re.MULTILINE),
                    'unbalanced_brackets': re.compile(r'\[[^\]]*$', re.MULTILINE),
                    'missing_colons': re.compile(r'(def\s+\w+\([^)]*\))\s*$', re.MULTILINE),
                    'url_encoded': re.compile(r'%[0-9A-Fa-f]{2}'),
                    'invalid_methods': re.compile(r'\.(arrive|transform)\s*\('),
                    'color_fixes': re.compile(r'\b(TELAN|CYAN)\b'),
                    'incomplete_animations': re.compile(r'self\.play\s*\([^)]*$', re.MULTILINE),
                    'invalid_animations': re.compile(r'\b(FADD_TO|FADE_TO|FADEIN|FADEOUT|TRANSFORM|CREATE|WRITE)\b'),
                    'unicode_escapes': re.compile(r'\\[wu][0-9a-fA-F]{4,}'),
                    'invalid_file_paths': re.compile(r'file_name=["\']path/to/[^"\']*.svg["\']'),
                    'malformed_text': re.compile(r'Text\(["\']\\[wu][0-9a-fA-F]+')
                }
            
            # Step 1: Fix URL-encoded text (performance critical for Japanese/Chinese)
            if '%' in code:
                import urllib.parse
                try:
                    # Attempt to unquote, but handle potential errors if it's not actually URL encoded
                    decoded_code = urllib.parse.unquote(code)
                    # Heuristic: if unquoting significantly changes length and introduces non-ASCII, it was likely URL encoded
                    if len(decoded_code) < len(code) * 0.8 or not decoded_code.isascii():
                         code = decoded_code
                    # else: it might have been a false positive (e.g. % in a comment)
                except Exception as e:
                    self.logger.debug(f"Skipping URL unquote due to error: {e}")
                    pass

            # Step 1.5: Attempt to fix malformed Unicode escape sequences before general replacements
            # Regex to find \uXXXX or \xXX style escapes that might be garbled
            # This is a common issue with LLM outputs for non-Latin scripts
            def fix_unicode_escapes(match):
                escape_seq = match.group(0)
                try:
                    # Try to decode it as a Python string escape
                    return escape_seq.encode('latin-1').decode('unicode_escape')
                except UnicodeDecodeError:
                    # If that fails, it might be a different kind of malformed escape, remove or replace
                    self.logger.warning(f"Could not decode supposed unicode escape: {escape_seq}")
                    return " " # Replace with a space or an empty string

            # Apply this fix cautiously, as it can be aggressive
            # Look for patterns like \u followed by hex, or \x followed by hex
            # Also, the user reported specific patterns like \w...\u... which are not standard
            # For now, let's target common malformed unicode like \uXXXX and \xXX
            code = re.sub(r'\u[0-9a-fA-F]{4}|\x[0-9a-fA-F]{2}', fix_unicode_escapes, code)
            # The specific \w...\u... pattern needs more investigation, might be a double encoding or custom format
            # For now, let's try a simple replacement for the observed garbled Korean text if it persists
            # This is a temporary workaround for the specific garbled text seen in logs
            specific_garbled_patterns = {
                '\w0f93\u53a1': '공이',
                '\we99e\u3001': '최대',
                # Add more as observed
            }
            for garbled, corrected in specific_garbled_patterns.items():
                if garbled in code:
                    self.logger.info(f"Applying specific garbled pattern fix: {garbled} -> {corrected}")
                    code = code.replace(garbled, corrected)

            
            # Step 2: Fix triple quotes (fastest replacement)
            code = self._regex_cache['triple_double'].sub(r"'\1'", code)
            code = self._regex_cache['triple_single'].sub(r"'\1'", code)
            
            # Step 3: Fix invalid Manim methods
            code = self._regex_cache['invalid_methods'].sub(lambda m: 
                '.to_edge(UP)' if 'arrive' in m.group() else '.animate.set_color(YELLOW)', code)
            
            # Step 4: Fix color constants
            code = self._regex_cache['color_fixes'].sub(lambda m: 'TEAL' if m.group() in ['TELAN', 'CYAN'] else m.group(), code)
            
            # Step 4.1: Fix invalid animations early
            animation_matches = self._regex_cache['invalid_animations'].findall(code)
            if animation_matches:
                self._performance_stats['animation_errors_fixed'] += len(animation_matches)
                self._performance_stats['name_errors_prevented'] += len(animation_matches)
            code = self._regex_cache['invalid_animations'].sub(lambda m: {
                'FADD_TO': 'FadeIn', 'FADE_TO': 'FadeIn', 'FADEIN': 'FadeIn',
                'FADEOUT': 'FadeOut', 'TRANSFORM': 'Transform', 'CREATE': 'Create', 'WRITE': 'Write'
            }.get(m.group(), m.group()), code)
            
            # Fix direction constants
            code = re.sub(r'\bLeft\(\)', 'LEFT', code)
            code = re.sub(r'\bRight\(\)', 'RIGHT', code)
            code = re.sub(r'\bUp\(\)', 'UP', code)
            code = re.sub(r'\bDown\(\)', 'DOWN', code)
            
            # Step 4.2: Fix invalid file paths
            file_path_matches = self._regex_cache['invalid_file_paths'].findall(code)
            if file_path_matches:
                self._performance_stats['file_path_errors_fixed'] += len(file_path_matches)
            code = self._regex_cache['invalid_file_paths'].sub('Circle(radius=0.5, color=RED)', code)
            
            # Step 4.3: Fix Unicode escape sequences in Text objects
            unicode_text_matches = self._regex_cache['malformed_text'].findall(code)
            if unicode_text_matches:
                self._performance_stats['unicode_errors_fixed'] += len(unicode_text_matches)
            code = self._regex_cache['malformed_text'].sub(lambda m: m.group().split('\\')[0] + '"可愛い"', code)
            
            # Step 4.4: Clean up remaining general Unicode escapes (those not caught by specific fixers)
            # This should be less aggressive now that we have a targeted fix_unicode_escapes function
            # The previous regex r'\[wu][0-9a-fA-F]{4,}' might be too broad
            # Let's refine it to common problematic patterns or rely on the earlier fix_unicode_escapes
            # For now, we'll keep it but log if it's still removing things aggressively
            # original_length_before_generic_unicode_clean = len(code)
            # code = self._regex_cache['unicode_escapes'].sub('', code)
            # if len(code) < original_length_before_generic_unicode_clean:
            #    self.logger.warning("Generic unicode_escapes.sub removed content. Review if necessary.")
            #    self._performance_stats['unicode_errors_fixed'] += 1 # Simplified metric
            pass # Disabling the generic unicode_escapes.sub for now as fix_unicode_escapes should be more precise.
            
            # Step 5: Line-by-line ultra-fast processing
            if not code:
                return ""
            
            lines = code.split('\n')
            fixed_lines = []
            
            for i, line in enumerate(lines):
                if not line.strip() or line.strip().startswith('#'):
                    fixed_lines.append(line)
                    continue
                
                original_line = line
                
                # Fix unterminated strings (optimized counting)
                if "'" in line or '"' in line:
                    # Count unescaped quotes
                    single_count = line.count("'") - line.count("\\'")
                    double_count = line.count('"') - line.count('\\"')
                    
                    if single_count % 2 == 1 and not line.rstrip().endswith("'"):
                        line = line.rstrip() + "'"
                    elif double_count % 2 == 1 and not line.rstrip().endswith('"'):
                        line = line.rstrip() + '"'
                
                # Fix missing parentheses in common Manim objects
                if any(obj in line for obj in ['Text(', 'MathTex(', 'Circle(', 'VGroup(']):
                    open_parens = line.count('(') - line.count('\\(')
                    close_parens = line.count(')') - line.count('\\)')
                    if open_parens > close_parens:
                        line += ')' * (open_parens - close_parens)
                
                # Fix missing brackets
                if '[' in line:
                    open_brackets = line.count('[') - line.count('\\[')
                    close_brackets = line.count(']') - line.count('\\]')
                    if open_brackets > close_brackets:
                        line += ']' * (open_brackets - close_brackets)
                
                # Fix missing colons after function definitions
                if line.strip().startswith('def ') and not line.rstrip().endswith(':'):
                    if ')' in line and ':' not in line:
                        line = line.rstrip() + ':'
                
                # Fix incomplete self.play() calls
                if 'self.play(' in line and line.count('(') > line.count(')'):
                    missing = line.count('(') - line.count(')')
                    line += ')' * missing
                
                # Fix incomplete animation calls
                if '.animate.' in line and line.count('(') > line.count(')'):
                    missing = line.count('(') - line.count(')')
                    line += ')' * missing
                
                fixed_lines.append(line)
            
            # Step 6: Final comprehensive fixes
            fixed_code = '\n'.join(fixed_lines)
            
            # Fix common Manim-specific errors
            manim_fixes = {
                'text1': 'text_obj',  # Fix undefined variables
                'TELAN': 'TEAL',
                'CYAN': 'BLUE',  # Safer color
                '.arrive(': '.to_edge(UP, ',
                '.transform(': '.animate.transform(',
                'mobject.': 'self.',
                'Text object has no attribute': '# Fixed: Text object error',
                'FADD_TO': 'FadeIn',  # Fix invalid animation name
                'FADE_TO': 'FadeIn',  # Fix invalid animation name
                'FADEIN': 'FadeIn',   # Fix case issues
                'FADEOUT': 'FadeOut', # Fix case issues
                'TRANSFORM': 'Transform', # Fix case issues
                'CREATE': 'Create',   # Fix case issues
                'WRITE': 'Write',     # Fix case issues
                'file_name="path/to/': 'file_name="/tmp/',  # Fix invalid file paths
                'SvgMobject(\n            file_name="path/to/heart.svg"': 'Circle(radius=0.5, color=RED)',  # Replace invalid SVG with simple shape
                'path/to/heart.svg': '/tmp/heart.svg',  # Fix specific invalid path
                'path/to/': '/tmp/',  # Fix generic invalid paths
                '\\w0f93\\u53a1': '君の方が',  # Fix Unicode escape sequences
                '\\we99e\\u3001': '可愛いよ',  # Fix Unicode escape sequences
                'Text(\'\\w': 'Text(\'',  # Fix malformed Unicode in Text
                'Text(\'\\u': 'Text(\'',  # Fix malformed Unicode in Text
            }
            
            for old, new in manim_fixes.items():
                fixed_code = fixed_code.replace(old, new)
            
            # Step 7: Validate and add safety imports
            if 'from manim import *' not in fixed_code:
                fixed_code = 'from manim import *\n' + fixed_code
            
            return fixed_code
            
        except Exception as e:
            self.logger.warning(f"Error in ultra-fast syntax fixer: {e}")
            self._performance_stats['emergency_fallbacks'] += 1
            # Return original code if fixing fails, but ensure it's a string
            if isinstance(code, str) and code.strip():
                return code
            else:
                return self._emergency_fallback_fix(code) if hasattr(self, '_emergency_fallback_fix') else ""
    
    def _pre_validate_and_fix_code(self, code: str) -> str:
        """Pre-validate and fix Manim code before rendering to prevent common errors."""
        try:
            self.logger.info("Starting pre-validation of generated code")
            
            # Step 1: Basic syntax validation
            try:
                compile(code, '<manim>', 'exec')
                self.logger.info("Code passed basic syntax validation")
            except SyntaxError as e:
                self.logger.warning(f"Syntax error detected: {e}")
                code = self._fix_manim_code_syntax(code)
                try:
                    compile(code, '<manim>', 'exec')
                    self.logger.info("Syntax errors fixed successfully")
                except SyntaxError as e2:
                    self.logger.error(f"Could not fix syntax error: {e2}")
                    return None
            
            # Step 2: Check for common Manim patterns and fix them
            original_code = code
            code = self._fix_common_manim_patterns(code)
            
            # Step 2.5: Apply comprehensive parameter validation and fixes
            code = self._validate_and_fix_manim_parameters(code)
            self.logger.info("Applied parameter validation and fixes")
            
            # Step 3: Validate and fix LaTeX expressions
            code = self._validate_and_fix_latex_expressions(code)
            self.logger.info("LaTeX expression validation completed")
            
            # Step 4: Ensure proper imports
            if "from manim import" not in code and "import manim" not in code:
                code = "from manim import *\n" + code
                self.logger.info("Added missing Manim imports")
            
            # Step 5: Validate Scene class structure
            if "class" not in code or "Scene" not in code:
                self.logger.warning("No Scene class found - code may not render properly")
                return None
            
            # Step 6: Check for construct method
            if "def construct(self):" not in code:
                self.logger.warning("No construct method found - code may not render properly")
                return None
            
            # Step 7: Final validation
            try:
                compile(code, '<manim>', 'exec')
                self.logger.info("Pre-validation completed successfully")
                return code
            except Exception as e:
                self.logger.error(f"Final validation failed: {e}")
                return original_code  # Return original if fixes break it
                
        except Exception as e:
            self.logger.error(f"Pre-validation error: {e}")
            return None
    
    def _fix_common_manim_patterns(self, code: str) -> str:
        """Fix common Manim coding patterns that cause errors."""
        import re
        
        # Fix common parameter name typos (CRITICAL for keyword argument errors)
        parameter_fixes = {
            'axic_config': 'axis_config',  # Fix the specific error from terminal
            'axi_config': 'axis_config',
            'axes_config': 'axis_config',
            'stroke_widthB': 'stroke_width',
            'number_lengthB': 'number_length',
            'fill_opacityB': 'fill_opacity',
            'font_sizeB': 'font_size',
            'line_spacingB': 'line_spacing',
            'tex_templateB': 'tex_template',
            'color_mapB': 'color_map',
            'x_rangeB': 'x_range',
            'y_rangeB': 'y_range',
            'z_rangeB': 'z_range',
            'run_timeB': 'run_time',
            'rate_funcB': 'rate_func',
            'lag_ratioB': 'lag_ratio'
        }
        
        for wrong_param, correct_param in parameter_fixes.items():
            code = re.sub(rf'\b{re.escape(wrong_param)}\b', correct_param, code)
        
        # Fix common animation method errors
        code = re.sub(r'\.shift_animate\(', '.animate.shift(', code)
        code = re.sub(r'\.rotate_animate\(', '.animate.rotate(', code)
        code = re.sub(r'\.scale_animate\(', '.animate.scale(', code)
        
        # Fix common color errors
        code = re.sub(r'\bBLUE_A\b', 'BLUE', code)
        code = re.sub(r'\bRED_A\b', 'RED', code)
        code = re.sub(r'\bGREEN_A\b', 'GREEN', code)
        code = re.sub(r'\bTEAL_A\b', 'TEAL', code)
        code = re.sub(r'\bYELLOW_A\b', 'YELLOW', code)
        code = re.sub(r'\bPURPLE_A\b', 'PURPLE', code)
        
        # Fix common direction errors
        code = re.sub(r'\bUPWARD\b', 'UP', code)
        code = re.sub(r'\bDOWNWARD\b', 'DOWN', code)
        code = re.sub(r'\bLEFTWARD\b', 'LEFT', code)
        code = re.sub(r'\bRIGHTWARD\b', 'RIGHT', code)
        
        # Fix common method name errors
        code = re.sub(r'\.add_to_scene\(', '.add(', code)
        code = re.sub(r'\.remove_from_scene\(', '.remove(', code)
        
        # Fix common animation errors
        code = re.sub(r'\bShowCreation\b', 'Create', code)
        code = re.sub(r'\bFadeInFrom\b', 'FadeIn', code)
        code = re.sub(r'\bFadeOutTo\b', 'FadeOut', code)
        code = re.sub(r'\bDrawBorderThenFill\b', 'Create', code)
        code = re.sub(r'\bShowIncreasingSubsets\b', 'Create', code)
        
        # Fix common Manim object parameter errors
        code = re.sub(r'\bcoolor\b', 'color', code)  # Common typo
        code = re.sub(r'\bcolour\b', 'color', code)  # British spelling
        code = re.sub(r'\bopacity\b(?=\s*=)', 'fill_opacity', code)  # Clarify opacity type
        
        # Fix common Axes-specific errors
        code = re.sub(r'\bx_axis_config\b', 'axis_config', code)
        code = re.sub(r'\by_axis_config\b', 'axis_config', code)
        code = re.sub(r'\baxes_labels\b', 'axis_labels', code)
        
        return code
    
    def _validate_and_fix_manim_parameters(self, code: str) -> str:
        """Comprehensive validation and fixing of Manim object parameters."""
        import re
        
        # Define correct parameter mappings for common Manim objects
        manim_object_params = {
            'Axes': {
                'valid_params': ['x_range', 'y_range', 'z_range', 'axis_config', 'x_axis_config', 'y_axis_config', 'tips', 'x_length', 'y_length'],
                'common_typos': {
                    'axic_config': 'axis_config',
                    'axi_config': 'axis_config',
                    'axes_config': 'axis_config',
                    'x_axis_conf': 'x_axis_config',
                    'y_axis_conf': 'y_axis_config'
                }
            },
            'Text': {
                'valid_params': ['color', 'font_size', 'font', 'stroke_width', 'stroke_color', 'fill_opacity'],
                'common_typos': {
                    'coolor': 'color',
                    'colour': 'color',
                    'font_sizeB': 'font_size',
                    'stroke_widthB': 'stroke_width'
                }
            },
            'MathTex': {
                'valid_params': ['color', 'font_size', 'tex_template', 'stroke_width', 'stroke_color', 'tex_environment', 'arg_separator'],
                'common_typos': {
                    'tex_templateB': 'tex_template',
                    'coolor': 'color',
                    'colour': 'color',
                    'font_sizeB': 'font_size',
                    'stroke_widthB': 'stroke_width'
                }
            },
            'Circle': {
                'valid_params': ['radius', 'color', 'stroke_width', 'stroke_color', 'fill_opacity', 'fill_color'],
                'common_typos': {
                    'stroke_widthB': 'stroke_width',
                    'fill_opacityB': 'fill_opacity',
                    'coolor': 'color'
                }
            },
            'Rectangle': {
                'valid_params': ['width', 'height', 'color', 'stroke_width', 'stroke_color', 'fill_opacity', 'fill_color'],
                'common_typos': {
                    'stroke_widthB': 'stroke_width',
                    'fill_opacityB': 'fill_opacity'
                }
            }
        }
        
        # Apply fixes for each object type
        for obj_name, params in manim_object_params.items():
            # Find all instances of this object in the code
            pattern = rf'{obj_name}\s*\([^)]*\)'
            matches = re.finditer(pattern, code, re.DOTALL)
            
            for match in matches:
                original_call = match.group(0)
                fixed_call = original_call
                
                # Fix common typos in parameters
                for typo, correct in params['common_typos'].items():
                    fixed_call = re.sub(rf'\b{re.escape(typo)}\b', correct, fixed_call)
                
                # Replace the original call with the fixed version
                if fixed_call != original_call:
                    code = code.replace(original_call, fixed_call)
                    self.logger.info(f"Fixed parameter typos in {obj_name} call")
        
        # Global parameter fixes for animation methods
        animation_param_fixes = {
            'run_timeB': 'run_time',
            'rate_funcB': 'rate_func',
            'lag_ratioB': 'lag_ratio'
        }
        
        for typo, correct in animation_param_fixes.items():
            if typo in code:
                code = re.sub(rf'\b{re.escape(typo)}\b', correct, code)
                self.logger.info(f"Fixed animation parameter: {typo} -> {correct}")
        
        return code

    def _validate_and_fix_latex_expressions(self, code: str) -> str:
        """Comprehensive LaTeX expression validation and fixing for MathTex objects."""
        import re
        
        # Find all MathTex expressions
        mathtex_pattern = r'MathTex\s*\(\s*([rf]?["\'])([^"\']*)\1([^)]*)\)'
        matches = list(re.finditer(mathtex_pattern, code, re.DOTALL))
        
        for match in reversed(matches):  # Process in reverse to maintain positions
            full_match = match.group(0)
            quote_type = match.group(1)
            latex_content = match.group(2)
            remaining_params = match.group(3)
            
            # Fix common LaTeX syntax errors
            fixed_latex = self._fix_latex_syntax(latex_content)
            
            # Ensure proper raw string usage for LaTeX
            if not quote_type.startswith('r'):
                quote_type = 'r' + quote_type
            
            # Reconstruct the MathTex call
            fixed_call = f'MathTex({quote_type}{fixed_latex}{quote_type[1:]}{remaining_params})'
            
            # Replace in code
            code = code[:match.start()] + fixed_call + code[match.end():]
            
        return code
    
    def _fix_latex_syntax(self, latex_content: str) -> str:
        """Fix common LaTeX syntax errors in mathematical expressions."""
        import re
        
        # Fix unmatched braces
        latex_content = self._balance_braces(latex_content)
        
        # Fix common LaTeX command errors
        latex_fixes = {
            # Fraction fixes
            r'\\frac\{([^}]*)\}\{([^}]*)\}83': r'\\frac{\1}{\2}',  # Fix 'frac83' issue
            r'frac83': r'\\frac{8}{3}',  # Direct frac83 fix
            r'\\frac([^{])': r'\\frac{\1}',  # Missing opening brace
            
            # Integral fixes
            r'\\int\s+([^\\\s]+)\s+dx': r'\\int \1 \\, dx',  # Add proper spacing
            r'\\int([^\\\s])': r'\\int \1',  # Add space after integral
            
            # Common symbol fixes
            r'\\infty': r'\\infty',  # Ensure proper infinity
            r'\\pi': r'\\pi',  # Ensure proper pi
            r'\\theta': r'\\theta',  # Ensure proper theta
            
            # Superscript/subscript fixes
            r'\^([^{])': r'^{\1}',  # Fix unbraced superscripts
            r'_([^{])': r'_{\1}',  # Fix unbraced subscripts
            
            # Common function fixes
            r'\\sin\s*\(': r'\\sin(',
            r'\\cos\s*\(': r'\\cos(',
            r'\\tan\s*\(': r'\\tan(',
            r'\\log\s*\(': r'\\log(',
            r'\\ln\s*\(': r'\\ln(',
            
            # Matrix and alignment fixes
            r'\\begin\{matrix\}': r'\\begin{pmatrix}',  # Use parentheses matrix
            r'\\end\{matrix\}': r'\\end{pmatrix}',
            
            # Remove problematic characters
            r'[^\x00-\x7F]+': '',  # Remove non-ASCII characters
        }
        
        for pattern, replacement in latex_fixes.items():
            latex_content = re.sub(pattern, replacement, latex_content)
        
        # Ensure proper escaping for common symbols
        if not latex_content.startswith('\\'):
            # Add common LaTeX escaping for mathematical symbols
            symbol_escapes = {
                '%': '\\%',
                '$': '\\$',
                '&': '\\&',
                '#': '\\#'
            }
            for symbol, escaped in symbol_escapes.items():
                if symbol in latex_content and escaped not in latex_content:
                    latex_content = latex_content.replace(symbol, escaped)
        
        return latex_content
    
    def _balance_braces(self, text: str) -> str:
        """Balance unmatched braces in LaTeX expressions."""
        open_count = text.count('{')
        close_count = text.count('}')
        
        if open_count > close_count:
            text += '}' * (open_count - close_count)
        elif close_count > open_count:
            text = '{' * (close_count - open_count) + text
            
        return text

    def _fix_code_with_llm_error_context(self, code: str, error_message: str) -> str:
        """Enhanced LLM-based code fixing with comprehensive error handling."""
        try:
            # Enhanced system prompt with more specific error patterns
            system_prompt = (
                "You are an expert Manim Python code debugger. Fix the provided code based on the exact error message.\n"
                "CRITICAL RULES:\n"
                "1. Respond ONLY with the complete corrected Python code\n"
                "2. NO explanations, NO markdown blocks, NO JSON, NO comments about changes\n"
                "3. Ensure ALL syntax is valid Python\n"
                "4. Fix ALL instances of the error pattern, not just the first one\n\n"
                "COMMON MANIM ERROR PATTERNS TO FIX:\n"
                "- SyntaxError: unmatched ')' → Check all parentheses are balanced\n"
                "- SyntaxError: invalid syntax → Fix typos like 'elf' → 'self', 'constructchanges' → 'construct'\n"
                "- NameError: name 'X' is not defined → Add proper imports or fix variable names\n"
                "- AttributeError: 'X' object has no attribute 'Y' → Fix method/attribute names\n"
                "- ImportError/ModuleNotFoundError → Use 'from manim import *'\n"
                "- TypeError: 'X' object is not callable → Fix function call syntax\n"
                "- IndentationError → Fix all indentation to use 4 spaces\n\n"
                "SPECIFIC FIXES:\n"
                "- 'elf.' → 'self.'\n"
                "- 'constructchanges(' → 'construct('\n"
                "- 'UnwriteAnd(' → 'Write('\n"
                "- 'FADD_TO' → 'FadeIn'\n"
                "- 'axi_config' → 'axis_config'\n"
                "- 'stroke_widthB' → 'stroke_width'\n"
                "- 'number_lengthB' → 'number_length'\n"
                "- Missing imports → Add 'from manim import *' at top\n"
                "- Unmatched quotes/parentheses → Balance all delimiters\n\n"
                "Return the complete corrected code that will run without errors."
            )
            
            # Enhanced user prompt with error context
            user_prompt = (
                f"EXACT ERROR MESSAGE:\n{error_message}\n\n"
                f"BROKEN CODE TO FIX:\n{code}\n\n"
                "TASK: Fix ALL syntax errors and return the complete corrected code that will execute successfully."
            )
            
            # Try multiple models for better success rate
            models_to_try = [
                "deepseek/deepseek-r1-0528:free",
                "meta-llama/llama-3.1-8b-instruct:free",
                "microsoft/phi-3-mini-128k-instruct:free"
            ]
            
            for model in models_to_try:
                try:
                    payload = {
                        "model": model,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt}
                        ],
                        "max_tokens": 80000,
                        "temperature": 0.0  # Use 0 for deterministic fixes
                    }
                    
                    response = self.make_openrouter_request(payload)
                    
                    if response and response.status_code == 200:
                        response_data = response.json()
                        if 'choices' in response_data and len(response_data['choices']) > 0:
                            fixed_code = response_data['choices'][0]['message']['content'].strip()
                            
                            # Clean up the response more thoroughly
                            fixed_code = self._clean_llm_code_response(fixed_code)
                            
                            # Validate the fixed code
                            if self._validate_python_syntax(fixed_code):
                                self.logger.info(f"LLM error fixing successful with model: {model}")
                                return fixed_code
                            else:
                                self.logger.warning(f"Fixed code from {model} still has syntax errors")
                                continue
                    
                except Exception as model_error:
                    self.logger.warning(f"Error with model {model}: {model_error}")
                    continue
            
            # If all models fail, try emergency pattern-based fixes
            self.logger.info("All LLM models failed, trying pattern-based emergency fixes")
            return self._emergency_pattern_fix(code, error_message)
            
        except Exception as e:
            self.logger.error(f"Error in LLM-based code fixing: {e}")
            return self._emergency_pattern_fix(code, error_message)
    
    def _clean_llm_code_response(self, response: str) -> str:
        """Clean LLM response to extract only the Python code."""
        import re
        
        # Remove markdown code blocks
        if '```' in response:
            # Extract content between code blocks
            pattern = r'```(?:python)?\s*\n?(.*?)\n?```'
            matches = re.findall(pattern, response, re.DOTALL)
            if matches:
                response = matches[0].strip()
        
        # Remove any leading/trailing explanatory text
        lines = response.split('\n')
        start_idx = 0
        end_idx = len(lines)
        
        # Find first line that looks like Python code
        for i, line in enumerate(lines):
            if (line.strip().startswith('from ') or 
                line.strip().startswith('import ') or 
                line.strip().startswith('class ') or
                line.strip().startswith('def ')):
                start_idx = i
                break
        
        # Find last line that looks like Python code
        for i in range(len(lines) - 1, -1, -1):
            line = lines[i].strip()
            if (line and not line.startswith('#') and 
                not line.lower().startswith('note:') and
                not line.lower().startswith('explanation:')):
                end_idx = i + 1
                break
        
        return '\n'.join(lines[start_idx:end_idx])
    
    def _validate_python_syntax(self, code: str) -> bool:
        """Validate if the code has correct Python syntax."""
        try:
            import ast
            ast.parse(code)
            return True
        except SyntaxError:
            return False
        except Exception:
            return False
    
    def _emergency_pattern_fix(self, code: str, error_message: str) -> str:
        """Emergency pattern-based fixes for common Manim errors."""
        try:
            fixed_code = code
            
            # Pattern-based fixes for common errors
            error_patterns = {
                # Syntax errors
                r'\belf\.': 'self.',
                r'constructchanges\s*\(': 'construct(',
                r'UnwriteAnd\s*\(': 'Write(',
                r'FADD_TO': 'FadeIn',
                r'axi_config': 'axis_config',
                r'stroke_widthB': 'stroke_width',
                r'number_lengthB': 'number_length',
                
                # Import fixes
                r'from manim\.scenes generator import': 'from manim import *',
                
                # Common typos
                r'\bWrite\(\)': 'Write(Text("Sample"))',
                r'\bFadeIn\(\)': 'FadeIn(Circle())',
            }
            
            import re
            for pattern, replacement in error_patterns.items():
                fixed_code = re.sub(pattern, replacement, fixed_code)
            
            # Fix unmatched parentheses (basic approach)
            if 'unmatched' in error_message.lower() and ')' in error_message:
                lines = fixed_code.split('\n')
                for i, line in enumerate(lines):
                    # Count parentheses
                    open_count = line.count('(')
                    close_count = line.count(')')
                    if close_count > open_count:
                        # Remove extra closing parentheses
                        diff = close_count - open_count
                        lines[i] = line.replace(')', '', diff)
                fixed_code = '\n'.join(lines)
            
            # Ensure proper imports
            if 'from manim import *' not in fixed_code:
                fixed_code = 'from manim import *\n\n' + fixed_code
            
            return fixed_code
            
        except Exception as e:
            self.logger.error(f"Emergency pattern fix failed: {e}")
            return self._generate_fallback_manim_code('en', 'Error Recovery')
    
    def _emergency_fallback_fix(self, code: str) -> str:
        """Emergency fallback for extreme syntax errors."""
        try:
            # Ultra-simple fixes for catastrophic errors
            lines = code.split('\n')
            safe_lines = []
            
            for line in lines:
                if not line.strip():
                    safe_lines.append(line)
                    continue
                
                # Remove obviously broken lines
                if line.count('(') - line.count(')') > 3:  # Too many unmatched parens
                    continue
                if line.count('"') % 2 == 1 and line.count("'") % 2 == 1:  # Both quote types unmatched
                    continue
                
                # Fix critical errors that cause NameError
                if 'FADD_TO' in line:
                    line = line.replace('FADD_TO', 'FadeIn')
                if 'path/to/' in line and '.svg' in line:
                    line = '        # Replaced invalid SVG with simple shape\n        circle = Circle(radius=0.5, color=RED)'
                if '\\w0f93' in line or '\\u53a1' in line:
                    line = line.replace('\\w0f93\\u53a1', '君の方が')
                if '\\we99e' in line or '\\u3001' in line:
                    line = line.replace('\\we99e\\u3001', '可愛いよ')
                
                # Remove lines with undefined variables that commonly cause errors
                if any(undefined in line for undefined in ['FADD_TO', 'FADE_TO', 'undefined_var']):
                    continue
                    
                safe_lines.append(line)
            
            result = '\n'.join(safe_lines)
            
            # Ensure basic Manim structure
            if 'from manim import *' not in result:
                result = 'from manim import *\n' + result
            
            return result
        except:
            return 'from manim import *\n\nclass GeneratedScene(Scene):\n    def construct(self):\n        text = Text("Error in code generation", color=WHITE)\n        self.play(Write(text))\n        self.wait(2)'
    
    def _start_monitoring(self):
        """Start performance monitoring thread."""
        def monitor():
            while True:
                try:
                    # Memory management
                    memory_usage = psutil.virtual_memory().percent / 100
                    if memory_usage > self._memory_threshold:
                        self._cleanup_caches()
                        gc.collect()
                    
                    # Cache size management
                    if len(self._cache) > self.cache_size:
                        # Remove oldest entries
                        keys_to_remove = list(self._cache.keys())[:-self.cache_size//2]
                        for key in keys_to_remove:
                            del self._cache[key]
                    
                    time.sleep(30)  # Check every 30 seconds
                except Exception as e:
                    self.logger.error(f"Monitoring error: {e}")
                    time.sleep(60)
        
        monitor_thread = threading.Thread(target=monitor, daemon=True)
        monitor_thread.start()
    
    def _cleanup_caches(self):
        """Clean up caches to free memory."""
        self._decode_cache.clear()
        self._template_cache.clear()
        if len(self._video_cache) > 50:
            # Keep only recent entries
            items = list(self._video_cache.items())
            self._video_cache = dict(items[-25:])
    
    def process_batch(self, requests_batch):
        """Process multiple requests in parallel for maximum speed."""
        futures = []
        results = []
        
        with ThreadPoolExecutor(max_workers=4) as executor:
            for req in requests_batch:
                future = executor.submit(
                    self.generate_manim_code,
                    req.get('prompt', ''),
                    req.get('language', 'en'),
                    req.get('video_mode', True),
                    req.get('flashcard_mode', False),
                    req.get('practice_exam_mode', False),
                    req.get('web_search_mode', False),
                    req.get('image_data'),
                    req.get('image_filename'),
                    req.get('web_search_results')
                )
                futures.append(future)
            
            for future in as_completed(futures):
                try:
                    result = future.result(timeout=30)
                    results.append(result)
                except Exception as e:
                    results.append({"error": f"Batch processing error: {str(e)}"})
        
        return results
    
    def get_performance_stats(self):
        """Get current performance statistics."""
        return self._performance_stats.copy()
    
    def _attempt_direct_decode(self, raw_code: str, language: str, response: dict) -> str:
        """Attempt direct base64 decode without fixes."""
        manim_code = base64.b64decode(raw_code).decode('utf-8')
        return manim_code
    
    def _attempt_fixed_decode(self, raw_code: str, language: str, response: dict) -> str:
        """Attempt decode with syntax fixes."""
        manim_code = base64.b64decode(raw_code).decode('utf-8')
        return self._fix_manim_code_syntax(manim_code)
    
    def _attempt_emergency_decode(self, raw_code: str, language: str, response: dict) -> str:
        """Emergency decode with aggressive fixes."""
        try:
            # Try different encodings
            for encoding in ['utf-8', 'latin-1', 'ascii']:
                try:
                    manim_code = base64.b64decode(raw_code).decode(encoding)
                    return self._emergency_fallback_fix(manim_code)
                except:
                    continue
        except:
            pass
        return None
    
    def _attempt_fallback_generation(self, raw_code: str, language: str, response: dict) -> str:
        """Generate fallback code as last resort."""
        title = 'Animation'
        if response and isinstance(response, dict):
            title = response.get('title', 'Animation')
        return self._generate_fallback_manim_code(language, title)
    
    def _generate_fallback_manim_code(self, language: str, title: str) -> str:
        """Generate ultra-fast fallback Manim animation with performance optimizations."""
        # Performance: Use cached language text
        if not hasattr(self, '_lang_cache'):
            self._lang_cache = {
                'en': 'Educational Animation',
                'es': 'Animación Educativa', 
                'fr': 'Animation Éducative',
                'de': 'Bildungsanimation',
                'it': 'Animazione Educativa',
                'pt': 'Animação Educacional',
                'ru': 'Образовательная Анимация',
                'ja': '教育アニメーション',
                'ko': '교육 애니메이션',
                'zh': '教育动画',
                'ar': 'رسوم متحركة تعليمية',
                'hi': 'शैक्षिक एनीमेशन',
                'th': 'แอนิเมชันการศึกษา'
            }
        
        display_text = self._lang_cache.get(language, 'Educational Animation')
        
        # Ultra-optimized fallback code template
        fallback_code = f'''from manim import *

class GeneratedScene(Scene):
    def construct(self):
        # Safe, guaranteed-to-work Manim code
        title = Text("{title[:50]}", font_size=36, color=BLUE)
        subtitle = Text("{display_text}", font_size=24, color=WHITE)
        
        title.to_edge(UP)
        subtitle.next_to(title, DOWN, buff=0.5)
        
        # Simple, fast animations
        self.play(Write(title), run_time=1)
        self.play(FadeIn(subtitle), run_time=1)
        self.wait(1)
        
        # Basic shape animation
        shape = Circle(radius=1.5, color=GREEN)
        self.play(Create(shape), run_time=1)
        self.play(shape.animate.set_color(YELLOW), run_time=0.5)
        self.wait(0.5)
'''
        return fallback_code
    
    def _clean_json_response(self, response_text: str) -> str:
        """Clean and validate JSON response from LLM."""
        try:
            import re
            
            # Remove any markdown code blocks
            response_text = re.sub(r'```json\s*', '', response_text)
            response_text = re.sub(r'```\s*$', '', response_text)
            
            # Remove any leading/trailing whitespace
            response_text = response_text.strip()
            
            # Fix common JSON issues
            # Remove trailing commas before closing braces/brackets
            response_text = re.sub(r',\s*}', '}', response_text)
            response_text = re.sub(r',\s*]', ']', response_text)
            
            # Fix unescaped quotes in strings
            # This is a simple fix - more complex cases might need better handling
            lines = response_text.split('\n')
            fixed_lines = []
            
            for line in lines:
                # Skip lines that are not part of string values
                if ':' in line and '"' in line:
                    # Find the value part after the colon
                    parts = line.split(':', 1)
                    if len(parts) == 2:
                        key_part = parts[0]
                        value_part = parts[1].strip()
                        
                        # If value starts and ends with quotes, fix internal quotes
                        if value_part.startswith('"') and value_part.endswith('"'):
                            # Extract the content between quotes
                            content = value_part[1:-1]
                            # Escape any unescaped quotes
                            content = content.replace('\\"', '__ESCAPED_QUOTE__')
                            content = content.replace('"', '\\"')
                            content = content.replace('__ESCAPED_QUOTE__', '\\"')
                            value_part = f'"{content}"'
                            line = f'{key_part}: {value_part}'
                
                fixed_lines.append(line)
            
            response_text = '\n'.join(fixed_lines)
            
            return response_text
            
        except Exception as e:
            self.logger.warning(f"Error cleaning JSON response: {e}")
            return response_text
    
    def _generate_fallback_response(self, language: str, prompt: str, mode: str) -> dict:
        """Generate a fallback response when LLM fails."""
        try:
            if mode == 'video':
                # Generate simple fallback video response
                fallback_code = self._generate_fallback_manim_code(language, "Educational Content")
                
                # Language-specific scripts with better content
                lang_scripts = {
                    'en': f"Welcome to this educational animation about {prompt}. Let's explore this topic together through visual learning.",
                    'es': f"Bienvenido a esta animación educativa sobre {prompt}. Exploremos este tema juntos a través del aprendizaje visual.",
                    'fr': f"Bienvenue dans cette animation éducative sur {prompt}. Explorons ce sujet ensemble grâce à l'apprentissage visuel.",
                    'de': f"Willkommen zu dieser Bildungsanimation über {prompt}. Lassen Sie uns dieses Thema gemeinsam durch visuelles Lernen erkunden.",
                    'it': f"Benvenuto in questa animazione educativa su {prompt}. Esploriamo questo argomento insieme attraverso l'apprendimento visivo.",
                    'pt': f"Bem-vindo a esta animação educacional sobre {prompt}. Vamos explorar este tópico juntos através da aprendizagem visual.",
                    'ru': f"Добро пожаловать в эту образовательную анимацию о {prompt}. Давайте изучим эту тему вместе через визуальное обучение.",
                    'ja': f"{prompt}についてのこの教育アニメーションへようこそ。視覚的学習を通じて一緒にこのトピックを探求しましょう。",
                    'ko': f"{prompt}에 대한 이 교육 애니메이션에 오신 것을 환영합니다. 시각적 학습을 통해 함께 이 주제를 탐구해 봅시다.",
                    'zh': f"欢迎观看关于{prompt}的教育动画。让我们通过视觉学习一起探索这个主题。"
                }
                
                script = lang_scripts.get(language, f"Welcome to this educational animation about {prompt}. Let's explore this topic together through visual learning.")
                
                # Generate a more descriptive title based on the prompt
                title_words = prompt.split()[:3]  # Take first 3 words
                title = ' '.join(title_words).title() if title_words else 'Educational Animation'
                
                return {
                    'manim_code': fallback_code,
                    'script': script,
                    'title': title,
                    'duration': 30
                }
            elif mode == 'flashcard':
                # Generate simple flashcard fallback
                return {
                    'flashcards': [
                        {
                            'front': f"Topic: {prompt}",
                            'back': "This is a fallback flashcard. The original content could not be generated."
                        }
                    ],
                    'title': f"Flashcards: {prompt[:50]}..."
                }
            elif mode == 'practice_exam':
                # Generate simple practice exam fallback
                return {
                    'questions': [
                        {
                            'question': f"What do you know about {prompt}?",
                            'options': ["Option A", "Option B", "Option C", "Option D"],
                            'correct_answer': 0,
                            'explanation': "This is a fallback question."
                        }
                    ],
                    'title': f"Practice Exam: {prompt[:50]}..."
                }
            else:
                # General response fallback
                return {
                    'response': f"I apologize, but I encountered an issue generating content about {prompt}. Please try rephrasing your question or try again later.",
                    'title': f"Response: {prompt[:50]}..."
                }
            
        except Exception as e:
            self.logger.error(f"Error generating fallback response: {e}")
            # Ultimate fallback
            return {
                'response': "I apologize, but I'm experiencing technical difficulties. Please try again later.",
                'title': "Technical Error"
            }

    def render_video_from_code(self, code: str, scene_name: str = "GeneratedScene") -> str | dict:
        """Enhanced Manim rendering with robust multi-stage error correction."""
        try:
            # Check video cache
            video_cache_key = f"{hash(code + scene_name)}"
            if video_cache_key in self._video_cache:
                return self._video_cache[video_cache_key]

            # Create Manim file
            filepath = os.path.join(self.temp_dir, "generated_scene.py")
            
            # Multi-stage error correction approach
            max_attempts = 2  # Reduced from 4 to 2 for better performance
            current_code = code
            
            # Pre-validate and fix code before first attempt
            self.logger.info("Pre-validating generated code for common issues...")
            current_code = self._fix_manim_code_syntax(current_code)
            
            for attempt in range(max_attempts):
                self.logger.info(f"Render attempt {attempt + 1}/{max_attempts}")
                
                # Write current code to file
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write(current_code)

                # Run Manim command with optimized flags
                cmd = ["manim", "-ql", "--disable_caching", "--flush_cache", filepath, scene_name]
                self.logger.info(f"Running Manim command: {' '.join(cmd)}")
                
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=45,  # Reduced timeout from 60 to 45 seconds
                    cwd=self.temp_dir
                )

                # Log minimal output for performance
                if result.returncode == 0:
                    self.logger.info(f"Render successful on attempt {attempt + 1}")
                    break
                else:
                    self.logger.warning(f"Render failed on attempt {attempt + 1}: {result.stderr[:200]}...")  # Truncated error logging
                
                # Error handling with single strategy
                if attempt < max_attempts - 1:  # Don't fix on last attempt
                    self.logger.info("Attempting LLM-based error correction...")
                    fixed_code = self._fix_code_with_llm_error_context(current_code, result.stderr)
                    if fixed_code and fixed_code != current_code:
                        current_code = fixed_code
                        continue
                    else:
                        # If LLM fix fails, try emergency pattern fix
                        self.logger.info("LLM fix failed, trying pattern-based fix...")
                        fixed_code = self._emergency_pattern_fix(current_code, result.stderr)
                        if fixed_code and fixed_code != current_code:
                            current_code = fixed_code
                            continue
                
                # If we reach here on the last attempt, return error
                if attempt == max_attempts - 1:
                    error_msg = (
                        f"Manim rendering failed after {max_attempts} attempts.\n"
                        f"Error: {result.stderr[:300]}...\n\n"  # Truncated error message
                        "Common causes:\n"
                        "1. Syntax errors in generated code\n"
                        "2. Missing system dependencies\n"
                        "3. Unsupported Manim features or version conflicts\n\n"
                        "Please check your Manim installation and system dependencies."
                    )
                    self.logger.error(error_msg)
                    return {"error": error_msg}

            # Find generated video after successful render
            media_dir = os.path.join(self.temp_dir, "media", "videos")
            self.logger.info(f"Looking for video in: {media_dir}")
            
            if not os.path.exists(media_dir):
                self.logger.error(f"Media directory not found: {media_dir}")
                return {"error": "Media directory not found after successful render"}

            # Search for video file
            for root, _, files in os.walk(media_dir):
                for file in files:
                    if file.endswith('.mp4'):
                        video_path = os.path.join(root, file)
                        self.logger.info(f"Found video file: {video_path}")
                        self._video_cache[video_cache_key] = video_path
                        return video_path

            self.logger.error("No video file found despite successful render")
            return {"error": "No video file generated despite successful render"}

        except subprocess.TimeoutExpired:
            self.logger.error("Manim rendering timed out")
            return {"error": "Manim rendering timed out after 60 seconds"}
        except Exception as e:
            self.logger.error(f"Unexpected error in video rendering: {str(e)}", exc_info=True)
            return {"error": f"Unexpected error in video rendering: {str(e)}"}

    def __del__(self):
        """Clean up temporary directory."""
        if os.path.exists(self.temp_dir):
            try:
                shutil.rmtree(self.temp_dir)
            except Exception as e:
                self.logger.error(f"Error cleaning up temp directory: {e}")

    def generate_audio(self, script: str, language: str = 'en') -> str:
        """Generate audio narration from script using gTTS."""
        try:
            from gtts import gTTS
            
            # Map language codes to gTTS supported languages
            lang_map = {
                'en': 'en', 'es': 'es', 'fr': 'fr', 'de': 'de',
                'it': 'it', 'pt': 'pt', 'ru': 'ru', 'ja': 'ja',
                'ko': 'ko', 'zh': 'zh', 'ar': 'ar', 'hi': 'hi'
            }
            
            gtts_lang = lang_map.get(language, 'en')
            self.logger.info(f"Generating audio for language: {language} -> gTTS lang: {gtts_lang}")
            
            audio_path = os.path.join(self.temp_dir, "narration.mp3")
            tts = gTTS(text=script, lang=gtts_lang)
            tts.save(audio_path)
            self.logger.info(f"Audio narration saved to {audio_path}")
            return audio_path
        except Exception as e:
            self.logger.error(f"Error generating audio: {e}")
            return None

    def generate_captions(self, script: str, language: str = 'en') -> list:
        """Generate simple captions by splitting the script into sentences."""
        import re
        sentences = re.split(r'(?<=[.!?]) +', script)
        captions = [{"text": s.strip()} for s in sentences if s.strip()]
        self.logger.info(f"Generated {len(captions)} captions")
        return captions

    def generate_srt_from_script(self, script: str) -> str:
        """Generate a simple SRT file from the script, one caption per sentence."""
        import re
        import datetime
        sentences = re.split(r'(?<=[.!?]) +', script)
        srt_path = os.path.join(self.temp_dir, "narration.srt")
        with open(srt_path, 'w', encoding='utf-8') as f:
            for i, sentence in enumerate(sentences):
                if not sentence.strip():
                    continue
                start = datetime.timedelta(seconds=i * 2)
                end = datetime.timedelta(seconds=(i + 1) * 2)
                f.write(f"{i+1}\n{str(start)[:-3].zfill(8).replace('.',',')} --> {str(end)[:-3].zfill(8).replace('.',',')}\n{sentence.strip()}\n\n")
        self.logger.info(f"SRT file generated at {srt_path}")
        return srt_path

    def merge_video_audio(self, video_path: str, audio_path: str) -> str | None:
        """Merge video and audio using ffmpeg."""
        try:
            import subprocess
            import os
            # Save to final_video.mp4 in temp_dir instead of appending _with_audio
            output_path = os.path.join(self.temp_dir, "final_video.mp4")
            cmd = [
                'ffmpeg', '-y',
                '-i', video_path,
                '-i', audio_path,
                '-c:v', 'copy',
                '-c:a', 'aac',
                '-strict', 'experimental',
                output_path
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            if result.returncode == 0 and os.path.exists(output_path):
                self.logger.info(f"Merged video and audio to {output_path}")
                return output_path
            else:
                self.logger.error(f"FFmpeg merge failed: {result.stderr}")
                return None
        except Exception as e:
            self.logger.error(f"Video merging failed: {e}")
            return None

    def cleanup(self):
        """Clean up temporary directory."""
        if os.path.exists(self.temp_dir):
            try:
                shutil.rmtree(self.temp_dir)
            except Exception as e:
                self.logger.error(f"Error cleaning up temp directory: {e}")

# Initialize video generator
video_generator = VideoGenerator(logger, make_openrouter_request)

# Celery task for async video generation
@celery.task(bind=True, name='generate_video_async')
def generate_video_async(self, prompt, language='en', video_mode=True, flashcard_mode=False, practice_exam_mode=False, web_search_mode=False, image_data=None, image_filename=None, web_search_results=None):
    """Simple async video generation task."""
    try:
        # Generate content
        result = video_generator.generate_manim_code(
            prompt=prompt, language=language, video_mode=video_mode,
            flashcard_mode=flashcard_mode, practice_exam_mode=practice_exam_mode,
            web_search_mode=web_search_mode, image_data=image_data, 
            image_filename=image_filename, web_search_results=web_search_results
        )
        if 'error' in result:
            return {'error': result['error'], 'status': 'FAILURE'}
        
        # Render video
        if video_mode:
            video_path = video_generator.render_video_from_code(result['manim_code'])
            if isinstance(video_path, dict) and 'error' in video_path:
                return {'error': video_path['error'], 'status': 'FAILURE'}
            
            audio_path = video_generator.generate_audio(result['script'], language)
            if not audio_path:
                return {'error': 'Audio generation failed', 'status': 'FAILURE'}

            srt_path = video_generator.generate_srt_from_script(result['script'])
            if not srt_path:
                return {'error': 'SRT generation failed', 'status': 'FAILURE'}

            final_video_path = video_generator.merge_video_audio(video_path, audio_path)
            if not final_video_path:
                return {'error': 'Video and audio merge failed', 'status': 'FAILURE'}

            captions = video_generator.generate_captions(result['script'], language)

            return {
                'status': 'SUCCESS',
                'video_path': final_video_path, # Return the final merged video path
                'script': result['script'],
                'manim_code': result['manim_code'],
                'title': result['title'],
                'duration': result['duration'],
                'captions': captions,
                'video_mode': True
            }
        elif flashcard_mode:
            return {
                'status': 'SUCCESS',
                'flashcards': result.get('flashcards', []),
                'title': result.get('title', 'Flashcard Set'),
                'total_cards': result.get('total_cards', len(result['flashcards'])),
                'flashcard_mode': True
            }
        elif practice_exam_mode:
            return {
                'status': 'SUCCESS',
                'questions': result.get('questions', []),
                'exam_title': result.get('exam_title', 'Practice Exam'),
                'total_questions': result.get('total_questions', 0),
                'passing_score_percentage': result.get('passing_score_percentage', 70),
                'practice_exam_mode': True
            }
        else: # Text-only mode
            return {
                'status': 'SUCCESS',
                'text_response': result.get('text_response', 'No response generated.'),
                'title': result.get('title', prompt),
                'text_mode': True
            }
        
    except Exception as e:
        logger.error(f"Async video generation failed: {e}", exc_info=True)
        return {'error': str(e), 'status': 'FAILURE'}

@celery.task(name='cleanup_temp_files')
def cleanup_temp_files_async():
    """Asynchronous cleanup of temporary files."""
    try:
        temp_base = tempfile.gettempdir()
        cleanup_old_files(temp_base)
        return {'status': 'SUCCESS', 'message': 'Cleanup completed'}
    except Exception as e:
        logger.error(f"Async cleanup failed: {e}", exc_info=True)
        return {'status': 'FAILURE', 'error': str(e)}

# ---------------------------------------------------------------------------
# Flask routes
# ---------------------------------------------------------------------------
@app.route('/')
def index():
    return render_template('index.html', languages=SUPPORTED_LANGUAGES)


@app.route('/api/voice', methods=['POST'])
@limiter.limit("30 per minute") # Rate limit for voice chat
def voice_chat():
    start_time = time.time()
    operation_type = 'voice_chat'
    
    try:
        data = request.json or {}
        message = data.get('message', '').strip()
        language = data.get('language', 'en')
        
        if not message:
            return jsonify({'error': 'Message is required'}), 400
        
        # Check if the message requires web search
        search_keywords = ['search for', 'look up', 'find information about', 'what is happening with', 
                          'latest news about', 'current information on', 'recent updates on',
                          'tell me about recent', 'what\'s new with', 'search the web for']
        
        needs_search = any(keyword in message.lower() for keyword in search_keywords)
        
        # Update operation type if web search is needed
        if needs_search:
            operation_type = 'chat_with_search'
        
        web_search_results = ""
        if needs_search:
            try:
                # Perform web search
                search_response = requests.get(
                    "https://api.duckduckgo.com/",
                    params={
                        'q': message,
                        'format': 'json',
                        'no_html': '1',
                        'skip_disambig': '1'
                    },
                    timeout=10
                )
                
                if search_response.status_code == 200:
                    search_data = search_response.json()
                    if search_data.get('AbstractText'):
                        web_search_results = f"\n\nWeb search results: {search_data['AbstractText']}"
                    elif search_data.get('RelatedTopics'):
                        # Get first few related topics
                        topics = search_data['RelatedTopics'][:3]
                        results = []
                        for topic in topics:
                            if isinstance(topic, dict) and 'Text' in topic:
                                results.append(topic['Text'])
                        if results:
                            web_search_results = f"\n\nWeb search results: {' '.join(results)}"
                            
            except Exception as search_error:
                logger.warning(f"Web search failed: {str(search_error)}")
                web_search_results = "\n\n(Note: Web search was attempted but failed)"
        
        # Direct LLM call for voice assistant - bypassing video generation system
        try:
            system_content = f"You are TutorGPT. Provide focused, concise responses in {language}. STAY ON TOPIC. Answer directly without unnecessary details. Keep under 150 words for voice interaction."
            
            if web_search_results:
                system_content += " Use the provided web search results to enhance your response with current information."
            
            payload = {
                "model": "deepseek/deepseek-r1-0528:free",
                "messages": [
                    {
                        "role": "system",
                        "content": system_content
                    },
                    {
                        "role": "user",
                        "content": message + web_search_results
                    }
                ],
                "temperature": 0.7,
                "max_tokens": 80000
            }
            
            response = make_openrouter_request(payload, timeout=30)
            
            if response.status_code == 200:
                result = response.json()
                response_text = result['choices'][0]['message']['content'].strip()
                
                # Record successful performance
                duration = time.time() - start_time
                if hasattr(app, 'performance_monitor'):
                    app.performance_monitor.record_request(duration, success=True, operation_type=operation_type)
                
                return jsonify({
                    'response': response_text,
                    'language': language,
                    'used_web_search': bool(web_search_results)
                })
            else:
                logger.error(f"OpenRouter API error: {response.status_code} - {response.text}")
                # Record failed performance
                duration = time.time() - start_time
                if hasattr(app, 'performance_monitor'):
                    app.performance_monitor.record_request(duration, success=False, operation_type=operation_type)
                return jsonify({'error': 'Failed to generate response'}), 502
                
        except Exception as e:
            logger.error(f"Error calling OpenRouter API: {str(e)}", exc_info=True)
            # Record failed performance
            duration = time.time() - start_time
            if hasattr(app, 'performance_monitor'):
                app.performance_monitor.record_request(duration, success=False, operation_type=operation_type)
            return jsonify({'error': 'Failed to generate response'}), 502
        
    except Exception as e:
        logger.error(f"Error in voice chat endpoint: {str(e)}", exc_info=True)
        # Record failed performance
        duration = time.time() - start_time
        if hasattr(app, 'performance_monitor'):
            app.performance_monitor.record_request(duration, success=False, operation_type=operation_type)
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/api/chat', methods=['POST'])
@limiter.limit("30 per minute") # Rate limit for chat
def chat():
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "No data provided"}), 400

        prompt = data.get('prompt')
        if not prompt:
            return jsonify({"error": "No prompt provided"}), 400

        language = data.get('language', 'en')
        video_mode = data.get('video_mode', False)
        flashcard_mode = data.get('flashcard_mode', False)
        practice_exam_mode = data.get('practice_exam_mode', False)
        web_search_mode = data.get('web_search_mode', False)
        image_data = data.get('image_data')
        image_filename = data.get('image_filename')

        # Log the request parameters
        logger.info("Chat request parameters:")
        logger.info(f"Prompt: {prompt}")
        logger.info(f"Language: {language}")
        logger.info(f"Video Mode: {video_mode}")
        logger.info(f"Flashcard Mode: {flashcard_mode}")
        logger.info(f"Practice Exam Mode: {practice_exam_mode}")
        logger.info(f"Web Search Mode: {web_search_mode}")
        logger.info(f"Image Provided: {'Yes' if image_data else 'No'}")

        # Generate content based on mode
        if video_mode:
            result = video_generator.generate_manim_code(
                prompt=prompt,
                language=language,
                video_mode=True,
                flashcard_mode=False,
                practice_exam_mode=False,
                web_search_mode=web_search_mode,
                image_data=image_data,
                image_filename=image_filename,
                web_search_results=data.get('web_search_results')
            )
        elif flashcard_mode:
            result = video_generator.generate_manim_code(
                prompt=prompt,
                language=language,
                video_mode=False,
                flashcard_mode=True,
                practice_exam_mode=False,
                web_search_mode=web_search_mode,
                image_data=image_data,
                image_filename=image_filename,
                web_search_results=data.get('web_search_results')
            )
        elif practice_exam_mode:
            result = video_generator.generate_manim_code(
                prompt=prompt,
                language=language,
                video_mode=False,
                flashcard_mode=False,
                practice_exam_mode=True,
                web_search_mode=web_search_mode,
                image_data=image_data,
                image_filename=image_filename,
                web_search_results=data.get('web_search_results')
            )
        else:
            # Regular chat mode
            result = video_generator.generate_manim_code(
                prompt=prompt,
                language=language,
                video_mode=False,
                flashcard_mode=False,
                practice_exam_mode=False,
                web_search_mode=web_search_mode,
                image_data=image_data,
                image_filename=image_filename,
                web_search_results=data.get('web_search_results')
            )

        if "error" in result:
            logger.error(f"Error generating content: {result['error']}")
            return jsonify({"error": result["error"]}), 500

        # Format response based on mode
        if video_mode:
            response = {
                "script": result.get("script", ""),
                "title": result.get("title", ""),
                "duration": result.get("duration", 60),
                "video_url": result.get("video_url")
            }
        elif flashcard_mode:
            response = {
                "flashcards": result.get("flashcards", []),
                "title": result.get("title", "")
            }
        elif practice_exam_mode:
            response = {
                "questions": result.get("questions", []),
                "title": result.get("title", "")
            }
        else:
            response = {
                "response": result.get("response", ""),
                "title": result.get("title", "")
            }

        logger.info(f"Response being sent to frontend: {response}") # Log the final response
        return jsonify(response)

    except Exception as e:
        logger.error(f"Error in chat endpoint: {str(e)}", exc_info=True)
        return jsonify({"error": str(e)}), 500

@app.route('/api/generate', methods=['POST'])
@limiter.limit("10 per minute") # Rate limit for video generation
def generate_video():
    try:
        # Log request start with rich formatting
        if RICH_AVAILABLE:
            console.rule("[bold green]Video Generation Request[/bold green]")
        
        data = request.json or {}
        prompt = data.get('prompt', '').strip()
        language = data.get('language', 'en')
        video_mode = data.get('video_mode', True)  # Default to video mode if not specified
        flashcard_mode = data.get('flashcard_mode', False)  # Default to flashcard mode off
        practice_exam_mode = data.get('practice_exam_mode', False)  # Default to practice exam mode off
        web_search_mode = data.get('web_search_mode', False)  # Default to web search mode off
        duration = data.get('duration', 'medium')  # Get video duration preference
        image_data = data.get('image_data')  # Get image data if provided
        image_filename = data.get('image_filename')  # Get image filename if provided

        # Log request parameters
        if RICH_AVAILABLE:
            request_table = Table(title="Request Parameters")
            request_table.add_column("Parameter", style="cyan")
            request_table.add_column("Value", style="green")
            request_table.add_row("Prompt", f"{prompt[:50]}..." if len(prompt) > 50 else prompt)
            request_table.add_row("Language", language)
            request_table.add_row("Video Mode", str(video_mode))
            request_table.add_row("Flashcard Mode", str(flashcard_mode))
            request_table.add_row("Practice Exam Mode", str(practice_exam_mode))
            request_table.add_row("Web Search Mode", str(web_search_mode))
            request_table.add_row("Duration", duration)
            request_table.add_row("Image Provided", "Yes" if image_data else "No")
            console.print(request_table)

        if not prompt:
            error_msg = "Prompt is required"
            if RICH_AVAILABLE:
                console.print(Panel(f"[bold red]{error_msg}[/bold red]", title="[bold red]Validation Error[/bold red]", border_style="red"))
            logger.error(error_msg)
            return jsonify({'error': error_msg}), 400

        # 1. Generate response (either Manim code, text, flashcards, or practice exam)
        if RICH_AVAILABLE:
            console.print("[bold blue]🔄 Generating content with LLM...")
        
        result = video_generator.generate_manim_code(prompt, language, 
                                                   video_mode=video_mode, 
                                                   flashcard_mode=flashcard_mode, 
                                                   practice_exam_mode=practice_exam_mode, 
                                                   web_search_mode=web_search_mode, 
                                                   duration=duration, 
                                                   image_data=image_data, 
                                                   image_filename=image_filename, 
                                                   web_search_results=data.get('web_search_results'))
        
        if 'error' in result:
            # Log the error from generate_manim_code for more details
            error_msg = result['error']
            if RICH_AVAILABLE:
                console.print(Panel(
                    f"[bold red]LLM Generation Error:[/bold red]\n{error_msg}",
                    title="[bold red]Content Generation Failed[/bold red]",
                    border_style="red"
                ))
            logger.error(f"Error from generate_manim_code: {error_msg}")
            return jsonify({'error': error_msg}), 502

        # Explicitly handle video mode success here to ensure manim_code is always a string
        if video_mode:
            if 'manim_code' not in result or not isinstance(result['manim_code'], str):
                error_message = f"Expected 'manim_code' (string) in LLM response for video mode, but got: {result.get('manim_code', 'MISSING_KEY')}"
                if RICH_AVAILABLE:
                    console.print(Panel(
                        f"[bold red]Invalid LLM Response:[/bold red]\n{error_message}",
                        title="[bold red]Schema Validation Error[/bold red]",
                        border_style="red"
                    ))
                logger.error(error_message)
                return jsonify({'error': error_message}), 500
                
            # Log successful code generation
            if RICH_AVAILABLE and result.get('manim_code'):
                console.print("[bold green]✓ Manim code generated successfully[/bold green]")
                # Display code snippet with syntax highlighting
                code_preview = "\n".join(result['manim_code'].split("\n")[:10]) + "\n..." # First 10 lines
                console.print(Syntax(code_preview, "python", theme="monokai", line_numbers=True))
            
            # 2. Guess scene name from code
            scene_name = "GeneratedScene"
            for line in result['manim_code'].split('\n'):
                if line.strip().startswith('class '):
                    if '(VoiceoverScene)' in line or '(Scene)' in line or '(object)' in line:
                        scene_name = line.split('class ')[1].split('(')[0].strip()
                        break
            
            # 3. Render video (file will be created during render process)
            if RICH_AVAILABLE:
                console.print(f"[bold blue]Rendering Manim animation for scene '{scene_name}'...")
            video_resp = video_generator.render_video_from_code(result['manim_code'], scene_name)
                
            if isinstance(video_resp, dict) and 'error' in video_resp:
                error_message = video_resp['error']
                
                # Check for LaTeX errors
                if "latex error converting to dvi" in error_message.lower() or \
                   "xelatex error converting to xdv" in error_message.lower() or \
                   "lualatex error converting to pdf" in error_message.lower() or \
                   "unable to find a suitable output format" in error_message.lower() or \
                   "texlive" in error_message.lower() or \
                   "miktex" in error_message.lower() or \
                   "frac83" in error_message.lower() or \
                   "undefined control sequence" in error_message.lower() or \
                   "missing $" in error_message.lower():
                    
                    # Provide specific guidance based on error type
                    if "frac83" in error_message.lower():
                        specific_guidance = "\n\n🔧 SPECIFIC FIX: The error 'frac83' indicates malformed LaTeX fraction syntax. Use proper format: MathTex(r'\\frac{numerator}{denominator}')"
                    elif "undefined control sequence" in error_message.lower():
                        specific_guidance = "\n\n🔧 SPECIFIC FIX: LaTeX command not recognized. Check spelling and ensure proper escaping: MathTex(r'\\command{}')"
                    elif "missing $" in error_message.lower():
                        specific_guidance = "\n\n🔧 SPECIFIC FIX: Mathematical expressions need proper LaTeX formatting. Use MathTex() for math, Text() for regular text."
                    else:
                        specific_guidance = ""
                    
                    detailed_error = (
                        "Manim rendering failed due to a LaTeX compilation issue. "
                        "This often means LaTeX is not installed correctly, or there's an issue with the mathematical expressions. "
                        "Please ensure a full LaTeX distribution (like MiKTeX for Windows, MacTeX for macOS, or TeX Live for Linux) is installed and in your system's PATH. "
                        "\n\n📝 COMMON LATEX FIXES:\n"
                        "• Use raw strings: MathTex(r'\\frac{1}{2}') not MathTex('\\frac{1}{2}')\n"
                        "• Balance braces: Every { must have matching }\n"
                        "• Proper spacing: \\int x \\, dx (not \\int x dx)\n"
                        "• Escape special chars: \\% \\$ \\& \\#\n"
                        "• Use \\text{} for text inside math: MathTex(r'x \\text{ is positive}')"
                        f"{specific_guidance}"
                        f"\n\nOriginal error: {error_message}"
                    )
                    
                    if RICH_AVAILABLE:
                        console.print(Panel(
                            Text.from_markup(f"[bold red]LaTeX Compilation Error:[/bold red]\n\n"
                                            f"{detailed_error}"),
                            title="[bold red]Rendering Failed[/bold red]",
                            border_style="red",
                            expand=False
                        ))
                    
                    logger.error(f"Manim LaTeX rendering error: {detailed_error}")
                    return jsonify({'error': detailed_error}), 500
                
                # Handle other rendering errors
                if RICH_AVAILABLE:
                    console.print(Panel(
                        f"[bold red]Manim Rendering Error:[/bold red]\n{error_message}",
                        title="[bold red]Animation Rendering Failed[/bold red]",
                        border_style="red"
                    ))
                logger.error(f"Manim rendering error: {error_message}")
                return jsonify({'error': error_message}), 500
            
            # Success case
            video_path = video_resp
            if RICH_AVAILABLE:
                console.print(f"[bold green]✓ Video rendered successfully: {video_path}[/bold green]")

            # 5. Generate narration audio
            if RICH_AVAILABLE:
                console.print("[bold blue]Generating audio narration...[/bold blue]")
            audio_path = video_generator.generate_audio(result['script'], language)
                
            if not audio_path:
                error_msg = "Audio generation failed."
                if RICH_AVAILABLE:
                    console.print(Panel(
                        f"[bold red]{error_msg}[/bold red]",
                        title="[bold red]TTS Error[/bold red]",
                        border_style="red"
                    ))
                logger.error(error_msg)
                return jsonify({'error': error_msg}), 500
            
            if RICH_AVAILABLE:
                console.print(f"[bold green]✓ Audio generated successfully: {audio_path}[/bold green]")

            # 6. Captions + SRT
            if RICH_AVAILABLE:
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[bold blue]Generating captions and SRT file..."),
                    console=console,
                    transient=True
                ) as progress:
                    task = progress.add_task("generating_captions", total=None)
                    captions = video_generator.generate_captions(result['script'], language)
                    srt_path = video_generator.generate_srt_from_script(result['script'])
            else:
                captions = video_generator.generate_captions(result['script'], language)
                srt_path = video_generator.generate_srt_from_script(result['script'])
                
            if not srt_path:
                error_msg = "SRT generation failed."
                if RICH_AVAILABLE:
                    console.print(Panel(
                        f"[bold red]{error_msg}[/bold red]",
                        title="[bold red]Caption Error[/bold red]",
                        border_style="red"
                    ))
                logger.error(error_msg)
                return jsonify({'error': error_msg}), 500
            
            if RICH_AVAILABLE:
                console.print(f"[bold green]✓ Captions generated successfully: {srt_path}[/bold green]")

            # 7. Merge video & audio
            if RICH_AVAILABLE:
                console.print("[bold blue]Merging video and audio...[/bold blue]")
            final_video_path = video_generator.merge_video_audio(video_path, audio_path) if video_path and audio_path else None
            
            if not final_video_path:
                error_msg = "Video and audio merge failed."
                if RICH_AVAILABLE:
                    console.print(Panel(
                        f"[bold red]{error_msg}[/bold red]",
                        title="[bold red]Merge Error[/bold red]",
                        border_style="red"
                    ))
                logger.error(error_msg)
                return jsonify({'error': error_msg}), 500
                
            if RICH_AVAILABLE:
                console.print(f"[bold green]✓ Video and audio merged successfully: {final_video_path}[/bold green]")

            response_data = {
                'success': True,
                'title': result.get('title'),
                'script': result.get('script'),
                'captions': captions,
                'video_ready': bool(final_video_path),
                'audio_ready': bool(audio_path),
                'srt_ready': bool(srt_path),
                'video_url': '/stream/video' if final_video_path else None,
                'video_mode': True
            }
            return jsonify(response_data)

        # Original flashcard and text mode handling
        if practice_exam_mode:
            # If in practice exam mode, return the exam questions
            if 'questions' in result:
                # Transform questions to match frontend expectations
                transformed_questions = []
                for i, q in enumerate(result['questions']):
                    # Convert options array to objects with id and text
                    options = []
                    for j, option_text in enumerate(q.get('options', [])):
                        options.append({
                            'id': chr(65 + j),  # A, B, C, D
                            'text': option_text
                        })
                    
                    # Convert correct_answer index to correct_answer_id
                    correct_answer_index = q.get('correct_answer', 0)
                    correct_answer_id = chr(65 + correct_answer_index) if correct_answer_index < len(options) else 'A'
                    
                    transformed_question = {
                        'question_text': q.get('question', ''),
                        'question_type': 'multiple_choice',
                        'options': options,
                        'correct_answer_id': correct_answer_id,
                        'explanation': q.get('explanation', '')
                    }
                    transformed_questions.append(transformed_question)
                
                return jsonify({
                    'success': True,
                    'exam_title': result.get('exam_title', 'Practice Exam'),
                    'questions': transformed_questions,
                    'total_questions': result.get('total_questions', len(transformed_questions)),
                    'passing_score_percentage': result.get('passing_score_percentage', 70),
                    'practice_exam_mode': True
                })
            else:
                logger.error(f"Practice exam mode enabled but no questions found in result: {result}")
                return jsonify({'error': 'Failed to generate practice exam questions'}), 500
        elif flashcard_mode:
            # If in flashcard mode, return the flashcards
            if 'flashcards' in result:
                return jsonify({
                    'success': True, 
                    'flashcards': result['flashcards'],
                    'title': result.get('title', 'Flashcard Set'),
                    'total_cards': result.get('total_cards', len(result['flashcards'])),
                    'flashcard_mode': True
                })
            else:
                # Fallback if the LLM didn't provide flashcards as expected
                logger.warning(f"Flashcard mode enabled but 'flashcards' not in result: {result}")
                return jsonify({'success': True, 'text_response': str(result)}) # Removed video_mode check, now only text_response
        elif not video_mode: # This means it's text mode or an unhandled mode
            # If not in video mode, we expect a 'text_response' key
            if 'text_response' in result:
                return jsonify({'success': True, 'text_response': result['text_response']})
            else:
                # Fallback if the LLM didn't provide text_response as expected
                logger.warning(f"Text mode enabled but 'text_response' not in result: {result}")
                return jsonify({'success': True, 'text_response': str(result)})

        # Fallback for any unhandled mode or unexpected scenario after all checks
        return jsonify({'error': 'Unhandled generation mode or invalid LLM response structure.'}), 500
    except Exception as err:
        logger.error(f"Error in /generate endpoint: {err}", exc_info=True)
        return jsonify({'error': str(err)}), 500


@app.route('/api/generate-async', methods=['POST'])
@limiter.limit("5 per minute")  # Lower limit for async tasks
def generate_video_async_endpoint():
    """Generate video asynchronously using Celery."""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No JSON data provided'}), 400
        
        prompt = data.get('prompt', '').strip()
        if not prompt:
            return jsonify({'error': 'Prompt is required'}), 400
        
        language = data.get('language', 'en')
        video_mode = data.get('video_mode', True)
        flashcard_mode = data.get('flashcard_mode', False)
        practice_exam_mode = data.get('practice_exam_mode', False)
        web_search_mode = data.get('web_search_mode', False)
        
        # Handle image upload
        image_data = None
        image_filename = None
        if 'image' in request.files:
            image_file = request.files['image']
            if image_file.filename != '':
                image_data = image_file.read()
                image_filename = image_file.filename
        
        # Start async task
        if celery:
            task = generate_video_async.delay(
                prompt, language, video_mode, flashcard_mode,
                practice_exam_mode, web_search_mode, image_data, image_filename, data.get('web_search_results')
            )
            
            return jsonify({
                'task_id': task.id,
                'status': 'PENDING',
                'message': 'Video generation started. Use /api/task-status/<task_id> to check progress.'
            }), 202
        else:
            return jsonify({'error': 'Celery not available. Use /api/generate for synchronous processing.'}), 503
            
    except Exception as e:
        logger.error(f"Async video generation failed: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500

@app.route('/api/task-status/<task_id>', methods=['GET'])
def get_task_status(task_id):
    """Get status of async task."""
    try:
        if not celery:
            return jsonify({'error': 'Celery not available'}), 503
        
        task = celery.AsyncResult(task_id)
        
        if task.state == 'PENDING':
            response = {
                'task_id': task_id,
                'state': task.state,
                'status': 'Task is waiting to be processed...',
                'progress': 0
            }
        elif task.state == 'PROGRESS':
            response = {
                'task_id': task_id,
                'state': task.state,
                'status': task.info.get('status', ''),
                'progress': task.info.get('progress', 0)
            }
        elif task.state == 'SUCCESS':
            response = {
                'task_id': task_id,
                'state': task.state,
                'result': task.result,
                'progress': 100
            }
        else:  # FAILURE
            response = {
                'task_id': task_id,
                'state': task.state,
                'error': str(task.info),
                'progress': 0
            }
        
        return jsonify(response)
        
    except Exception as e:
        logger.error(f"Task status check failed: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint with system status."""
    try:
        health_status = {
            'status': 'healthy',
            'timestamp': datetime.now().isoformat(),
            'services': {
                'redis': 'unknown',
                'celery': 'unknown',
                'disk_space': 'unknown',
                'memory': 'unknown'
            }
        }
        
        # Check Redis connection
        if redis_client:
            try:
                redis_client.ping()
                health_status['services']['redis'] = 'healthy'
            except Exception:
                health_status['services']['redis'] = 'unhealthy'
                health_status['status'] = 'degraded'
        
        # Check Celery
        if celery:
            try:
                # Check if any workers are active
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
        
        # Check system resources
        try:
            import psutil
            
            # Disk space check
            disk_usage = psutil.disk_usage('/')
            free_space_gb = disk_usage.free / (1024**3)
            if free_space_gb > 1.0:  # At least 1GB free
                health_status['services']['disk_space'] = 'healthy'
            else:
                health_status['services']['disk_space'] = 'low'
                health_status['status'] = 'degraded'
            
            # Memory check
            memory = psutil.virtual_memory()
            if memory.percent < 90:  # Less than 90% memory usage
                health_status['services']['memory'] = 'healthy'
            else:
                health_status['services']['memory'] = 'high'
                health_status['status'] = 'degraded'
                
            health_status['metrics'] = {
                'disk_free_gb': round(free_space_gb, 2),
                'memory_percent': memory.percent,
                'cpu_percent': psutil.cpu_percent(interval=1)
            }
            
        except ImportError:
            # psutil not available
            pass
        except Exception as e:
            logger.warning(f"System metrics check failed: {e}")
        
        status_code = 200 if health_status['status'] == 'healthy' else 503
        return jsonify(health_status), status_code
        
    except Exception as e:
        logger.error(f"Health check failed: {e}", exc_info=True)
        return jsonify({
            'status': 'unhealthy',
            'error': str(e),
            'timestamp': datetime.now().isoformat()
        }), 503

@app.route('/stream/video')
@limiter.limit("30 per minute") # Rate limit for video streaming
def stream_video():
    final_video_path = os.path.join(video_generator.temp_dir, "final_video.mp4")
    if not os.path.exists(final_video_path):
        logger.warning(f"Video not found for streaming: {final_video_path}")
        return "Video not found", 404
    return send_file(final_video_path, mimetype="video/mp4", as_attachment=False, conditional=True)


@app.route('/api/upload-document', methods=['POST'])
@limiter.limit("20 per minute") # Rate limit for document upload
def upload_document():
    """Handle document upload and extract text content for use in prompts."""
    if not DOCUMENT_PARSING_AVAILABLE:
        return jsonify({'error': 'Document parsing not available. Please install PyPDF2 and python-docx.'}), 500
    
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    # Check file extension
    allowed_extensions = {'.pdf', '.docx', '.png', '.jpeg', '.jpg'}
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in allowed_extensions:
        return jsonify({'error': 'Only PDF, DOCX, PNG, and JPEG files are supported'}), 400
    
    try:
        # Save uploaded file temporarily
        with tempfile.NamedTemporaryFile(delete=False, suffix=file_ext) as temp_file:
            file.save(temp_file.name)
            temp_file_path = temp_file.name
        
        # Extract text or process image based on file type
        extracted_text = ""
        image_data = None
        
        if file_ext == '.pdf':
            extracted_text = extract_pdf_text(temp_file_path)
        elif file_ext == '.docx':
            extracted_text = extract_docx_text(temp_file_path)
        elif file_ext in ['.png', '.jpeg', '.jpg']:
            image_data = process_image_file(temp_file_path)
            extracted_text = f"[Image uploaded: {file.filename}] - This image will be analyzed as context for your question."
        
        # Clean up temporary file
        os.unlink(temp_file_path)
        
        if not extracted_text.strip() and not image_data:
            return jsonify({'error': 'No content could be extracted from the file'}), 400
        
        response_data = {
            'success': True,
            'filename': file.filename,
            'text': extracted_text,
            'length': len(extracted_text)
        }
        
        if image_data:
            response_data['image_data'] = image_data
            response_data['file_type'] = 'image'
        else:
            response_data['file_type'] = 'document'
            
        return jsonify(response_data)
    
    except Exception as e:
        logger.error(f"Error processing document: {str(e)}", exc_info=True)
        return jsonify({'error': f'Error processing document: {str(e)}'}), 500


def extract_pdf_text(file_path: str) -> str:
    """Extract text from PDF file."""
    text = ""
    try:
        with open(file_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            for page in pdf_reader.pages:
                text += page.extract_text() + "\n"
    except Exception as e:
        logger.error(f"Error extracting PDF text: {str(e)}")
        raise
    return text


def extract_docx_text(file_path: str) -> str:
    """Extract text from DOCX file."""
    text = ""
    try:
        doc = Document(file_path)
        for paragraph in doc.paragraphs:
            text += paragraph.text + "\n"
    except Exception as e:
        logger.error(f"Error extracting DOCX text: {str(e)}")
        raise
    return text


def process_image_file(file_path: str) -> str:
    """Convert image file to base64 for AI analysis."""
    try:
        with open(file_path, 'rb') as image_file:
            image_data = base64.b64encode(image_file.read()).decode('utf-8')
            return image_data
    except Exception as e:
        logger.error(f"Error processing image file: {str(e)}")
        raise


@app.route('/download/audio')
@limiter.limit("30 per minute") # Rate limit for audio download
def download_audio():
    audio_path = os.path.join(video_generator.temp_dir, "narration.mp3")
    if not os.path.exists(audio_path):
        logger.warning(f"Audio not found for download: {audio_path}")
        return "Audio not found", 404
    return send_file(audio_path, as_attachment=True, download_name="narration.mp3", mimetype="audio/mpeg")


@app.route('/download/srt')
@limiter.limit("30 per minute") # Rate limit for SRT download
def download_srt():
    srt_path = os.path.join(video_generator.temp_dir, "narration.srt")
    if not os.path.exists(srt_path):
        logger.warning(f"SRT not found for download: {srt_path}")
        return "SRT not found", 404
    return send_file(srt_path, as_attachment=True, download_name="narration.srt", mimetype="application/x-subrip")


@app.route('/api/performance-stats', methods=['GET'])
@limiter.limit("60 per minute")
def get_performance_stats():
    """Get current performance statistics for monitoring."""
    try:
        stats = video_generator.get_performance_stats()
        
        # Add system metrics
        try:
            import psutil
            stats['system'] = {
                'memory_percent': psutil.virtual_memory().percent,
                'cpu_percent': psutil.cpu_percent(interval=0.1),
                'disk_usage_percent': psutil.disk_usage('/').percent
            }
        except ImportError:
            pass
        
        # Add cache statistics
        stats['cache'] = {
            'main_cache_size': len(video_generator._cache),
            'decode_cache_size': len(video_generator._decode_cache),
            'video_cache_size': len(video_generator._video_cache),
            'cache_hit_rate': (stats['cache_hits'] / max(stats['total_requests'], 1)) * 100
        }
        
        return jsonify({
            'success': True,
            'stats': stats,
            'timestamp': datetime.now().isoformat()
        })
    
    except Exception as e:
        logger.error(f"Error getting performance stats: {e}", exc_info=True)
        return jsonify({'error': f'Error getting performance stats: {str(e)}'}), 500


@app.route('/api/batch-process', methods=['POST'])
@limiter.limit("10 per minute")  # Lower limit for batch processing
def batch_process():
    """Process multiple requests in parallel for maximum speed."""
    try:
        data = request.get_json()
        if not data or 'requests' not in data:
            return jsonify({'error': 'No requests provided'}), 400
        
        requests_batch = data['requests']
        if not isinstance(requests_batch, list) or len(requests_batch) == 0:
            return jsonify({'error': 'Requests must be a non-empty list'}), 400
        
        if len(requests_batch) > 10:  # Limit batch size
            return jsonify({'error': 'Maximum batch size is 10 requests'}), 400
        
        # Process batch
        start_time = time.time()
        results = video_generator.process_batch(requests_batch)
        processing_time = time.time() - start_time
        
        return jsonify({
            'success': True,
            'results': results,
            'batch_size': len(requests_batch),
            'processing_time': processing_time,
            'timestamp': datetime.now().isoformat()
        })
    
    except Exception as e:
        logger.error(f"Error in batch processing: {e}", exc_info=True)
        return jsonify({'error': f'Error in batch processing: {str(e)}'}), 500


@app.route('/api/cache-clear', methods=['POST'])
@limiter.limit("5 per minute")
def clear_cache():
    """Clear all caches to free memory."""
    try:
        # Clear all caches
        video_generator._cache.clear()
        video_generator._decode_cache.clear()
        video_generator._video_cache.clear()
        video_generator._template_cache.clear()
        
        # Force garbage collection
        import gc
        gc.collect()
        
        return jsonify({
            'success': True,
            'message': 'All caches cleared successfully',
            'timestamp': datetime.now().isoformat()
        })
    
    except Exception as e:
        logger.error(f"Error clearing cache: {e}", exc_info=True)
        return jsonify({'error': f'Error clearing cache: {str(e)}'}), 500


if __name__ == '__main__':
    import argparse
    
    # Parse command line arguments
    parser = argparse.ArgumentParser(description='Run the Flask application')
    parser.add_argument('--port', type=int, default=int(os.environ.get('PORT', 5001)), 
                       help='Port to run the Flask app on (default: 5001)')
    parser.add_argument('--debug', action='store_true', 
                       help='Enable debug mode')
    args = parser.parse_args()
    
    port = args.port
    debug_mode = args.debug or os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'
    
    print(f"Starting Flask app on port {port}...")
    app.run(host='0.0.0.0', port=port, debug=debug_mode)

def cleanup_old_files(directory: str, max_age_hours: int = 24):
    """Removes files older than max_age_hours from the given directory."""
    for filename in os.listdir(directory):
        filepath = os.path.join(directory, filename)
        if os.path.isfile(filepath):
            file_mod_time = os.path.getmtime(filepath)
            if (time.time() - file_mod_time) / 3600 > max_age_hours:
                try:
                    os.remove(filepath)
                    logger.info(f"Cleaned up old file: {filepath}")
                except Exception as e:
                    logger.error(f"Error cleaning up old file {filepath}: {e}", exc_info=True)

# Optional: Register a cleanup function to run at exit (for the global cache)
# import atexit
# atexit.register(lambda: logger.info("Application shutting down. No explicit global cache cleanup needed, as VideoGenerator instance handles its temp_dir."))
