"""Chat Service Module for TutorGPT

This module provides chat functionality for the TutorGPT application,
implementing the chat interface and related services.
"""

import json
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple

from interfaces import ILLMService, ICacheManager

logger = logging.getLogger(__name__)

class ChatMessage:
    """Represents a single message in a chat conversation"""
    
    def __init__(self, role: str, content: str, timestamp: Optional[datetime] = None):
        self.role = role
        self.content = content
        self.timestamp = timestamp or datetime.utcnow()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert message to dictionary representation"""
        return {
            'role': self.role,
            'content': self.content,
            'timestamp': self.timestamp.isoformat()
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ChatMessage':
        """Create message from dictionary representation"""
        timestamp = datetime.fromisoformat(data['timestamp']) if 'timestamp' in data else None
        return cls(data['role'], data['content'], timestamp)


class ChatSession:
    """Represents a chat session with message history"""
    
    def __init__(self, session_id: str, user_id: Optional[str] = None):
        self.session_id = session_id
        self.user_id = user_id
        self.messages: List[ChatMessage] = []
        self.created_at = datetime.utcnow()
        self.last_updated = self.created_at
        self.metadata: Dict[str, Any] = {}
    
    def add_message(self, role: str, content: str) -> ChatMessage:
        """Add a new message to the session"""
        message = ChatMessage(role, content)
        self.messages.append(message)
        self.last_updated = datetime.utcnow()
        return message
    
    def get_history(self, max_messages: Optional[int] = None) -> List[Dict[str, Any]]:
        """Get message history as list of dictionaries"""
        messages = self.messages
        if max_messages is not None:
            messages = messages[-max_messages:]
        return [msg.to_dict() for msg in messages]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert session to dictionary representation"""
        return {
            'session_id': self.session_id,
            'user_id': self.user_id,
            'messages': [msg.to_dict() for msg in self.messages],
            'created_at': self.created_at.isoformat(),
            'last_updated': self.last_updated.isoformat(),
            'metadata': self.metadata
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ChatSession':
        """Create session from dictionary representation"""
        session = cls(data['session_id'], data.get('user_id'))
        session.messages = [ChatMessage.from_dict(msg) for msg in data.get('messages', [])]
        session.created_at = datetime.fromisoformat(data['created_at'])
        session.last_updated = datetime.fromisoformat(data['last_updated'])
        session.metadata = data.get('metadata', {})
        return session


from interfaces import IChatService

class ChatService(IChatService):
    """Service for managing chat interactions"""
    
    def __init__(self, llm_service: ILLMService, cache_manager: ICacheManager):
        self.llm_service = llm_service
        self.cache_manager = cache_manager
        self.active_sessions: Dict[str, ChatSession] = {}
        self._load_sessions()
    
    def _load_sessions(self):
        """Load active sessions from cache"""
        try:
            sessions_data = self.cache_manager.get('CHAT', 'active_sessions')
            if sessions_data:
                for session_id, session_dict in sessions_data.items():
                    self.active_sessions[session_id] = ChatSession.from_dict(session_dict)
                logger.info(f"Loaded {len(self.active_sessions)} chat sessions from cache")
        except Exception as e:
            logger.error(f"Failed to load chat sessions: {e}")
    
    def _save_sessions(self):
        """Save active sessions to cache"""
        try:
            sessions_data = {sid: session.to_dict() for sid, session in self.active_sessions.items()}
            self.cache_manager.put('CHAT', 'active_sessions', sessions_data)
        except Exception as e:
            logger.error(f"Failed to save chat sessions: {e}")
    
    def create_session(self, user_id: Optional[str] = None) -> ChatSession:
        """Create a new chat session"""
        import uuid
        session_id = str(uuid.uuid4())
        session = ChatSession(session_id, user_id)
        
        # Add system message to initialize the chat
        session.add_message('system', 'Welcome to TutorGPT! How can I help you with your learning today?')
        
        self.active_sessions[session_id] = session
        self._save_sessions()
        return session
    
    def get_session(self, session_id: str) -> Optional[ChatSession]:
        """Get a chat session by ID"""
        return self.active_sessions.get(session_id)
    
    def delete_session(self, session_id: str) -> bool:
        """Delete a chat session"""
        if session_id in self.active_sessions:
            del self.active_sessions[session_id]
            self._save_sessions()
            return True
        return False
    
    def send_message(self, session_id: str, content: str) -> Tuple[Optional[ChatMessage], Optional[str]]:
        """Send a user message and get AI response"""
        session = self.get_session(session_id)
        if not session:
            return None, "Session not found"
        
        # Add user message
        user_message = session.add_message('user', content)
        
        try:
            # Generate response using conversation history
            history = session.get_history(max_messages=10)  # Limit context window
            
            # Format history for LLM
            formatted_history = []
            for msg in history[:-1]:  # Exclude the message we just added
                formatted_history.append({
                    'role': msg['role'],
                    'content': msg['content']
                })
            
            # Get response from LLM
            response_text = self.llm_service.generate_chat_response(
                content, 
                conversation_history=formatted_history
            )
            
            # Add AI response to session
            ai_message = session.add_message('assistant', response_text)
            
            # Save updated session
            self._save_sessions()
            
            return ai_message, None
            
        except Exception as e:
            logger.error(f"Error generating chat response: {e}")
            # Add error message to session
            error_msg = f"I'm sorry, I encountered an error: {str(e)}"
            ai_message = session.add_message('assistant', error_msg)
            self._save_sessions()
            return ai_message, str(e)
    
    def get_session_list(self, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get list of sessions, optionally filtered by user ID"""
        sessions = []
        for session in self.active_sessions.values():
            if user_id is None or session.user_id == user_id:
                # Create a summary with limited information
                summary = {
                    'session_id': session.session_id,
                    'created_at': session.created_at.isoformat(),
                    'last_updated': session.last_updated.isoformat(),
                    'message_count': len(session.messages),
                    'preview': session.messages[-1].content[:50] + '...' if session.messages else ''
                }
                sessions.append(summary)
        
        # Sort by last updated (newest first)
        return sorted(sessions, key=lambda s: s['last_updated'], reverse=True)
    
    def cleanup_old_sessions(self, max_age_days: int = 30) -> int:
        """Clean up sessions older than specified days"""
        cutoff_date = datetime.utcnow().replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        import datetime as dt
        cutoff_date = cutoff_date - dt.timedelta(days=max_age_days)
        
        sessions_to_remove = []
        for session_id, session in self.active_sessions.items():
            if session.last_updated < cutoff_date:
                sessions_to_remove.append(session_id)
        
        for session_id in sessions_to_remove:
            del self.active_sessions[session_id]
        
        if sessions_to_remove:
            self._save_sessions()
            
        return len(sessions_to_remove)