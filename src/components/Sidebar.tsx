import React from 'react';
import { Trash2, X } from 'lucide-react';
import { Link } from 'react-router-dom';
import { cn } from '../utils/cn';
import { useChatStore } from '../store/chat-store';
import { ConversationItem } from './ConversationItem';

export function Sidebar() {
  const { 
    conversations, 
    activeConversationId, 
    clearConversations, 
    isMobileSidebarOpen, 
    toggleMobileSidebar 
  } = useChatStore();
  
  return (
    <aside 
      className={cn(
        "fixed inset-y-0 left-0 z-50 w-64 bg-gray-50 dark:bg-gray-900 border-r dark:border-gray-700 flex flex-col transition-transform duration-300 ease-in-out lg:relative lg:translate-x-0",
        isMobileSidebarOpen ? "translate-x-0" : "-translate-x-full"
      )}
    >
      <div className="p-4 border-b dark:border-gray-700 flex items-center justify-between">
        <div className="flex items-center space-x-2">
          <Link to="/" className="text-xl font-bold text-gray-800 dark:text-white hover:text-red-600 transition-colors">
            TutorGPT
          </Link>
          <span className="px-2 py-1 text-xs font-medium text-red-600 bg-red-100 dark:bg-red-900 dark:text-red-300 rounded-full">
            ALPHA
          </span>
        </div>
        <button 
          onClick={toggleMobileSidebar}
          className="p-1 rounded-md hover:bg-gray-200 dark:hover:bg-gray-700 lg:hidden"
        >
          <X className="w-5 h-5 text-gray-500 dark:text-gray-400" />
        </button>
      </div>
      
      <div className="flex-1 overflow-y-auto p-2">
        <div className="space-y-1">
          {conversations.map((conversation) => (
            <ConversationItem
              key={conversation.id}
              conversation={conversation}
              isActive={conversation.id === activeConversationId}
            />
          ))}
        </div>
      </div>
      
      <div className="p-4 border-t dark:border-gray-700">
        <button
          onClick={clearConversations}
          className="flex items-center gap-2 w-full px-3 py-2 text-sm font-medium text-gray-700 bg-white rounded-md border border-gray-300 hover:bg-gray-50 dark:bg-gray-800 dark:text-gray-200 dark:border-gray-600 dark:hover:bg-gray-700 transition-colors"
        >
          <Trash2 className="w-4 h-4" />
          <span>Clear conversations</span>
        </button>
      </div>
    </aside>
  );
}