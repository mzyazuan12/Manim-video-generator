#!/usr/bin/env python3
"""
LLM Service for TutorGPT

Centralized LLM interaction handling with retry logic, error handling,
response validation, and model management.
"""

import json
import re
import time
import logging
from typing import Dict, Any, Optional, List, Union, Tuple
from dataclasses import dataclass
from enum import Enum
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from config import get_config
from operation_modes import OperationMode, get_mode_manager
from utils import Timer

logger = logging.getLogger(__name__)

class LLMProvider(Enum):
    """Supported LLM providers"""
    OPENROUTER = "openrouter"
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    LOCAL = "local"

@dataclass
class LLMRequest:
    """LLM request configuration"""
    prompt: str
    mode: OperationMode
    language: str = 'en'
    model: Optional[str] = None
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    system_prompt: Optional[str] = None
    additional_context: Optional[str] = None
    image_data: Optional[str] = None
    
    def __post_init__(self):
        if not self.prompt.strip():
            raise ValueError("Prompt cannot be empty")
        
        # Set defaults from mode configuration
        mode_manager = get_mode_manager()
        config = mode_manager.get_mode_config(self.mode)
        
        if self.temperature is None:
            self.temperature = config.temperature
        if self.max_tokens is None:
            self.max_tokens = config.max_tokens
        if self.system_prompt is None:
            self.system_prompt = mode_manager.get_system_prompt(self.mode)

@dataclass
class LLMResponse:
    """LLM response container"""
    content: str
    raw_response: Dict[str, Any]
    model_used: str
    tokens_used: Optional[int] = None
    processing_time: float = 0.0
    success: bool = True
    error_message: Optional[str] = None
    retry_count: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            'content': self.content,
            'model_used': self.model_used,
            'tokens_used': self.tokens_used,
            'processing_time': self.processing_time,
            'success': self.success,
            'error_message': self.error_message,
            'retry_count': self.retry_count
        }

class JSONCleaner:
    """Utility class for cleaning and parsing JSON responses"""
    
    @staticmethod
    def sanitize_llm_json_output(raw_output: str) -> str:
        """
        Cleans up a raw string from an LLM that is meant to be JSON but
        contains markdown code blocks within JSON values.
        """
        if not raw_output:
            return raw_output
            
        # Handle the specific case where manim_code contains markdown python blocks
        # Pattern to find python markdown block within the "manim_code" value
        pattern = re.compile(r'("manim_code":\s*)"```python\n([\s\S]*?)\n```"', re.DOTALL)
        
        def replace_with_json_string(match):
            # The first group is "manim_code": 
            # The second group is the actual Python code
            code_block = match.group(2)
            
            # Escape the code block properly for JSON
            json_compatible_code = json.dumps(code_block)
            
            # Reconstruct the valid JSON part
            return f'{match.group(1)}{json_compatible_code}'
        
        # Perform the substitution
        cleaned_output = pattern.sub(replace_with_json_string, raw_output)
        
        # Also handle other common markdown blocks in JSON values
        # Pattern for any field containing markdown code blocks
        general_pattern = re.compile(r'("[^"]+":\s*)"```[a-zA-Z]*\n([\s\S]*?)\n```"', re.DOTALL)
        cleaned_output = general_pattern.sub(replace_with_json_string, cleaned_output)
        
        # Remove trailing commas in JSON objects and arrays
        cleaned_output = re.sub(r',\s*}', '}', cleaned_output)
        cleaned_output = re.sub(r',\s*]', ']', cleaned_output)
        
        return cleaned_output
    
    @staticmethod
    def clean_json_string(text: str) -> str:
        """Clean JSON string by removing common formatting issues"""
        if not text:
            return text
        
        # First try to sanitize LLM-specific issues
        text = JSONCleaner.sanitize_llm_json_output(text)
        
        # Remove markdown code blocks
        text = re.sub(r'```(?:json)?\s*', '', text)
        text = re.sub(r'```\s*$', '', text)
        
        # Remove leading/trailing whitespace
        text = text.strip()
        
        # Find JSON object boundaries
        start_idx = text.find('{')
        end_idx = text.rfind('}')
        
        if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
            text = text[start_idx:end_idx + 1]
        
        # Fix common JSON issues
        text = re.sub(r',\s*}', '}', text)  # Remove trailing commas
        text = re.sub(r',\s*]', ']', text)   # Remove trailing commas in arrays
        
        # Fix unescaped quotes in strings
        text = JSONCleaner._fix_unescaped_quotes(text)
        
        return text
    
    @staticmethod
    def _fix_unescaped_quotes(text: str) -> str:
        """Fix unescaped quotes in JSON strings"""
        # This is a simplified fix - a full implementation would need proper parsing
        # For now, we'll handle the most common cases
        
        # Fix quotes in string values (basic approach)
        def fix_string_quotes(match):
            content = match.group(1)
            # Escape unescaped quotes
            content = content.replace('\\"', '___ESCAPED_QUOTE___')
            content = content.replace('"', '\\"')
            content = content.replace('___ESCAPED_QUOTE___', '\\"')
            return f'"{content}"'
        
        # Apply to string values (simplified pattern)
        text = re.sub(r'"([^"]*(?:\\.[^"]*)*?)"', fix_string_quotes, text)
        
        return text
    
    @staticmethod
    def parse_json_response(text: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Parse JSON response with enhanced error handling"""
        if not text:
            return None, "Empty text"
        
        # Trim whitespace
        text = text.strip()
        if not text:
            return None, "Empty text (whitespace only)"
        
        # Try parsing as-is first
        try:
            return json.loads(text), None
        except json.JSONDecodeError:
            pass
        
        # Try cleaning and parsing
        try:
            cleaned = JSONCleaner.clean_json_string(text)
            return json.loads(cleaned), None
        except json.JSONDecodeError as e:
            # Try more aggressive cleaning for common issues
            try:
                # Replace single quotes with double quotes (common LLM mistake)
                if "'" in text and '"' not in text:
                    alt_text = text.replace("'", '"')
                    return json.loads(alt_text), None
                
                # Try to fix missing quotes around keys
                if re.search(r'\{\s*\w+\s*:', text):
                    fixed_text = re.sub(r'(\{|,)\s*(\w+)\s*:', r'\1"\2":', text)
                    return json.loads(fixed_text), None
                
                return None, f"JSON parsing error: {str(e)}"
            except json.JSONDecodeError:
                return None, f"JSON parsing error: {str(e)}"
    
    @staticmethod
    def extract_json_from_text(text: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Extract JSON object from mixed text content with enhanced pattern matching"""
        if not text:
            return None, "Empty text"
        
        # Log the first part of the text for debugging
        logger.debug(f"Attempting to extract JSON from text: {text[:100]}...")
        
        # First, try to handle markdown code blocks specifically
        # Look for ```json blocks and extract content
        markdown_json_pattern = r'```json\s*\n?([\s\S]*?)\n?```'
        markdown_match = re.search(markdown_json_pattern, text, re.DOTALL)
        if markdown_match:
            json_content = markdown_match.group(1).strip()
            result, error = JSONCleaner.parse_json_response(json_content)
            if result is not None:
                return result, None
        
        # Look for JSON object patterns (ordered by specificity)
        json_patterns = [
            # Code blocks with json tag (more flexible)
            r'```json\s*([\s\S]*?)```',
            # Any code blocks
            r'```(?:[a-z]*)?\s*({[\s\S]*?})\s*```',
            # JSON with proper opening/closing and a key
            r'({\s*"[^"]+"\s*:[\s\S]*?})',
            # JSON-like structures with single quotes
            r"({\s*'[^']+\s*:[\s\S]*?})",
            # Any JSON-like structure
            r'({[\s\S]*?})',
            # Last resort - find anything between braces
            r'({.*?})'
        ]
        
        for pattern in json_patterns:
            try:
                matches = re.findall(pattern, text, re.DOTALL)
                for match in matches:
                    # For the first pattern (markdown json), the match might not have braces
                    # so we need to handle it differently
                    if pattern == r'```json\s*([\s\S]*?)```':
                        # This is markdown content, might not have braces
                        match_content = match.strip()
                        if not match_content.startswith('{'):
                            # Try to find JSON within the content
                            json_start = match_content.find('{')
                            json_end = match_content.rfind('}') + 1
                            if json_start != -1 and json_end > json_start:
                                match_content = match_content[json_start:json_end]
                        result, error = JSONCleaner.parse_json_response(match_content)
                    else:
                        # Try to parse each match normally
                        result, error = JSONCleaner.parse_json_response(match)
                    
                    if result is not None:
                        return result, None
            except Exception as e:
                logger.warning(f"Error in regex pattern {pattern}: {str(e)}")
                continue
        
        # If no JSON found, try to extract just the content between the first { and last }
        try:
            start_idx = text.find('{')
            end_idx = text.rfind('}')
            if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                potential_json = text[start_idx:end_idx + 1]
                result, error = JSONCleaner.parse_json_response(potential_json)
                if result is not None:
                    return result, None
        except Exception as e:
            logger.warning(f"Error in last-resort JSON extraction: {str(e)}")
        
        return None, "No valid JSON found in text"

class LLMService:
    """Centralized LLM service for all AI interactions"""
    
    def __init__(self, provider: LLMProvider = LLMProvider.OPENROUTER):
        self.config = get_config()
        self.provider = provider
        self.mode_manager = get_mode_manager()
        
        # Setup HTTP session with retry logic
        self.session = requests.Session()
        retry_strategy = Retry(
            total=self.config.api.max_retries,
            backoff_factor=self.config.api.retry_delay,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["POST"]
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        
        # Model fallback chain
        self.model_chain = [self.config.api.default_model] + self.config.api.fallback_models
        
        logger.info(f"LLM Service initialized with provider: {provider.value}")
    
    def generate_content(self, request: LLMRequest) -> LLMResponse:
        """Generate content using LLM with retry logic and fallbacks"""
        start_time = time.time()
        
        # Validate request
        valid, error = self.mode_manager.validate_mode_request(
            request.mode, request.prompt
        )
        if not valid:
            return LLMResponse(
                content="",
                raw_response={},
                model_used="",
                success=False,
                error_message=error,
                processing_time=time.time() - start_time
            )
        
        # Try each model in the fallback chain
        last_error = None
        for attempt, model in enumerate(self.model_chain):
            try:
                logger.info(f"Attempting generation with model: {model} (attempt {attempt + 1})")
                
                response = self._make_llm_request(request, model)
                response.retry_count = attempt
                response.processing_time = time.time() - start_time
                
                if response.success:
                    logger.info(f"Successfully generated content with {model}")
                    return response
                else:
                    last_error = response.error_message
                    logger.warning(f"Model {model} failed: {last_error}")
                    
            except Exception as e:
                last_error = str(e)
                logger.error(f"Exception with model {model}: {last_error}")
                continue
        
        # All models failed, return fallback
        logger.error(f"All models failed, using fallback response")
        fallback_content = self.mode_manager.get_fallback_response(request.mode, request.language)
        
        return LLMResponse(
            content=json.dumps(fallback_content) if isinstance(fallback_content, dict) else str(fallback_content),
            raw_response={"fallback": True},
            model_used="fallback",
            success=False,
            error_message=f"All models failed. Last error: {last_error}",
            processing_time=time.time() - start_time,
            retry_count=len(self.model_chain)
        )
    
    def _make_llm_request(self, request: LLMRequest, model: str) -> LLMResponse:
        """Make actual LLM API request"""
        if self.provider == LLMProvider.OPENROUTER:
            return self._make_openrouter_request(request, model)
        else:
            raise NotImplementedError(f"Provider {self.provider.value} not implemented")
    
    def _make_openrouter_request(self, request: LLMRequest, model: str) -> LLMResponse:
        """Make request to OpenRouter API"""
        headers = {
            "Authorization": f"Bearer {self.config.api.openrouter_api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://tutorgpt.ai",
            "X-Title": "TutorGPT"
        }
        
        # Build messages
        messages = []
        
        # Add system prompt
        if request.system_prompt:
            messages.append({
                "role": "system",
                "content": request.system_prompt
            })
        
        # Build user message
        user_content = request.prompt
        if request.additional_context:
            user_content = f"{request.additional_context}\n\n{user_content}"
        
        # Handle image data for vision models
        if request.image_data and "vision" in model.lower():
            messages.append({
                "role": "user",
                "content": [
                    {"type": "text", "text": user_content},
                    {"type": "image_url", "image_url": {"url": request.image_data}}
                ]
            })
        else:
            messages.append({
                "role": "user",
                "content": user_content
            })
        
        # Build request payload
        payload = {
            "model": model,
            "messages": messages,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens
        }
        
        # Remove None values
        payload = {k: v for k, v in payload.items() if v is not None}
        
        try:
            response = self.session.post(
                self.config.api.openrouter_base_url,
                headers=headers,
                json=payload,
                timeout=self.config.api.request_timeout
            )
            
            response.raise_for_status()
            response_data = response.json()
            
            # Extract content
            content = response_data.get('choices', [{}])[0].get('message', {}).get('content', '')
            
            # Get token usage
            usage = response_data.get('usage', {})
            tokens_used = usage.get('total_tokens')
            
            return LLMResponse(
                content=content,
                raw_response=response_data,
                model_used=model,
                tokens_used=tokens_used,
                success=True
            )
            
        except requests.exceptions.RequestException as e:
            return LLMResponse(
                content="",
                raw_response={},
                model_used=model,
                success=False,
                error_message=f"Request error: {str(e)}"
            )
        except (KeyError, IndexError) as e:
            return LLMResponse(
                content="",
                raw_response=response_data if 'response_data' in locals() else {},
                model_used=model,
                success=False,
                error_message=f"Response parsing error: {str(e)}"
            )
    
    def parse_structured_response(self, response: LLMResponse, mode: OperationMode) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Parse and validate structured response for a specific mode"""
        if not response.success:
            return None, response.error_message
        
        # Check for empty response content
        if not response.content or response.content.strip() == "":
            logger.error("Received empty response from LLM")
            return None, "Empty response received from LLM"
        
        # Try to parse JSON from response
        parsed_json, parse_error = JSONCleaner.parse_json_response(response.content)
        
        if parsed_json is None:
            # Try to extract JSON from mixed content
            parsed_json, parse_error = JSONCleaner.extract_json_from_text(response.content)
        
        if parsed_json is None:
            # Log more detailed information for debugging
            logger.error(f"Failed to parse JSON response: {parse_error}")
            logger.error(f"Response content (first 200 chars): {response.content[:200]}...")
            logger.error(f"Response content (last 200 chars): ...{response.content[-200:]}")
            
            # Check if response looks like it contains JSON but wrapped in markdown
            if '```json' in response.content and '```' in response.content:
                logger.error("Response appears to contain JSON in markdown format but extraction failed")
            
            return None, f"Failed to parse JSON response: {parse_error}"
        
        # Validate response format
        valid, validation_error = self.mode_manager.validate_response(mode, parsed_json)
        if not valid:
            logger.error(f"Response validation failed: {validation_error}")
            return None, f"Response validation failed: {validation_error}"
        
        # Transform response if needed
        transformed_response = self.mode_manager.transform_response(mode, parsed_json)
        
        return transformed_response, None
    
    def generate_text_response(self, prompt: str, language: str = 'en', **kwargs) -> str:
        """Generate simple text response (for chat/voice modes)"""
        request = LLMRequest(
            prompt=prompt,
            mode=OperationMode.TEXT,
            language=language,
            **kwargs
        )
        
        response = self.generate_content(request)
        
        if response.success:
            return response.content
        else:
            fallback = self.mode_manager.get_fallback_response(OperationMode.TEXT, language)
            return fallback.get('response', 'I apologize, but I encountered an error.')
    
    def generate_voice_response(self, prompt: str, language: str = 'en', **kwargs) -> str:
        """Generate concise response for voice interactions"""
        request = LLMRequest(
            prompt=prompt,
            mode=OperationMode.VOICE,
            language=language,
            **kwargs
        )
        
        response = self.generate_content(request)
        
        if response.success:
            # Ensure response is concise for voice
            content = response.content.strip()
            if len(content) > 500:  # Truncate if too long
                content = content[:497] + "..."
            return content
        else:
            fallback = self.mode_manager.get_fallback_response(OperationMode.VOICE, language)
            return fallback.get('response', 'Sorry, I had trouble generating a response.')
    
    def generate_structured_content(self, prompt: str, mode: OperationMode, language: str = 'en', **kwargs) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Generate structured content (video, flashcard, practice exam) with retry logic"""
        max_retries = 3  # Maximum number of retries
        base_delay = 1    # Base delay in seconds
        
        for attempt in range(max_retries):
            try:
                request = LLMRequest(
                    prompt=prompt,
                    mode=mode,
                    language=language,
                    **kwargs
                )
                
                response = self.generate_content(request)
                content, error = self.parse_structured_response(response, mode)
                
                # If we got valid content or a non-empty response error, return it
                if content is not None or (error and "Empty response" not in error):
                    return content, error
                
                # If we got an empty response, log and retry
                if error and "Empty response" in error:
                    logger.warning(f"Attempt {attempt+1}/{max_retries}: Received empty response, retrying...")
                    logger.warning(f"Raw response success: {response.success}, content length: {len(response.content) if response.content else 0}")
                    
                    # Exponential backoff
                    delay = base_delay * (2 ** attempt)
                    time.sleep(delay)
                    continue
                    
                # For other errors, return immediately
                return content, error
                
            except Exception as e:
                logger.error(f"Exception in generate_structured_content (attempt {attempt+1}): {str(e)}")
                if attempt == max_retries - 1:  # Last attempt
                    return None, f"Failed after {max_retries} attempts: {str(e)}"
                
                # Exponential backoff
                delay = base_delay * (2 ** attempt)
                time.sleep(delay)
        
        # If we've exhausted all retries
        return None, f"Failed to generate structured content after {max_retries} attempts"
        
    def generate_chat_response(self, message: str, conversation_history: List[Dict[str, str]] = None) -> str:
        """Generate a response in a chat conversation
        
        Args:
            message: The user's message
            conversation_history: List of previous messages in the format [{'role': 'user'|'assistant'|'system', 'content': 'message'}]
            
        Returns:
            The assistant's response as a string
        """
        try:
            # Prepare conversation context
            if conversation_history is None:
                conversation_history = []
                
            # Add system message if not present
            if not any(msg.get('role') == 'system' for msg in conversation_history):
                conversation_history.insert(0, {
                    'role': 'system',
                    'content': 'You are TutorGPT, an educational AI assistant designed to help students learn.'
                })
            
            # Add user message
            conversation_history.append({
                'role': 'user',
                'content': message
            })
            
            # Format conversation for the model
            formatted_prompt = self._format_chat_prompt(conversation_history)
            
            # Generate response
            with Timer("Chat response generation"):
                llm_request = LLMRequest(
                    prompt=formatted_prompt,
                    mode=OperationMode.TEXT,
                    language='en',
                    max_tokens=1000
                )
                llm_response = self.generate_content(llm_request)
                
                if llm_response.success:
                    return llm_response.content
                else:
                    return f"I'm sorry, I encountered an error: {llm_response.error_message}"
            
        except Exception as e:
            logger.error(f"Error generating chat response: {e}")
            return f"I'm sorry, I encountered an error: {str(e)}"
    
    def _format_chat_prompt(self, conversation: List[Dict[str, str]]) -> str:
        """Format a conversation history into a prompt for the LLM"""
        formatted_messages = []
        
        for msg in conversation:
            role = msg.get('role', 'user')
            content = msg.get('content', '')
            
            if role == 'system':
                formatted_messages.append(f"System: {content}\n")
            elif role == 'user':
                formatted_messages.append(f"User: {content}\n")
            elif role == 'assistant':
                formatted_messages.append(f"Assistant: {content}\n")
        
        # Add final assistant prompt
        formatted_messages.append("Assistant: ")
        
        return '\n'.join(formatted_messages)
    
    def test_connection(self) -> Tuple[bool, Optional[str]]:
        """Test LLM service connection"""
        try:
            test_request = LLMRequest(
                prompt="Hello, this is a test.",
                mode=OperationMode.TEXT,
                max_tokens=10
            )
            
            response = self.generate_content(test_request)
            return response.success, response.error_message
            
        except Exception as e:
            return False, str(e)
    
    def get_available_models(self) -> List[str]:
        """Get list of available models"""
        return self.model_chain.copy()
    
    def get_service_stats(self) -> Dict[str, Any]:
        """Get service statistics"""
        return {
            'provider': self.provider.value,
            'available_models': self.get_available_models(),
            'default_model': self.config.api.default_model,
            'max_retries': self.config.api.max_retries,
            'request_timeout': self.config.api.request_timeout
        }

# Global LLM service instance
_llm_service_instance = None

def get_llm_service() -> LLMService:
    """Get global LLM service instance (singleton pattern)"""
    global _llm_service_instance
    if _llm_service_instance is None:
        _llm_service_instance = LLMService()
    return _llm_service_instance

def reload_llm_service() -> LLMService:
    """Reload LLM service (useful for testing)"""
    global _llm_service_instance
    _llm_service_instance = None
    return get_llm_service()

# Utility functions for backward compatibility
def generate_manim_code(prompt: str, language: str = 'en', **kwargs) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Generate Manim code (backward compatibility)"""
    service = get_llm_service()
    return service.generate_structured_content(prompt, OperationMode.VIDEO, language, **kwargs)

def generate_flashcards(prompt: str, language: str = 'en', **kwargs) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Generate flashcards (backward compatibility)"""
    service = get_llm_service()
    return service.generate_structured_content(prompt, OperationMode.FLASHCARD, language, **kwargs)

def generate_practice_exam(prompt: str, language: str = 'en', **kwargs) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Generate practice exam (backward compatibility)"""
    service = get_llm_service()
    return service.generate_structured_content(prompt, OperationMode.PRACTICE_EXAM, language, **kwargs)

if __name__ == '__main__':
    # Example usage and testing
    import logging
    logging.basicConfig(level=logging.INFO)
    
    service = get_llm_service()
    
    # Test connection
    connected, error = service.test_connection()
    print(f"Connection test: {'✓' if connected else '✗'}")
    if error:
        print(f"Error: {error}")
    
    # Test text generation
    text_response = service.generate_text_response("What is Python?")
    print(f"\nText response: {text_response[:100]}...")
    
    # Test structured generation
    flashcards, error = service.generate_structured_content(
        "Python basics", 
        OperationMode.FLASHCARD
    )
    if flashcards:
        print(f"\nGenerated {len(flashcards.get('flashcards', []))} flashcards")
    else:
        print(f"\nFlashcard generation failed: {error}")
    
    # Test JSON cleaning
    dirty_json = '```json\n{"test": "value with "quotes"", "number": 42,}\n```'
    cleaned, error = JSONCleaner.parse_json_response(dirty_json)
    print(f"\nJSON cleaning test: {'✓' if cleaned else '✗'}")
    if cleaned:
        print(f"Cleaned: {cleaned}")
    else:
        print(f"Error: {error}")