import React, { useEffect, useRef } from 'react';
import { useChatStore } from '../store/chat-store';
import { MessageBubble } from './MessageBubble';
import { LoadingBubble } from './LoadingBubble';

export function ChatMessages() {
  const { conversations, activeConversationId, isLoading, lastAddedMessageId } = useChatStore();
  const messagesEndRef = useRef<HTMLDivElement>(null);
  
  const activeConversation = conversations.find(
    (conv) => conv.id === activeConversationId
  ) || conversations[0];
  
  const messages = activeConversation?.messages || [];
  
  // Scroll to bottom when messages change
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isLoading]);
  
  if (messages.length === 0) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center p-4 text-center">
        <h2 className="text-2xl font-bold text-gray-800 dark:text-white mb-2">TutorGPT</h2>
        <p className="text-gray-600 dark:text-white mb-8 max-w-md">
          Your AI tutor for personalized learning. Type a message below to start learning.
        </p>
      </div>
    );
  }
  
  return (
    <div className="flex-1 overflow-y-auto">
      {messages.map((message) => (
        <MessageBubble key={message.id} message={message} lastAddedMessageId={lastAddedMessageId} />
      ))}
      
      {isLoading && <LoadingBubble />}
      
      <div ref={messagesEndRef} />
    </div>
  );
}