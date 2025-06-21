#!/usr/bin/env python3
"""
Operation Modes for TutorGPT

Centralized handling of different operation modes with validation,
mode-specific configurations, and utilities.
"""

from enum import Enum
from dataclasses import dataclass
from typing import Dict, List, Optional, Any, Union
import json

class OperationMode(Enum):
    """Supported operation modes"""
    VIDEO = "video"
    FLASHCARD = "flashcard"
    PRACTICE_EXAM = "practice_exam"
    TEXT = "text"
    VOICE = "voice"
    
    @classmethod
    def from_string(cls, mode_str: str) -> 'OperationMode':
        """Convert string to OperationMode with validation"""
        if not mode_str:
            return cls.TEXT
        
        mode_str = mode_str.lower().strip()
        
        # Handle common variations
        mode_mapping = {
            'video': cls.VIDEO,
            'flashcard': cls.FLASHCARD,
            'flashcards': cls.FLASHCARD,
            'practice_exam': cls.PRACTICE_EXAM,
            'practice-exam': cls.PRACTICE_EXAM,
            'exam': cls.PRACTICE_EXAM,
            'quiz': cls.PRACTICE_EXAM,
            'text': cls.TEXT,
            'chat': cls.TEXT,
            'voice': cls.VOICE,
            'audio': cls.VOICE
        }
        
        if mode_str in mode_mapping:
            return mode_mapping[mode_str]
        
        # Try to match enum values directly
        for mode in cls:
            if mode.value == mode_str:
                return mode
        
        # Default fallback
        return cls.TEXT
    
    def is_video_mode(self) -> bool:
        """Check if mode requires video generation"""
        return self == OperationMode.VIDEO
    
    def is_interactive_mode(self) -> bool:
        """Check if mode is interactive (text/voice)"""
        return self in [OperationMode.TEXT, OperationMode.VOICE]
    
    def requires_structured_output(self) -> bool:
        """Check if mode requires structured JSON output"""
        return self in [OperationMode.FLASHCARD, OperationMode.PRACTICE_EXAM]
    
    def supports_media_generation(self) -> bool:
        """Check if mode supports media generation"""
        return self in [OperationMode.VIDEO, OperationMode.VOICE]

@dataclass
class ModeConfig:
    """Configuration for a specific operation mode"""
    mode: OperationMode
    requires_manim: bool = False
    requires_audio: bool = False
    requires_video: bool = False
    supports_async: bool = True
    max_prompt_length: int = 10000
    response_format: str = "json"  # json, text, structured
    timeout_seconds: int = 60
    
    # LLM-specific settings
    system_prompt_template: str = ""
    max_tokens: Optional[int] = None
    temperature: float = 0.7
    
    # Output validation
    required_fields: List[str] = None
    optional_fields: List[str] = None
    
    def __post_init__(self):
        if self.required_fields is None:
            self.required_fields = []
        if self.optional_fields is None:
            self.optional_fields = []

class ModeManager:
    """Manager for operation modes and their configurations"""
    
    def __init__(self):
        self._mode_configs = self._initialize_mode_configs()
        self._system_prompts = self._initialize_system_prompts()
    
    def _initialize_mode_configs(self) -> Dict[OperationMode, ModeConfig]:
        """Initialize configuration for each mode"""
        return {
            OperationMode.VIDEO: ModeConfig(
                mode=OperationMode.VIDEO,
                requires_manim=True,
                requires_audio=True,
                requires_video=True,
                supports_async=True,
                max_prompt_length=8000,
                response_format="json",
                timeout_seconds=120,
                system_prompt_template="video_generation",
                max_tokens=4000,
                temperature=0.7,
                required_fields=["manim_code", "script", "title"],
                optional_fields=["description", "concepts"]
            ),
            OperationMode.FLASHCARD: ModeConfig(
                mode=OperationMode.FLASHCARD,
                requires_manim=False,
                requires_audio=False,
                requires_video=False,
                supports_async=False,
                max_prompt_length=6000,
                response_format="json",
                timeout_seconds=30,
                system_prompt_template="flashcard_generation",
                max_tokens=2000,
                temperature=0.6,
                required_fields=["flashcards"],
                optional_fields=["title", "description"]
            ),
            OperationMode.PRACTICE_EXAM: ModeConfig(
                mode=OperationMode.PRACTICE_EXAM,
                requires_manim=False,
                requires_audio=False,
                requires_video=False,
                supports_async=False,
                max_prompt_length=6000,
                response_format="json",
                timeout_seconds=45,
                system_prompt_template="practice_exam_generation",
                max_tokens=3000,
                temperature=0.6,
                required_fields=["questions", "exam_title", "total_questions"],
                optional_fields=["title", "description", "passing_score_percentage"]
            ),
            OperationMode.TEXT: ModeConfig(
                mode=OperationMode.TEXT,
                requires_manim=False,
                requires_audio=False,
                requires_video=False,
                supports_async=False,
                max_prompt_length=10000,
                response_format="text",
                timeout_seconds=30,
                system_prompt_template="general_chat",
                max_tokens=2000,
                temperature=0.7,
                required_fields=["response"],
                optional_fields=[]
            ),
            OperationMode.VOICE: ModeConfig(
                mode=OperationMode.VOICE,
                requires_manim=False,
                requires_audio=True,
                requires_video=False,
                supports_async=False,
                max_prompt_length=5000,
                response_format="text",
                timeout_seconds=20,
                system_prompt_template="voice_chat",
                max_tokens=150,
                temperature=0.8,
                required_fields=["response"],
                optional_fields=[]
            )
        }
    
    def _initialize_system_prompts(self) -> Dict[str, str]:
        """Initialize system prompts for different modes"""
        return {
            "video_generation": """
You are TutorGPT, an AI tutor that creates educational content. Generate a Manim animation script and narration for the given topic.

Respond with a JSON object containing:
- "manim_code": Complete Python code using Manim library
- "script": Narration text for the animation
- "title": Educational title for the content
- "description": Brief description of what the animation teaches
- "concepts": List of key concepts covered

Ensure the Manim code:
- Uses proper Manim syntax and imports
- Creates a single Scene class
- Is educational and visually engaging
- Includes proper animations and transitions
- Avoids complex LaTeX that might cause errors

Keep the script clear, educational, and synchronized with the animation.""",
            
            "flashcard_generation": """
You are TutorGPT, an AI tutor that creates educational flashcards. Generate flashcards for the given topic.

Respond with a JSON object containing:
- "flashcards": Array of flashcard objects with "front" and "back" fields
- "title": Title for the flashcard set
- "description": Brief description of the topic

Each flashcard should:
- Have a clear, concise question or prompt on the front
- Provide a comprehensive but focused answer on the back
- Cover important concepts from the topic
- Be suitable for study and memorization

Generate 5-10 flashcards depending on topic complexity.""",
            
            "practice_exam_generation": """
You are TutorGPT, an AI tutor that creates practice exams. Generate practice questions for the given topic.

Respond with a JSON object containing:
- "questions": Array of question objects with "question", "options", "correct_answer", and "explanation" fields
- "title": Title for the practice exam
- "description": Brief description of the exam content
- "time_limit": Suggested time limit in minutes

Each question should:
- Be clear and unambiguous
- Have 4 multiple choice options (A, B, C, D)
- Include the correct answer letter
- Provide a detailed explanation of why the answer is correct
- Test understanding, not just memorization

Generate 5-8 questions of varying difficulty.""",
            
            "general_chat": """
You are TutorGPT, a helpful AI tutor. Provide clear, educational responses to help users learn.

Respond with helpful, accurate information that:
- Explains concepts clearly
- Provides examples when appropriate
- Encourages learning and understanding
- Is appropriate for the user's apparent level
- Stays focused on educational content

Keep responses informative but concise.""",
            
            "voice_chat": """
You are TutorGPT, a concise AI tutor for voice interactions. Provide brief, focused responses under 150 words.

Your response should:
- Be conversational and natural for voice
- Focus on the most important points
- Use simple, clear language
- Avoid complex formatting or lists
- Be educational and helpful

Keep it short and to the point for voice interaction."""
        }
    
    def get_mode_config(self, mode: OperationMode) -> ModeConfig:
        """Get configuration for a specific mode"""
        return self._mode_configs.get(mode, self._mode_configs[OperationMode.TEXT])
    
    def get_system_prompt(self, mode: OperationMode) -> str:
        """Get system prompt for a specific mode"""
        config = self.get_mode_config(mode)
        template_name = config.system_prompt_template
        return self._system_prompts.get(template_name, self._system_prompts["general_chat"])
    
    def validate_mode_request(self, mode: OperationMode, prompt: str, **kwargs) -> tuple[bool, Optional[str]]:
        """Validate a request for a specific mode"""
        config = self.get_mode_config(mode)
        
        # Check prompt length
        if len(prompt) > config.max_prompt_length:
            return False, f"Prompt too long for {mode.value} mode (max {config.max_prompt_length} characters)"
        
        # Mode-specific validations
        if mode == OperationMode.VIDEO:
            # Video mode specific checks
            if not prompt.strip():
                return False, "Video mode requires a non-empty prompt"
        
        elif mode == OperationMode.PRACTICE_EXAM:
            # Practice exam specific checks
            if len(prompt) < 10:
                return False, "Practice exam mode requires a more detailed topic description"
        
        elif mode == OperationMode.FLASHCARD:
            # Flashcard specific checks
            if len(prompt) < 5:
                return False, "Flashcard mode requires a topic description"
        
        return True, None
    
    def validate_response(self, mode: OperationMode, response: Any) -> tuple[bool, Optional[str]]:
        """Validate response format for a specific mode"""
        config = self.get_mode_config(mode)
        
        if config.response_format == "json":
            if not isinstance(response, dict):
                return False, f"Expected JSON object for {mode.value} mode"
            
            # Check required fields
            for field in config.required_fields:
                if field not in response:
                    return False, f"Missing required field '{field}' for {mode.value} mode"
            
            # Mode-specific validations
            if mode == OperationMode.VIDEO:
                if not isinstance(response.get('manim_code'), str):
                    return False, "manim_code must be a string"
                if not isinstance(response.get('script'), str):
                    return False, "script must be a string"
            
            elif mode == OperationMode.FLASHCARD:
                flashcards = response.get('flashcards', [])
                if not isinstance(flashcards, list) or len(flashcards) == 0:
                    return False, "flashcards must be a non-empty array"
                
                for i, card in enumerate(flashcards):
                    if not isinstance(card, dict):
                        return False, f"Flashcard {i} must be an object"
                    if 'front' not in card or 'back' not in card:
                        return False, f"Flashcard {i} must have 'front' and 'back' fields"
            
            elif mode == OperationMode.PRACTICE_EXAM:
                questions = response.get('questions', [])
                if not isinstance(questions, list) or len(questions) == 0:
                    return False, "questions must be a non-empty array"
                
                for i, question in enumerate(questions):
                    if not isinstance(question, dict):
                        return False, f"Question {i} must be an object"
                    required_q_fields = ['question', 'options', 'correct_answer', 'explanation']
                    for field in required_q_fields:
                        if field not in question:
                            return False, f"Question {i} missing required field '{field}'"
        
        return True, None
    
    def transform_response(self, mode: OperationMode, response: Any) -> Any:
        """Transform response based on mode requirements"""
        if mode == OperationMode.PRACTICE_EXAM and isinstance(response, dict):
            # Transform practice exam format
            questions = response.get('questions', [])
            transformed_questions = []
            
            for question in questions:
                if isinstance(question, dict):
                    # Transform options from array to object format
                    options = question.get('options', [])
                    if isinstance(options, list) and len(options) >= 4:
                        transformed_options = {
                            'A': options[0],
                            'B': options[1],
                            'C': options[2],
                            'D': options[3]
                        }
                        
                        # Transform correct answer to ID format
                        correct_answer = question.get('correct_answer', 'A')
                        if correct_answer in transformed_options:
                            correct_answer_id = correct_answer
                        else:
                            # Try to map answer text to option
                            for key, value in transformed_options.items():
                                if value.strip().lower() == str(correct_answer).strip().lower():
                                    correct_answer_id = key
                                    break
                            else:
                                correct_answer_id = 'A'  # Default fallback
                        
                        transformed_question = {
                            'id': len(transformed_questions) + 1,
                            'question': question.get('question', ''),
                            'options': transformed_options,
                            'correct_answer_id': correct_answer_id,
                            'explanation': question.get('explanation', '')
                        }
                        transformed_questions.append(transformed_question)
            
            response['questions'] = transformed_questions
        
        return response
    
    def get_fallback_response(self, mode: OperationMode, language: str = 'en') -> Dict[str, Any]:
        """Get fallback response for a mode when generation fails"""
        fallbacks = {
            OperationMode.VIDEO: {
                'en': {
                    'manim_code': '''from manim import *

class FallbackScene(Scene):
    def construct(self):
        title = Text("Content Generation Failed", font_size=48)
        subtitle = Text("Please try again with a different prompt", font_size=24)
        subtitle.next_to(title, DOWN, buff=0.5)
        
        self.play(Write(title))
        self.wait(1)
        self.play(Write(subtitle))
        self.wait(2)''',
                    'script': 'Content generation failed. Please try again with a different prompt.',
                    'title': 'Generation Failed'
                },
                'es': {
                    'manim_code': '''from manim import *

class FallbackScene(Scene):
    def construct(self):
        title = Text("Falló la Generación de Contenido", font_size=48)
        subtitle = Text("Por favor intenta de nuevo con un prompt diferente", font_size=24)
        subtitle.next_to(title, DOWN, buff=0.5)
        
        self.play(Write(title))
        self.wait(1)
        self.play(Write(subtitle))
        self.wait(2)''',
                    'script': 'Falló la generación de contenido. Por favor intenta de nuevo con un prompt diferente.',
                    'title': 'Generación Fallida'
                }
            },
            OperationMode.FLASHCARD: {
                'en': {
                    'flashcards': [
                        {
                            'front': 'Content Generation',
                            'back': 'The process of creating educational content failed. Please try again.'
                        }
                    ],
                    'title': 'Generation Failed'
                },
                'es': {
                    'flashcards': [
                        {
                            'front': 'Generación de Contenido',
                            'back': 'El proceso de crear contenido educativo falló. Por favor intenta de nuevo.'
                        }
                    ],
                    'title': 'Generación Fallida'
                }
            },
            OperationMode.PRACTICE_EXAM: {
                'en': {
                    'questions': [
                        {
                            'id': 1,
                            'question': 'What happened during content generation?',
                            'options': {
                                'A': 'It succeeded',
                                'B': 'It failed',
                                'C': 'It was cancelled',
                                'D': 'It is still running'
                            },
                            'correct_answer_id': 'B',
                            'explanation': 'Content generation failed and needs to be retried.'
                        }
                    ],
                    'title': 'Generation Failed'
                },
                'es': {
                    'questions': [
                        {
                            'id': 1,
                            'question': '¿Qué pasó durante la generación de contenido?',
                            'options': {
                                'A': 'Tuvo éxito',
                                'B': 'Falló',
                                'C': 'Fue cancelado',
                                'D': 'Aún está ejecutándose'
                            },
                            'correct_answer_id': 'B',
                            'explanation': 'La generación de contenido falló y necesita ser reintentada.'
                        }
                    ],
                    'title': 'Generación Fallida'
                }
            },
            OperationMode.TEXT: {
                'en': {'response': 'I apologize, but I encountered an error generating content. Please try again.'},
                'es': {'response': 'Disculpa, pero encontré un error generando contenido. Por favor intenta de nuevo.'}
            },
            OperationMode.VOICE: {
                'en': {'response': 'Sorry, I had trouble generating a response. Please try again.'},
                'es': {'response': 'Disculpa, tuve problemas generando una respuesta. Por favor intenta de nuevo.'}
            }
        }
        
        mode_fallbacks = fallbacks.get(mode, fallbacks[OperationMode.TEXT])
        return mode_fallbacks.get(language, mode_fallbacks.get('en', {'response': 'Error occurred'}))
    
    def get_supported_modes(self) -> List[OperationMode]:
        """Get list of all supported modes"""
        return list(OperationMode)
    
    def get_mode_info(self, mode: OperationMode) -> Dict[str, Any]:
        """Get detailed information about a mode"""
        config = self.get_mode_config(mode)
        return {
            'mode': mode.value,
            'requires_manim': config.requires_manim,
            'requires_audio': config.requires_audio,
            'requires_video': config.requires_video,
            'supports_async': config.supports_async,
            'max_prompt_length': config.max_prompt_length,
            'response_format': config.response_format,
            'timeout_seconds': config.timeout_seconds,
            'required_fields': config.required_fields,
            'optional_fields': config.optional_fields
        }

# Global mode manager instance
_mode_manager_instance = None

def get_mode_manager() -> ModeManager:
    """Get global mode manager instance (singleton pattern)"""
    global _mode_manager_instance
    if _mode_manager_instance is None:
        _mode_manager_instance = ModeManager()
    return _mode_manager_instance

# Utility functions
def parse_mode_from_request(request_data: Dict[str, Any]) -> OperationMode:
    """Parse operation mode from request data"""
    # Check various possible field names
    mode_fields = ['mode', 'operation_mode', 'type', 'request_type']
    
    for field in mode_fields:
        if field in request_data:
            return OperationMode.from_string(str(request_data[field]))
    
    # Check boolean flags
    if request_data.get('video_mode', False):
        return OperationMode.VIDEO
    if request_data.get('flashcard_mode', False):
        return OperationMode.FLASHCARD
    if request_data.get('practice_exam_mode', False):
        return OperationMode.PRACTICE_EXAM
    if request_data.get('voice_mode', False):
        return OperationMode.VOICE
    
    return OperationMode.TEXT

def validate_mode_compatibility(mode: OperationMode, **kwargs) -> tuple[bool, Optional[str]]:
    """Validate if mode is compatible with provided parameters"""
    manager = get_mode_manager()
    config = manager.get_mode_config(mode)
    
    # Check async compatibility
    if kwargs.get('async_request', False) and not config.supports_async:
        return False, f"{mode.value} mode does not support async processing"
    
    # Check media requirements
    if kwargs.get('disable_audio', False) and config.requires_audio:
        return False, f"{mode.value} mode requires audio generation"
    
    if kwargs.get('disable_video', False) and config.requires_video:
        return False, f"{mode.value} mode requires video generation"
    
    return True, None

if __name__ == '__main__':
    # Example usage and testing
    manager = get_mode_manager()
    
    # Test mode parsing
    test_modes = ['video', 'flashcard', 'practice-exam', 'text', 'invalid']
    for mode_str in test_modes:
        mode = OperationMode.from_string(mode_str)
        print(f"'{mode_str}' -> {mode.value}")
    
    # Test mode configurations
    for mode in OperationMode:
        config = manager.get_mode_config(mode)
        print(f"\n{mode.value} mode:")
        print(f"  Requires Manim: {config.requires_manim}")
        print(f"  Supports Async: {config.supports_async}")
        print(f"  Timeout: {config.timeout_seconds}s")
        print(f"  Required fields: {config.required_fields}")
    
    # Test validation
    test_prompt = "Explain quantum physics"
    for mode in OperationMode:
        valid, error = manager.validate_mode_request(mode, test_prompt)
        print(f"\n{mode.value} validation: {'✓' if valid else '✗'}")
        if error:
            print(f"  Error: {error}")