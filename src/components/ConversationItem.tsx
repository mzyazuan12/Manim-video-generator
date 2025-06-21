import React from 'react';
import { MessageSquare, Trash } from 'lucide-react';
import { cn } from '../utils/cn';
import { Conversation } from '../types';
import { useChatStore } from '../store/chat-store';

interface ConversationItemProps {
  conversation: Conversation;
  isActive: boolean;
}

export function ConversationItem({ conversation, isActive }: ConversationItemProps) {
  const { setActiveConversation, deleteConversation } = useChatStore();
  
  const handleClick = () => {
    setActiveConversation(conversation.id);
  };
  
  const handleDelete = (e: React.MouseEvent) => {
    e.stopPropagation();
    deleteConversation(conversation.id);
  };
  
  return (
    <div
      onClick={handleClick}
      className={cn(
        "flex items-center justify-between p-3 rounded-md cursor-pointer group transition-colors",
        isActive 
          ? "bg-gray-100 dark:bg-gray-700" 
          : "hover:bg-gray-50 dark:hover:bg-gray-800"
      )}
    >
      <div className="flex items-center gap-3 overflow-hidden">
        <MessageSquare className="w-4 h-4 flex-shrink-0 text-gray-500 dark:text-gray-400" />
        <span className="text-sm font-medium truncate text-gray-700 dark:text-gray-200">
          {conversation.title}
        </span>
      </div>
      
      <button
        onClick={handleDelete}
        className="p-1 rounded-md opacity-0 group-hover:opacity-100 hover:bg-gray-200 dark:hover:bg-gray-600 transition-opacity"
      >
        <Trash className="w-4 h-4 text-gray-500 dark:text-gray-400" />
      </button>
    </div>
  );
}