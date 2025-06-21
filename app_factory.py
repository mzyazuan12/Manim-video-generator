#!/usr/bin/env python3
"""
Enhanced Application Factory for TutorGPT

Provides a comprehensive application factory with dependency injection,
health checks, monitoring, and all quality improvements integrated.
"""

import os
import logging
from typing import Optional, Dict, Any
from flask import Flask, request, jsonify
from werkzeug.middleware.proxy_fix import ProxyFix

# Import all our enhanced components
from enhanced_config import EnhancedConfigManager
from dependency_container import ServiceContainer
from health_check import get_health_service, health_check_endpoint
from monitoring import get_monitoring_service
from validation import get_validator
from circuit_breaker import get_circuit_breaker_manager
from rate_limiter import get_rate_limiter
from feature_flags import get_feature_flag_manager
from interfaces import IHealthCheckable

# Import existing components
from config import Config
from llm_service import LLMService
from cache_manager import CacheManager
from error_handler import ErrorHandler
from operation_modes import OperationMode

logger = logging.getLogger(__name__)

class TutorGPTApplication:
    """Enhanced TutorGPT application with all quality improvements"""
    
    def __init__(self, config_path: Optional[str] = None, environment: str = "development"):
        self.config_path = config_path
        self.environment = environment
        self.app: Optional[Flask] = None
        self.container: Optional[ServiceContainer] = None
        self.config_manager: Optional[EnhancedConfigManager] = None
        
        # Initialize logging first
        self._setup_logging()
        
        logger.info(f"Initializing TutorGPT application in {environment} environment")
    
    def _setup_logging(self) -> None:
        """Setup enhanced logging configuration"""
        log_level = os.getenv('LOG_LEVEL', 'INFO').upper()
        log_format = os.getenv('LOG_FORMAT', 
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        
        logging.basicConfig(
            level=getattr(logging, log_level),
            format=log_format,
            handlers=[
                logging.StreamHandler(),
                logging.FileHandler('tutorgpt.log', mode='a')
            ]
        )
        
        # Set specific log levels for noisy libraries
        logging.getLogger('urllib3').setLevel(logging.WARNING)
        logging.getLogger('requests').setLevel(logging.WARNING)
    
    def create_app(self) -> Flask:
        """Create and configure the Flask application"""
        if self.app is not None:
            return self.app
        
        logger.info("Creating Flask application")
        
        # Create Flask app
        self.app = Flask(__name__)
        
        # Configure app
        self._configure_app()
        
        # Initialize services
        self._initialize_services()
        
        # Register middleware
        self._register_middleware()
        
        # Register routes
        self._register_routes()
        
        # Register error handlers
        self._register_error_handlers()
        
        # Register chat routes
        self._register_chat_routes()
        
        # Start background services
        self._start_background_services()
        
        logger.info("Flask application created successfully")
        return self.app
    
    def _configure_app(self) -> None:
        """Configure Flask application settings"""
        # Load enhanced configuration
        self.config_manager = EnhancedConfigManager(
            config_file=self.config_path,
            environment=self.environment
        )
        
        config_data = self.config_manager.get_all_config()
        
        # Set Flask configuration
        self.app.config.update({
            'SECRET_KEY': config_data.get('secret_key', os.urandom(32)),
            'DEBUG': config_data.get('debug', False),
            'TESTING': config_data.get('testing', False),
            'JSON_SORT_KEYS': False,
            'JSONIFY_PRETTYPRINT_REGULAR': config_data.get('debug', False),
            'MAX_CONTENT_LENGTH': config_data.get('max_content_length', 16 * 1024 * 1024),  # 16MB
        })
        
        # Configure proxy handling if behind reverse proxy
        if config_data.get('behind_proxy', False):
            self.app.wsgi_app = ProxyFix(
                self.app.wsgi_app,
                x_for=1,
                x_proto=1,
                x_host=1,
                x_prefix=1
            )
        
        logger.info(f"Application configured for {self.environment} environment")
    
    def _initialize_services(self) -> None:
        """Initialize all services with dependency injection"""
        logger.info("Initializing services")
        
        # Create service container
        self.container = ServiceContainer()
        
        # Register configuration
        self.container.register_singleton('config_manager', lambda: self.config_manager)
        self.container.register_singleton('config', lambda: Config())
        
        # Register core services
        self.container.register_singleton('error_handler', ErrorHandler)
        self.container.register_singleton('cache_manager', CacheManager)
        self.container.register_singleton('llm_service', LLMService)
        
        # Register chat service
        from chat_service import ChatService
        self.container.register_singleton('chat_service', lambda: ChatService(
            self.container.resolve('llm_service'),
            self.container.resolve('cache_manager')
        ))
        
        # Register enhanced services
        self.container.register_singleton('validator', get_validator)
        self.container.register_singleton('circuit_breaker_manager', get_circuit_breaker_manager)
        self.container.register_singleton('rate_limiter', get_rate_limiter)
        self.container.register_singleton('feature_flags', get_feature_flag_manager)
        self.container.register_singleton('monitoring', get_monitoring_service)
        self.container.register_singleton('health_service', get_health_service)
        
        # Register services with health service
        health_service = self.container.resolve('health_service')
        
        # Register components that implement IHealthCheckable
        for service_name in ['cache_manager', 'llm_service']:
            try:
                service = self.container.resolve(service_name)
                if isinstance(service, IHealthCheckable):
                    health_service.register_component(service, service_name, 'core')
            except Exception as e:
                logger.warning(f"Could not register {service_name} for health checks: {e}")
        
        # Make container available to app
        self.app.container = self.container
        
        logger.info("Services initialized successfully")
    
    def _register_middleware(self) -> None:
        """Register middleware for request processing"""
        logger.info("Registering middleware")
        
        @self.app.before_request
        def before_request():
            """Process request before handling"""
            # Start request timing
            request.start_time = time.time()
            
            # Log request
            logger.info(f"{request.method} {request.path} from {request.remote_addr}")
            
            # Rate limiting
            rate_limiter = self.container.resolve('rate_limiter')
            if not rate_limiter.is_allowed(request.remote_addr, request.endpoint):
                return jsonify({
                    'error': 'Rate limit exceeded',
                    'message': 'Too many requests. Please try again later.'
                }), 429
            
            # Feature flag checks
            feature_flags = self.container.resolve('feature_flags')
            
            # Check if endpoint is enabled
            endpoint_feature = f"endpoint_{request.endpoint}"
            if not feature_flags.is_enabled(endpoint_feature, request.remote_addr):
                return jsonify({
                    'error': 'Feature not available',
                    'message': 'This feature is currently disabled.'
                }), 503
        
        @self.app.after_request
        def after_request(response):
            """Process response after handling"""
            # Calculate request duration
            if hasattr(request, 'start_time'):
                duration = time.time() - request.start_time
                
                # Record metrics
                monitoring = self.container.resolve('monitoring')
                monitoring.record_request(
                    method=request.method,
                    endpoint=request.endpoint or 'unknown',
                    status_code=response.status_code,
                    duration=duration
                )
                
                # Add timing header
                response.headers['X-Response-Time'] = f"{duration:.3f}s"
            
            # Add security headers
            response.headers.update({
                'X-Content-Type-Options': 'nosniff',
                'X-Frame-Options': 'DENY',
                'X-XSS-Protection': '1; mode=block',
                'Strict-Transport-Security': 'max-age=31536000; includeSubDomains',
                'Content-Security-Policy': "default-src 'self'"
            })
            
            return response
        
        logger.info("Middleware registered successfully")
    
    def _register_routes(self) -> None:
        """Register application routes"""
        logger.info("Registering routes")
        
        # Health check endpoint
        @self.app.route('/health', methods=['GET'])
        @health_check_endpoint
        def health_check():
            """Health check endpoint"""
            pass  # Decorator handles the logic
        
        # Detailed health endpoint
        @self.app.route('/health/detailed', methods=['GET'])
        def detailed_health():
            """Detailed health information"""
            health_service = self.container.resolve('health_service')
            return jsonify(health_service.get_statistics())
        
        # Metrics endpoint
        @self.app.route('/metrics', methods=['GET'])
        def metrics():
            """Application metrics"""
            monitoring = self.container.resolve('monitoring')
            return jsonify(monitoring.get_metrics())
        
        # Configuration endpoint (admin only)
        @self.app.route('/admin/config', methods=['GET'])
        def admin_config():
            """Get current configuration (admin only)"""
            # In production, add proper authentication
            if not self.app.config.get('DEBUG', False):
                return jsonify({'error': 'Not available in production'}), 403
            
            return jsonify(self.config_manager.get_all_config())
        
        # Feature flags endpoint
        @self.app.route('/admin/features', methods=['GET'])
        def admin_features():
            """Get feature flag status"""
            feature_flags = self.container.resolve('feature_flags')
            return jsonify({
                'flags': feature_flags.get_all_flags(),
                'user_id': request.args.get('user_id', 'anonymous')
            })
        
        # Import and register existing routes
        self._register_api_routes()
        
        logger.info("Routes registered successfully")
    
    def _register_api_routes(self) -> None:
        """Register main API routes"""
        from rate_limiter import rate_limit
        from circuit_breaker import circuit_breaker
        from validation import validate_request
        import time
        
        @self.app.route('/api/generate', methods=['POST'])
        @rate_limit('api_generate')
        @circuit_breaker('llm_service')
        @validate_request({
            'type': 'object',
            'properties': {
                'prompt': {'type': 'string', 'minLength': 1, 'maxLength': 10000},
                'mode': {'type': 'string', 'enum': ['text', 'video', 'audio']},
                'options': {'type': 'object'}
            },
            'required': ['prompt', 'mode']
        })
        def generate_content():
            """Generate content using LLM"""
            try:
                data = request.get_json()
                
                # Get services
                llm_service = self.container.resolve('llm_service')
                monitoring = self.container.resolve('monitoring')
                
                # Determine operation mode
                mode_map = {
                    'text': OperationMode.TEXT,
                    'video': OperationMode.VIDEO,
                    'audio': OperationMode.AUDIO
                }
                
                operation_mode = mode_map.get(data['mode'], OperationMode.TEXT)
                
                # Record generation attempt
                monitoring.record_generation_attempt(data['mode'])
                
                start_time = time.time()
                
                # Generate content
                result = llm_service.generate_structured_content(
                    prompt=data['prompt'],
                    mode=operation_mode,
                    **data.get('options', {})
                )
                
                duration = time.time() - start_time
                
                # Record success
                monitoring.record_generation_success(data['mode'], duration)
                
                return jsonify({
                    'success': True,
                    'result': result,
                    'mode': data['mode'],
                    'duration': duration
                })
                
            except Exception as e:
                # Record failure
                monitoring = self.container.resolve('monitoring')
                monitoring.record_generation_failure(data.get('mode', 'unknown'), str(e))
                
                error_handler = self.container.resolve('error_handler')
                return error_handler.handle_error(e)
        
        @self.app.route('/api/chat', methods=['POST'])
        @rate_limit('api_chat')
        @circuit_breaker('llm_service')
        @validate_request({
            'type': 'object',
            'properties': {
                'message': {'type': 'string', 'minLength': 1, 'maxLength': 5000},
                'context': {'type': 'array', 'items': {'type': 'object'}},
                'options': {'type': 'object'}
            },
            'required': ['message']
        })
        def chat():
            """Chat endpoint"""
            try:
                data = request.get_json()
                
                # Get services
                llm_service = self.container.resolve('llm_service')
                monitoring = self.container.resolve('monitoring')
                
                # Record chat attempt
                monitoring.record_generation_attempt('chat')
                
                start_time = time.time()
                
                # Process chat
                response = llm_service.generate_structured_content(
                    prompt=data['message'],
                    mode=OperationMode.TEXT,
                    context=data.get('context', []),
                    **data.get('options', {})
                )
                
                duration = time.time() - start_time
                
                # Record success
                monitoring.record_generation_success('chat', duration)
                
                return jsonify({
                    'success': True,
                    'response': response,
                    'duration': duration
                })
                
            except Exception as e:
                # Record failure
                monitoring = self.container.resolve('monitoring')
                monitoring.record_generation_failure('chat', str(e))
                
                error_handler = self.container.resolve('error_handler')
                return error_handler.handle_error(e)
                
    def _register_chat_routes(self) -> None:
        """Register chat-related routes"""
        from flask import request, jsonify
        from rate_limiter import rate_limit
        from circuit_breaker import circuit_breaker
        from validation import validate_request
        
        # Get chat service
        chat_service = self.container.resolve('chat_service')
        
        # Create chat session endpoint
        @self.app.route('/api/chat/sessions', methods=['POST'])
        @rate_limit('api_chat_sessions')
        def create_chat_session():
            data = request.get_json() or {}
            user_id = data.get('user_id')
            
            session = chat_service.create_session(user_id)
            
            return jsonify({
                'success': True,
                'session_id': session.session_id,
                'created_at': session.created_at.isoformat(),
                'messages': session.get_history()
            })
        
        # List chat sessions endpoint
        @self.app.route('/api/chat/sessions', methods=['GET'])
        @rate_limit('api_chat_sessions_list')
        def list_chat_sessions():
            user_id = request.args.get('user_id')
            sessions = chat_service.get_session_list(user_id)
            
            return jsonify({
                'success': True,
                'sessions': sessions,
                'count': len(sessions)
            })
        
        # Get chat session details endpoint
        @self.app.route('/api/chat/sessions/<session_id>', methods=['GET'])
        @rate_limit('api_chat_session_get')
        def get_chat_session(session_id):
            session = chat_service.get_session(session_id)
            if not session:
                return jsonify({
                    'success': False,
                    'error': f"Chat session not found: {session_id}"
                }), 404
            
            return jsonify({
                'success': True,
                'session': session.to_dict()
            })
        
        # Delete chat session endpoint
        @self.app.route('/api/chat/sessions/<session_id>', methods=['DELETE'])
        @rate_limit('api_chat_session_delete')
        def delete_chat_session(session_id):
            success = chat_service.delete_session(session_id)
            if not success:
                return jsonify({
                    'success': False,
                    'error': f"Chat session not found: {session_id}"
                }), 404
            
            return jsonify({
                'success': True,
                'message': f"Session {session_id} deleted"
            })
        
        # Send chat message endpoint
        @self.app.route('/api/chat', methods=['POST'])
        @rate_limit('api_chat_message')
        @circuit_breaker('llm_service')
        @validate_request('chat_message')
        def send_chat_message():
            data = request.get_json()
            if not data:
                return jsonify({
                    'success': False,
                    'error': "No JSON data provided"
                }), 400
            
            session_id = data.get('session_id')
            message = data.get('message')
            
            # Check if session exists
            session = chat_service.get_session(session_id)
            if not session:
                return jsonify({
                    'success': False,
                    'error': f"Chat session not found: {session_id}"
                }), 404
            
            # Send message and get response
            ai_message, error = chat_service.send_message(session_id, message)
            
            if error:
                return jsonify({
                    'success': False,
                    'error': f"Error generating response: {error}"
                }), 500
            
            return jsonify({
                'success': True,
                'message': ai_message.to_dict(),
                'session_id': session_id
            })
    
    def _register_error_handlers(self) -> None:
        """Register error handlers"""
        logger.info("Registering error handlers")
        
        @self.app.errorhandler(404)
        def not_found(error):
            return jsonify({
                'error': 'Not Found',
                'message': 'The requested resource was not found.',
                'status_code': 404
            }), 404
        
        @self.app.errorhandler(500)
        def internal_error(error):
            logger.error(f"Internal server error: {error}")
            return jsonify({
                'error': 'Internal Server Error',
                'message': 'An unexpected error occurred.',
                'status_code': 500
            }), 500
        
        @self.app.errorhandler(429)
        def rate_limit_exceeded(error):
            return jsonify({
                'error': 'Rate Limit Exceeded',
                'message': 'Too many requests. Please try again later.',
                'status_code': 429
            }), 429
        
        @self.app.errorhandler(503)
        def service_unavailable(error):
            return jsonify({
                'error': 'Service Unavailable',
                'message': 'The service is temporarily unavailable.',
                'status_code': 503
            }), 503
        
        logger.info("Error handlers registered successfully")
    
    def _start_background_services(self) -> None:
        """Start background services"""
        logger.info("Starting background services")
        
        # Start health monitoring
        health_service = self.container.resolve('health_service')
        health_service.start_monitoring(interval=30.0)
        
        # Start metrics collection
        monitoring = self.container.resolve('monitoring')
        monitoring.start_collection()
        
        logger.info("Background services started")
    
    def shutdown(self) -> None:
        """Graceful shutdown"""
        logger.info("Shutting down application")
        
        if self.container:
            # Stop background services
            try:
                health_service = self.container.resolve('health_service')
                health_service.stop_monitoring()
            except Exception as e:
                logger.error(f"Error stopping health service: {e}")
            
            try:
                monitoring = self.container.resolve('monitoring')
                monitoring.stop_collection()
            except Exception as e:
                logger.error(f"Error stopping monitoring: {e}")
        
        logger.info("Application shutdown complete")

def create_app(config_path: Optional[str] = None, environment: str = "development") -> Flask:
    """Application factory function"""
    app_instance = TutorGPTApplication(config_path, environment)
    return app_instance.create_app()

# For development
if __name__ == '__main__':
    import time
    
    app = create_app(environment="development")
    
    try:
        app.run(
            host='0.0.0.0',
            port=5000,
            debug=True,
            threaded=True
        )
    except KeyboardInterrupt:
        logger.info("Received shutdown signal")
        if hasattr(app, 'container'):
            app_instance = TutorGPTApplication()
            app_instance.shutdown()