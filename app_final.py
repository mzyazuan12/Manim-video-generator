#!/usr/bin/env python3
"""
TutorGPT - Refactored Main Application

A comprehensive educational AI platform with modular architecture,
robust error handling, and optimized performance.
"""

import os
import sys
import json
import time
import uuid
import logging
from typing import Dict, Any, Optional, List, Union
from datetime import datetime
from pathlib import Path
from functools import wraps

# Flask and related imports
from flask import Flask, request, jsonify, g, send_file
from flask_cors import CORS
from werkzeug.utils import secure_filename

# Import our modular components
from config import get_config, Config
from operation_modes import get_mode_manager, parse_mode_from_request, validate_mode_compatibility, OperationMode
from llm_service import get_llm_service
from cache_manager import get_cache_manager
from manim_helper import get_manim_renderer
from media_processor import get_media_processor
from performance_monitor import get_performance_monitor, monitor_performance, PerformanceContext
from error_handler import get_error_handler, handle_errors, ErrorCategory, create_error_response
from utils import (
    ensure_directory, safe_filename, get_content_hash, cleanup_old_files,
    validate_json, sanitize_input, Timer, generate_secure_token,
    get_memory_usage, format_duration
)
from chat_service import ChatService
from validation import ValidationError, get_validator

# Optional Celery import
try:
    from celery import Celery
    CELERY_AVAILABLE = True
except ImportError:
    CELERY_AVAILABLE = False
    Celery = None

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class TutorGPTApplication:
    """Main application class with modular architecture"""
    
    def __init__(self):
        self.config = get_config()
        self.mode_manager = get_mode_manager()
        self.llm_service = get_llm_service()
        self.cache_manager = get_cache_manager()
        self.manim_renderer = get_manim_renderer()
        self.media_processor = get_media_processor()
        self.performance_monitor = get_performance_monitor()
        self.error_handler = get_error_handler()
        self.chat_service = ChatService(self.llm_service, self.cache_manager)
        
        # Initialize Flask app
        self.app = self._create_flask_app()
        
        # Initialize Celery if available
        self.celery = self._setup_celery() if CELERY_AVAILABLE else None
        
        # Setup directories
        self._setup_directories()
        
        # Register routes
        self._register_routes()
        
        # Setup background tasks
        self._setup_background_tasks()
        
        logger.info("TutorGPT application initialized successfully")
    
    def _create_flask_app(self) -> Flask:
        """Create and configure Flask application"""
        app = Flask(__name__)
        
        # Configure Flask
        app.config.update({
            'SECRET_KEY': self.config.app.secret_key,
            'MAX_CONTENT_LENGTH': self.config.security.max_upload_size,
            'JSON_SORT_KEYS': False,
            'JSONIFY_PRETTYPRINT_REGULAR': self.config.app.debug
        })
        
        # Setup CORS
        CORS(app, origins=self.config.security.allowed_origins)
        
        # Request middleware
        @app.before_request
        def before_request():
            g.request_id = generate_secure_token(16)
            g.start_time = time.time()
            
            # Log request
            logger.info(f"Request {g.request_id}: {request.method} {request.path}")
            
            # Rate limiting (basic implementation)
            if hasattr(g, 'rate_limiter') and not g.rate_limiter.acquire():
                return create_error_response(
                    "Rate limit exceeded", 
                    ErrorCategory.RATE_LIMIT
                ), 429
        
        @app.after_request
        def after_request(response):
            duration = time.time() - g.start_time
            
            # Record metrics
            self.performance_monitor.record_request(
                duration, 
                success=response.status_code < 400
            )
            
            # Log response
            logger.info(f"Response {g.request_id}: {response.status_code} in {format_duration(duration)}")
            
            return response
        
        # Error handlers
        @app.errorhandler(404)
        def not_found(error):
            return create_error_response(
                "Endpoint not found", 
                ErrorCategory.NOT_FOUND
            ), 404
        
        @app.errorhandler(500)
        def internal_error(error):
            return create_error_response(
                "Internal server error", 
                ErrorCategory.INTERNAL_SERVER
            ), 500
        
        return app
    
    def _setup_celery(self) -> Optional[Celery]:
        """Setup Celery for async processing"""
        if not CELERY_AVAILABLE:
            return None
        
        try:
            celery = Celery(
                self.config.app.name,
                broker=self.config.celery.broker_url,
                backend=self.config.celery.result_backend
            )
            
            celery.conf.update(
                task_serializer='json',
                accept_content=['json'],
                result_serializer='json',
                timezone='UTC',
                enable_utc=True,
                task_routes={
                    'tutorgpt.generate_video_async': {'queue': 'video_generation'},
                    'tutorgpt.generate_content_async': {'queue': 'content_generation'}
                }
            )
            
            logger.info("Celery configured successfully")
            return celery
            
        except Exception as e:
            logger.error(f"Failed to setup Celery: {e}")
            return None
    
    def _setup_directories(self):
        """Setup required directories"""
        directories = [
            self.config.media.upload_dir,
            self.config.media.output_dir,
            self.config.media.temp_dir,
            self.config.manim.output_dir
        ]
        
        for directory in directories:
            ensure_directory(directory)
            logger.debug(f"Ensured directory exists: {directory}")
    
    def _register_routes(self):
        """Register all application routes"""
        
        @self.app.route('/api/generate', methods=['POST'], endpoint='generate_content')
        @handle_errors(include_technical_details=self.config.app.debug)
        @monitor_performance()
        def generate_content():
            """Main content generation endpoint"""
            return self._handle_generate_request(async_mode=False)
            
        @self.app.route('/api/chat', methods=['POST'], endpoint='chat')
        @handle_errors(include_technical_details=self.config.app.debug)
        @monitor_performance()
        def chat():
            """Chat endpoint for interactive conversations"""
            try:
                data = request.get_json()
                if not data:
                    return create_error_response(
                        "No JSON data provided",
                        ErrorCategory.VALIDATION
                    ), 400
                
                message = data.get('message') or data.get('prompt')
                if not message:
                    return create_error_response(
                        "No message or prompt provided",
                        ErrorCategory.VALIDATION
                    ), 400
                
                session_id = data.get('session_id')
                if not session_id:
                    return create_error_response(
                        "No session_id provided",
                        ErrorCategory.VALIDATION
                    ), 400
                
                # Process chat request using ChatService
                with PerformanceContext("chat_generation"):
                    # Get or create session
                    session = self.chat_service.get_session(session_id)
                    if not session:
                        session = self.chat_service.create_session()
                        # Update session_id to the newly created one
                        session_id = session.session_id
                    
                    # Check for practice exam mode
                    practice_exam_mode = data.get('practice_exam_mode', False)

                    if practice_exam_mode:
                        # Ensure the prompt is correctly passed for exam generation
                        if 'prompt' not in data and message:
                            data['prompt'] = message

                        exam_result = self._generate_practice_exam(data)
                        if not exam_result.get('success'):
                            return create_error_response(
                                exam_result.get('error', 'Failed to generate practice exam'),
                                ErrorCategory.INTERNAL_SERVER
                            ), 500
                        
                        # Ensure the response includes the generated exam content
                        return jsonify({
                            'success': True,
                            'response': exam_result.get('response', 'Practice exam generated successfully.'),
                            'practice_exam': exam_result.get('practice_exam'),
                            'session_id': session_id,
                            'timestamp': datetime.utcnow().isoformat()
                        })
                    else:
                        # Send message and get response for regular chat
                        ai_message, error = self.chat_service.send_message(session_id, message)

                        if error:
                            return create_error_response(
                                f"Chat generation failed: {error}",
                                ErrorCategory.EXTERNAL_SERVICE
                            ), 500

                        return jsonify({
                            'success': True,
                            'response': ai_message.content if ai_message else "Sorry, I couldn't generate a response.",
                            'session_id': session_id,
                            'timestamp': datetime.utcnow().isoformat()
                        })
                
            except Exception as e:
                logger.error(f"Chat request failed: {e}")
                raise
        
        @self.app.route('/api/generate-async', methods=['POST'], endpoint='generate_content_async')
        @handle_errors(include_technical_details=self.config.app.debug)
        @monitor_performance()
        def generate_content_async():
            """Async content generation endpoint"""
            if not self.celery:
                return create_error_response(
                    "Async processing not available",
                    ErrorCategory.CONFIGURATION
                ), 503
            
            return self._handle_generate_request(async_mode=True)
        
        @self.app.route('/api/status/<task_id>', methods=['GET'], endpoint='get_task_status')
        @handle_errors()
        def get_task_status(task_id: str):
            """Get async task status"""
            if not self.celery:
                return create_error_response(
                    "Async processing not available",
                    ErrorCategory.CONFIGURATION
                ), 503
            
            try:
                task = self.celery.AsyncResult(task_id)
                
                response = {
                    'task_id': task_id,
                    'status': task.status,
                    'ready': task.ready()
                }
                
                if task.ready():
                    if task.successful():
                        response['result'] = task.result
                    else:
                        response['error'] = str(task.info)
                
                return jsonify(response)
                
            except Exception as e:
                return create_error_response(
                    f"Failed to get task status: {str(e)}",
                    ErrorCategory.EXTERNAL_SERVICE
                ), 500
        
        @self.app.route('/', methods=['GET'], endpoint='root')
        def root():
            """Root endpoint - serves basic info about the API"""
            return jsonify({
                'name': 'TutorGPT API',
                'version': '2.0.0',
                'status': 'running',
                'endpoints': {
                    'health': '/api/health',
                    'chat': '/api/chat',
                    'voice': '/api/voice',
                    'generate': '/api/generate',
                    'performance': '/api/performance-stats'
                },
                'timestamp': datetime.utcnow().isoformat()
            })
        
        @self.app.route('/api/health', methods=['GET'], endpoint='health_check')
        def health_check():
            """Health check endpoint"""
            try:
                system_status = self.performance_monitor.get_system_status()
                
                health_data = {
                    'status': 'healthy',
                    'timestamp': datetime.utcnow().isoformat(),
                    'version': '2.0.0',
                    'system': system_status,
                    'services': {
                        'llm_service': 'available',
                        'cache_manager': 'available',
                        'manim_renderer': 'available',
                        'media_processor': 'available',
                        'celery': 'available' if self.celery else 'unavailable'
                    }
                }
                
                return jsonify(health_data)
                
            except Exception as e:
                logger.error(f"Health check failed: {e}")
                return create_error_response(
                    "Health check failed",
                    ErrorCategory.INTERNAL_SERVER
                ), 500
        
        @self.app.route('/api/performance-stats', methods=['GET'], endpoint='get_performance_stats')
        @handle_errors()
        def get_performance_stats():
            """Get detailed performance statistics"""
            try:
                stats = self.performance_monitor.get_performance_stats()
                cache_stats = self.cache_manager.get_stats()
                error_stats = self.error_handler.get_error_statistics()
                
                return jsonify({
                    'performance': stats,
                    'cache': cache_stats,
                    'errors': error_stats,
                    'memory': get_memory_usage()
                })
                
            except Exception as e:
                return create_error_response(
                    f"Failed to get performance stats: {str(e)}",
                    ErrorCategory.INTERNAL_SERVER
                ), 500
        
        @self.app.route('/api/chat/sessions', methods=['POST'], endpoint='create_chat_session')
        @handle_errors()
        @monitor_performance()
        def create_chat_session():
            """Create a new chat session"""
            try:
                data = request.get_json() or {}
                user_id = data.get('user_id')
                
                session = self.chat_service.create_session(user_id)
                
                return jsonify({
                    'success': True,
                    'session_id': session.session_id,
                    'created_at': session.created_at.isoformat(),
                    'messages': session.get_history()
                })
                
            except Exception as e:
                logger.error(f"Failed to create chat session: {e}")
                return create_error_response(
                    f"Failed to create chat session: {str(e)}",
                    ErrorCategory.INTERNAL_SERVER
                ), 500
        
        @self.app.route('/api/chat/sessions', methods=['GET'], endpoint='list_chat_sessions')
        @handle_errors()
        def list_chat_sessions():
            """List available chat sessions"""
            try:
                user_id = request.args.get('user_id')
                sessions = self.chat_service.get_session_list(user_id)
                
                return jsonify({
                    'success': True,
                    'sessions': sessions,
                    'count': len(sessions)
                })
                
            except Exception as e:
                logger.error(f"Failed to list chat sessions: {e}")
                return create_error_response(
                    f"Failed to list chat sessions: {str(e)}",
                    ErrorCategory.INTERNAL_SERVER
                ), 500
        
        @self.app.route('/api/chat/sessions/<session_id>', methods=['GET'], endpoint='get_chat_session')
        @handle_errors()
        def get_chat_session(session_id):
            """Get chat session details"""
            try:
                session = self.chat_service.get_session(session_id)
                if not session:
                    return create_error_response(
                        f"Chat session not found: {session_id}",
                        ErrorCategory.NOT_FOUND
                    ), 404
                
                return jsonify({
                    'success': True,
                    'session': session.to_dict()
                })
                
            except Exception as e:
                logger.error(f"Failed to get chat session: {e}")
                return create_error_response(
                    f"Failed to get chat session: {str(e)}",
                    ErrorCategory.INTERNAL_SERVER
                ), 500
        
        @self.app.route('/api/chat/sessions/<session_id>', methods=['DELETE'], endpoint='delete_chat_session')
        @handle_errors()
        def delete_chat_session(session_id):
            """Delete a chat session"""
            try:
                success = self.chat_service.delete_session(session_id)
                if not success:
                    return create_error_response(
                        f"Chat session not found: {session_id}",
                        ErrorCategory.NOT_FOUND
                    ), 404
                
                return jsonify({
                    'success': True,
                    'message': f"Session {session_id} deleted"
                })
                
            except Exception as e:
                logger.error(f"Failed to delete chat session: {e}")
                return create_error_response(
                    f"Failed to delete chat session: {str(e)}",
                    ErrorCategory.INTERNAL_SERVER
                ), 500
        
        @self.app.route('/api/chat', methods=['POST'], endpoint='send_chat_message')
        @handle_errors()
        @monitor_performance()
        def send_chat_message():
            """Send a message in a chat session and get AI response"""
            try:
                data = request.get_json()
                if not data:
                    return create_error_response(
                        "No JSON data provided",
                        ErrorCategory.VALIDATION
                    ), 400
                
                # Validate request using schema
                try:
                    validated_data = get_validator().validate(data, 'chat_message')
                    session_id = validated_data['session_id']
                    message = validated_data['message']
                except ValidationError as e:
                    return create_error_response(
                        f"Validation error: {str(e)}",
                        ErrorCategory.VALIDATION
                    ), 400
                
                # Check if session exists
                session = self.chat_service.get_session(session_id)
                if not session:
                    return create_error_response(
                        f"Chat session not found: {session_id}",
                        ErrorCategory.NOT_FOUND
                    ), 404
                
                # Check for special modes (practice exam, flashcard, etc.)
                practice_exam_mode = data.get('practice_exam_mode', False)
                flashcard_mode = data.get('flashcard_mode', False)
                video_mode = data.get('video_mode', False)
                
                if practice_exam_mode or flashcard_mode or video_mode:
                    # Handle special generation modes
                    try:
                        # Prepare data for generation
                        generation_data = {
                            'prompt': message,
                            'language': data.get('language', 'en'),
                            'num_questions': data.get('num_questions', 5),
                            'difficulty': data.get('difficulty', 'medium')
                        }
                        
                        # Determine operation mode
                        from operation_modes import OperationMode
                        if practice_exam_mode:
                            mode = OperationMode.PRACTICE_EXAM
                        elif flashcard_mode:
                            mode = OperationMode.FLASHCARD
                        elif video_mode:
                            mode = OperationMode.VIDEO
                        
                        # Generate content using the appropriate mode
                        result = self._process_generation_request(mode, generation_data)
                        
                        if not result.get('success', False):
                            return create_error_response(
                                result.get('error', 'Generation failed'),
                                ErrorCategory.EXTERNAL_SERVICE
                            ), 500
                        
                        # Create response message with structured data
                        if practice_exam_mode:
                            exam_data = result.get('exam', {})
                            response_content = {
                                'role': 'assistant',
                                'content': exam_data.get('title', 'Practice Exam'),
                                'exam_title': exam_data.get('title', 'Practice Exam'),
                                'questions': exam_data.get('questions', []),
                                'total_questions': len(exam_data.get('questions', [])),
                                'passing_score_percentage': 70
                            }
                        elif flashcard_mode:
                            flashcards_data = result.get('flashcards', [])
                            response_content = {
                                'role': 'assistant',
                                'content': f"Generated {len(flashcards_data)} flashcards",
                                'flashcards': flashcards_data
                            }
                        elif video_mode:
                            response_content = {
                                'role': 'assistant',
                                'content': 'Video generated successfully',
                                'video_data': result
                            }
                        
                        # Add the structured message to the session
                        user_message = session.add_message('user', message)
                        ai_message = session.add_message('assistant', response_content['content'])
                        
                        # Update the AI message with additional data
                        if hasattr(ai_message, '__dict__'):
                            for key, value in response_content.items():
                                if key not in ['role', 'content']:
                                    setattr(ai_message, key, value)
                        
                        # Save session
                        self.chat_service._save_sessions()
                        
                        return jsonify({
                            'success': True,
                            'message': response_content,
                            'session_id': session_id
                        })
                        
                    except Exception as gen_error:
                        logger.error(f"Generation mode processing failed: {gen_error}")
                        return create_error_response(
                            f"Generation processing failed: {str(gen_error)}",
                            ErrorCategory.EXTERNAL_SERVICE
                        ), 500
                
                # Default chat mode - send message and get response
                ai_message, error = self.chat_service.send_message(session_id, message)
                
                if error:
                    return create_error_response(
                        f"Error generating response: {error}",
                        ErrorCategory.EXTERNAL_SERVICE
                    ), 500
                
                return jsonify({
                    'success': True,
                    'message': ai_message.to_dict(),
                    'session_id': session_id
                })
                
            except Exception as e:
                logger.error(f"Chat message processing failed: {e}")
                return create_error_response(
                    f"Chat message processing failed: {str(e)}",
                    ErrorCategory.INTERNAL_SERVER
                ), 500
        
        @self.app.route('/api/cache-clear', methods=['POST'], endpoint='clear_cache')
        @handle_errors()
        def clear_cache():
            """Clear application caches"""
            try:
                cache_type = request.json.get('type', 'all') if request.json else 'all'
                
                if cache_type == 'all':
                    self.cache_manager.clear_all()
                else:
                    # Clear specific cache type
                    from cache_manager import CacheType
                    if hasattr(CacheType, cache_type.upper()):
                        self.cache_manager.clear_cache(getattr(CacheType, cache_type.upper()))
                    else:
                        return create_error_response(
                            f"Invalid cache type: {cache_type}",
                            ErrorCategory.VALIDATION
                        ), 400
                
                # Force garbage collection
                import gc
                gc.collect()
                
                return jsonify({
                    'success': True,
                    'message': f'Cache cleared: {cache_type}',
                    'timestamp': datetime.utcnow().isoformat()
                })
                
            except Exception as e:
                return create_error_response(
                    f"Failed to clear cache: {str(e)}",
                    ErrorCategory.INTERNAL_SERVER
                ), 500
        
        @self.app.route('/api/voice', methods=['POST'], endpoint='voice_chat')
        @handle_errors()
        def voice_chat():
            """Voice chat endpoint with web search support"""
            start_time = time.time()
            operation_type = 'voice_chat'
            
            try:
                data = request.get_json() or {}
                message = data.get('message', '').strip()
                language = data.get('language', 'en')
                
                if not message:
                    return create_error_response(
                        "Message is required",
                        ErrorCategory.VALIDATION
                    ), 400
                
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
                        import requests
                        from urllib.parse import quote_plus
                        
                        # Use DuckDuckGo Instant Answer API
                        search_query = quote_plus(message)
                        search_url = f"https://api.duckduckgo.com/?q={search_query}&format=json&no_html=1&skip_disambig=1"
                        
                        search_response = requests.get(search_url, timeout=10)
                        if search_response.status_code == 200:
                            search_data = search_response.json()
                            
                            # Extract relevant information
                            abstract = search_data.get('Abstract', '')
                            definition = search_data.get('Definition', '')
                            answer = search_data.get('Answer', '')
                            
                            if abstract:
                                web_search_results = f"Search Results: {abstract}"
                            elif definition:
                                web_search_results = f"Definition: {definition}"
                            elif answer:
                                web_search_results = f"Answer: {answer}"
                            else:
                                web_search_results = "No specific search results found."
                        
                    except Exception as search_error:
                        logger.warning(f"Web search failed: {search_error}")
                        web_search_results = "Web search temporarily unavailable."
                
                # Prepare the prompt for LLM
                if web_search_results:
                    enhanced_message = f"{web_search_results}\n\nUser Question: {message}\n\nPlease provide a comprehensive answer based on the search results above and your knowledge."
                else:
                    enhanced_message = message
                
                # Generate response using LLM service
                try:
                    response_text = self.llm_service.generate_content(
                        enhanced_message,
                        max_tokens=1000,
                        temperature=0.7
                    )
                    
                    # Record successful performance
                    duration = time.time() - start_time
                    self.performance_monitor.record_request(duration, success=True, operation_type=operation_type)
                    
                    return jsonify({
                        'success': True,
                        'response': response_text,
                        'language': language,
                        'used_web_search': bool(web_search_results),
                        'timestamp': datetime.utcnow().isoformat()
                    })
                    
                except Exception as llm_error:
                    logger.error(f"LLM generation failed: {llm_error}")
                    # Record failed performance
                    duration = time.time() - start_time
                    self.performance_monitor.record_request(duration, success=False, operation_type=operation_type)
                    
                    return create_error_response(
                        "Failed to generate response",
                        ErrorCategory.EXTERNAL_SERVICE
                    ), 500
                    
            except Exception as e:
                logger.error(f"Voice chat request failed: {e}")
                # Record failed performance
                duration = time.time() - start_time
                self.performance_monitor.record_request(duration, success=False, operation_type=operation_type)
                
                return create_error_response(
                    f"Voice chat processing failed: {str(e)}",
                    ErrorCategory.INTERNAL_SERVER
                ), 500

        @self.app.route('/api/batch-process', methods=['POST'], endpoint='batch_process')
        @handle_errors()
        @monitor_performance()
        def batch_process():
            """Process multiple requests in batch"""
            try:
                data = request.get_json()
                if not data or 'requests' not in data:
                    return create_error_response(
                        "Missing 'requests' field",
                        ErrorCategory.VALIDATION
                    ), 400
                
                requests_data = data['requests']
                if not isinstance(requests_data, list):
                    return create_error_response(
                        "'requests' must be a list",
                        ErrorCategory.VALIDATION
                    ), 400
                
                if len(requests_data) > 10:  # Limit batch size
                    return create_error_response(
                        "Batch size limited to 10 requests",
                        ErrorCategory.VALIDATION
                    ), 400
                
                results = []
                for i, req_data in enumerate(requests_data):
                    try:
                        # Process each request
                        result = self._process_single_request(req_data)
                        results.append({
                            'index': i,
                            'success': True,
                            'result': result
                        })
                    except Exception as e:
                        error_details = self.error_handler.handle_error(e)
                        results.append({
                            'index': i,
                            'success': False,
                            'error': self.error_handler.format_error_response(error_details)
                        })
                
                return jsonify({
                    'success': True,
                    'results': results,
                    'processed': len(results),
                    'timestamp': datetime.utcnow().isoformat()
                })
                
            except Exception as e:
                return create_error_response(
                    f"Batch processing failed: {str(e)}",
                    ErrorCategory.INTERNAL_SERVER
                ), 500
    
    def _handle_generate_request(self, async_mode: bool = False) -> Union[Dict[str, Any], tuple]:
        """Handle content generation request"""
        try:
            # Parse and validate request
            data = request.get_json()
            if not data:
                return create_error_response(
                    "No JSON data provided",
                    ErrorCategory.VALIDATION
                ), 400
            
            # Determine operation mode
            mode = parse_mode_from_request(data)
            
            # Validate mode compatibility
            if async_mode and not validate_mode_compatibility(mode, async_processing=True):
                return create_error_response(
                    f"Mode {mode.value} does not support async processing",
                    ErrorCategory.VALIDATION
                ), 400
            
            # Validate request data
            is_valid, validation_error = self.mode_manager.validate_mode_request(mode, data.get('prompt', ''))
            if not is_valid:
                return create_error_response(
                    f"Validation failed: {validation_error}",
                    ErrorCategory.VALIDATION
                ), 400
            
            if async_mode:
                # Submit to Celery
                task = self._submit_async_task(mode, data)
                return jsonify({
                    'success': True,
                    'task_id': task.id,
                    'status': 'submitted',
                    'estimated_duration': self._estimate_processing_time(mode, data)
                })
            else:
                # Process synchronously
                with PerformanceContext(f"generate_{mode.value}"):
                    result = self._process_generation_request(mode, data)
                
                # Check if the operation itself failed
                if isinstance(result, dict) and result.get('success') is False:
                    return jsonify({
                        'success': False,
                        'error': result.get('error', 'An unknown error occurred during generation.'),
                        'details': result.get('logs')  # Pass along any logs if available
                    }), 500
                
                return jsonify({
                    'success': True,
                    'result': result,
                    'mode': mode.value,
                    'timestamp': datetime.utcnow().isoformat()
                })
        
        except Exception as e:
            logger.error(f"Generation request failed: {e}")
            raise
    
    def _process_generation_request(self, mode, data: Dict[str, Any]) -> Dict[str, Any]:
        """Process a generation request based on mode"""
        from operation_modes import OperationMode
        
        if mode == OperationMode.VIDEO:
            return self._generate_video(data)
        elif mode == OperationMode.FLASHCARD:
            return self._generate_flashcards(data)
        elif mode == OperationMode.PRACTICE_EXAM:
            return self._generate_practice_exam(data)
        elif mode == OperationMode.VOICE:
            return self._generate_voice(data)
        else:
            # Default text generation
            return self._generate_text(data)
    
    def _generate_video(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate educational video with enhanced error handling"""
        prompt = data.get('prompt', '')
        resolution = data.get('resolution', '720p')
        
        cache_key = f"video_{get_content_hash(f'{prompt}_{resolution}')}"
        cached_result = self.cache_manager.get('VIDEO', cache_key)
        if cached_result:
            logger.info(f"Returning cached video result for key: {cache_key}")
            return cached_result
        
        with Timer("Video generation"):
            try:
                # Generate Manim code and script
                manim_data, error = self.llm_service.generate_structured_content(
                    prompt, OperationMode.VIDEO
                )
                
                if error or not manim_data:
                    logger.error(f"Failed to generate Manim code: {error}")
                    return {
                        'success': False,
                        'error': error or "Failed to generate Manim code"
                    }
                
                # Validate required fields
                manim_code = manim_data.get('manim_code', '')
                script = manim_data.get('script', '')
                
                if not manim_code:
                    logger.error("LLM returned empty manim_code")
                    return {
                        'success': False,
                        'error': "LLM returned empty manim_code"
                    }
                
                # Render Manim video
                render_result = self.manim_renderer.render_video(manim_code)
                
                if not hasattr(render_result, 'success') or not render_result.success:
                    error_msg = getattr(render_result, 'error_message', 'Unknown rendering error')
                    logs = getattr(render_result, 'logs', None)
                    logger.error(f"Manim rendering failed: {error_msg}")
                    return {
                        'success': False,
                        'error': error_msg,
                        'logs': logs
                    }
                
                # Generate audio narration
                audio_result = None
                if data.get('include_audio', False):
                    try:
                        script_to_use = data.get('script') or script or self.llm_service.generate_script(prompt)
                        audio_result = self.media_processor.generate_audio(script_to_use)
                    except Exception as e:
                        logger.warning(f"Audio generation failed, continuing without audio: {str(e)}")
                
                # Use video path directly if no audio, otherwise merge
                final_video_path = render_result.video_path
                if audio_result:
                    try:
                        merge_result = self.media_processor.merge_video_audio(
                            render_result.video_path,
                            audio_result.audio_path
                        )
                        final_video_path = merge_result.output_path
                    except Exception as e:
                        logger.warning(f"Audio merging failed, using video without audio: {str(e)}")
                
                result = {
                    'success': True,
                    'video_path': str(final_video_path),
                    'manim_code': manim_code,
                    'scene_name': render_result.scene_name,
                    'duration': getattr(render_result, 'render_time', 0),  # Use render_time as fallback
                    'resolution': getattr(render_result, 'resolution', '720p'),  # Default to 720p
                    'audio_included': audio_result is not None
                }
                
                # Cache result
                self.cache_manager.put('VIDEO', cache_key, result)
                
                return result
                
            except Exception as e:
                logger.error(f"Unexpected error in video generation: {str(e)}")
                import traceback
                logger.error(traceback.format_exc())
                return {
                    'success': False,
                    'error': f"Unexpected error in video generation: {str(e)}"
                }
    
    def _generate_flashcards(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate flashcards with enhanced error handling"""
        prompt = data.get('prompt', '')
        num_cards = data.get('num_cards', 10)
        
        cache_key = f"flashcards_{get_content_hash(f'{prompt}_{num_cards}')}"
        cached_result = self.cache_manager.get('LLM_RESPONSE', cache_key)
        if cached_result:
            return cached_result
        
        with Timer("Flashcard generation"):
            try:
                # Generate structured content for flashcards
                flashcard_data, error = self.llm_service.generate_structured_content(
                    prompt, OperationMode.FLASHCARD
                )
                
                if error or not flashcard_data:
                    logger.error(f"Failed to generate flashcards: {error}")
                    return {
                        'success': False,
                        'error': error or "Failed to generate flashcards"
                    }
                
                # Extract flashcards from response
                flashcards = flashcard_data.get('flashcards', [])
                
                if not flashcards:
                    logger.error("LLM returned empty flashcards list")
                    return {
                        'success': False,
                        'error': "No flashcards were generated"
                    }
                
                result = {
                    'success': True,
                    'flashcards': flashcards,
                    'count': len(flashcards),
                    'topic': prompt,
                    'title': flashcard_data.get('title', 'Flashcards'),
                    'description': flashcard_data.get('description', '')
                }
                
                # Cache result
                self.cache_manager.put('LLM_RESPONSE', cache_key, result)
                return result
                
            except Exception as e:
                logger.error(f"Unexpected error in flashcard generation: {str(e)}")
                import traceback
                logger.error(traceback.format_exc())
                return {
                    'success': False,
                    'error': f"Unexpected error in flashcard generation: {str(e)}"
                }
    
    def _generate_practice_exam(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate practice exam with enhanced error handling"""
        prompt = data.get('prompt', '')
        num_questions = data.get('num_questions', 10)
        difficulty = data.get('difficulty', 'medium')
        
        cache_key = f"exam_{get_content_hash(f'{prompt}_{num_questions}_{difficulty}')}"
        cached_result = self.cache_manager.get('LLM_RESPONSE', cache_key)
        if cached_result:
            return cached_result
        
        with Timer("Practice exam generation"):
            try:
                # Generate structured content for practice exam
                logger.info(f"Generating practice exam for prompt: '{prompt[:100]}...' with {num_questions} questions, difficulty: {difficulty}")
                
                exam_data, error = self.llm_service.generate_structured_content(
                    prompt, OperationMode.PRACTICE_EXAM,
                    additional_context=f"Generate {num_questions} questions with {difficulty} difficulty."
                )
                
                logger.info(f"LLM response - Success: {exam_data is not None}, Error: {error}")
                if exam_data:
                    logger.info(f"Exam data keys: {list(exam_data.keys()) if isinstance(exam_data, dict) else 'Not a dict'}")
                
                if error or not exam_data:
                    logger.error(f"Failed to generate practice exam: {error}")
                    return {
                        'success': False,
                        'error': error or "Failed to generate practice exam"
                    }
                
                # Extract questions from response
                questions = exam_data.get('questions', [])
                logger.info(f"Extracted {len(questions)} questions from exam data")
                
                if not questions:
                    logger.error("LLM returned empty questions list")
                    logger.error(f"Full exam_data content: {exam_data}")
                    return {
                        'success': False,
                        'error': "No questions were generated"
                    }
                
                result = {
                    'success': True,
                    'questions': questions,
                    'question_count': len(questions),
                    'difficulty': difficulty,
                    'topic': prompt,
                    'exam_title': exam_data.get('title', 'Practice Exam'),
                    'description': exam_data.get('description', ''),
                    'passing_score_percentage': exam_data.get('passing_score_percentage', 70)
                }
                
                # Cache result
                self.cache_manager.put('LLM_RESPONSE', cache_key, result)
                return result
                
            except Exception as e:
                logger.error(f"Unexpected error in practice exam generation: {str(e)}")
                import traceback
                logger.error(traceback.format_exc())
                return {
                    'success': False,
                    'error': f"Unexpected error in practice exam generation: {str(e)}"
                }
    
    def _generate_voice(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate voice/audio content"""
        text = data.get('text', '')
        voice = data.get('voice', 'default')
        
        cache_key = f"voice_{get_content_hash(f'{text}_{voice}')}"
        cached_result = self.cache_manager.get('AUDIO', cache_key)
        if cached_result:
            return cached_result
        
        with Timer("Voice generation"):
            audio_result = self.media_processor.generate_audio(text, voice=voice)
            
            result = {
                'audio_path': str(audio_result.audio_path),
                'duration': audio_result.duration,
                'format': audio_result.format.value,
                'voice': voice
            }
            
            self.cache_manager.put('AUDIO', cache_key, result)
            return result
    
    def _generate_text(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate text content"""
        prompt = data.get('prompt', '')
        
        cache_key = f"text_{get_content_hash(prompt)}"
        cached_result = self.cache_manager.get('LLM_RESPONSE', cache_key)
        if cached_result:
            return cached_result
        
        with Timer("Text generation"):
            response = self.llm_service.generate_text_response(prompt)
            
            result = {
                'text': response,
                'prompt': prompt
            }
            
            self.cache_manager.put('LLM_RESPONSE', cache_key, result)
            return result
    
    def _process_single_request(self, req_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process a single request (for batch processing)"""
        mode = parse_mode_from_request(req_data)
        is_valid, validation_error = self.mode_manager.validate_mode_request(mode, req_data.get('prompt', ''))
        
        if not is_valid:
            raise ValueError(f"Validation failed: {validation_error}")
        
        return self._process_generation_request(mode, req_data)
    
    def _submit_async_task(self, mode, data: Dict[str, Any]):
        """Submit task to Celery for async processing"""
        if not self.celery:
            raise RuntimeError("Celery not available")
        
        # Define Celery task
        @self.celery.task(bind=True)
        def generate_content_task(self, mode_value, request_data):
            try:
                from operation_modes import OperationMode
                mode = OperationMode(mode_value)
                return self._process_generation_request(mode, request_data)
            except Exception as e:
                logger.error(f"Async task failed: {e}")
                raise
        
        return generate_content_task.delay(mode.value, data)
    
    def _estimate_processing_time(self, mode, data: Dict[str, Any]) -> int:
        """Estimate processing time in seconds"""
        from operation_modes import OperationMode
        
        estimates = {
            OperationMode.VIDEO: 60,  # 1 minute for video
            OperationMode.FLASHCARD: 10,  # 10 seconds for flashcards
            OperationMode.PRACTICE_EXAM: 15,  # 15 seconds for exam
            OperationMode.VOICE: 20,  # 20 seconds for voice
            OperationMode.TEXT: 5  # 5 seconds for text
        }
        
        return estimates.get(mode, 30)
    
    def _setup_background_tasks(self):
        """Setup background maintenance tasks"""
        import threading
        import time
        
        def cleanup_task():
            """Background cleanup task"""
            while True:
                try:
                    # Clean up old temporary files
                    cleanup_old_files(self.config.media.temp_dir, max_age_hours=1)
                    
                    # Clean up expired cache entries
                    self.cache_manager.cleanup_expired()
                    
                    # Clear old error logs
                    if len(self.error_handler.error_log) > 500:
                        self.error_handler.error_log = self.error_handler.error_log[-500:]
                    
                    logger.debug("Background cleanup completed")
                    
                except Exception as e:
                    logger.error(f"Background cleanup failed: {e}")
                
                # Sleep for 1 hour
                time.sleep(3600)
        
        # Start cleanup thread
        cleanup_thread = threading.Thread(target=cleanup_task, daemon=True)
        cleanup_thread.start()
        logger.info("Background cleanup task started")
    
    def run(self, host: str = '0.0.0.0', port: int = 5000, debug: bool = False):
        """Run the Flask application"""
        logger.info(f"Starting TutorGPT server on {host}:{port} (debug={debug})")
        self.app.run(host=host, port=port, debug=debug, threaded=True)

def create_app() -> Flask:
    """Factory function to create Flask app"""
    tutorgpt = TutorGPTApplication()
    return tutorgpt.app

def main():
    """Main entry point"""
    print("Starting main function")
    import argparse
    
    parser = argparse.ArgumentParser(description='TutorGPT - Educational AI Platform')
    parser.add_argument('--host', default='0.0.0.0', help='Host to bind to')
    parser.add_argument('--port', type=int, default=5000, help='Port to bind to')
    parser.add_argument('--debug', action='store_true', help='Enable debug mode')
    parser.add_argument('--config', help='Path to configuration file')
    
    args = parser.parse_args()
    
    # Load custom config if provided
    if args.config:
        os.environ['TUTORGPT_CONFIG_FILE'] = args.config
    
    try:
        # Create and run application
        print("Creating TutorGPTApplication instance")
        tutorgpt = TutorGPTApplication()
        print("Running TutorGPTApplication")
        tutorgpt.run(host=args.host, port=args.port, debug=args.debug)
        print("TutorGPTApplication finished running")
        
    except KeyboardInterrupt:
        logger.info("Application stopped by user")
    except Exception as e:
        logger.error(f"Application failed to start: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()