import React from 'react';
import { Menu, Plus, Sun, Moon } from 'lucide-react';
import { useChatStore } from '../store/chat-store';
import { useTheme } from './ThemeProvider';

export function ChatHeader() {
  const { createNewConversation, toggleMobileSidebar } = useChatStore();
  const { theme, toggleTheme } = useTheme();
  
  return (
    <header className="flex items-center justify-between p-4 border-b dark:border-gray-700">
      <div className="flex items-center space-x-3">
        <button 
          onClick={toggleMobileSidebar}
          className="p-2 rounded-md hover:bg-gray-100 dark:hover:bg-gray-700 lg:hidden"
        >
          <Menu className="w-5 h-5 text-gray-700 dark:text-gray-300" />
        </button>
        
        <div className="flex items-center space-x-2 lg:hidden">
          <span className="text-base font-semibold text-gray-900 dark:text-white">TutorGPT</span>
          <span className="px-1.5 py-0.5 text-xs font-medium text-red-600 bg-red-100 dark:bg-red-900 dark:text-red-300 rounded-full">
            ALPHA
          </span>
        </div>
      </div>
      
      <div className="flex items-center space-x-2 ml-auto">
        <button
          onClick={createNewConversation}
          className="flex items-center gap-2 px-3 py-2 text-sm font-medium text-gray-700 bg-white rounded-md border border-gray-300 hover:bg-gray-50 dark:bg-gray-800 dark:text-gray-200 dark:border-gray-600 dark:hover:bg-gray-700 transition-colors"
        >
          <Plus className="w-4 h-4" />
          <span className="hidden sm:inline">New chat</span>
        </button>
        
        <button
          onClick={toggleTheme}
          className="p-2 rounded-md hover:bg-gray-100 dark:hover:bg-gray-700"
        >
          {theme === 'light' ? (
            <Moon className="w-5 h-5 text-gray-700 dark:text-gray-300" />
          ) : (
            <Sun className="w-5 h-5 text-gray-700 dark:text-gray-300" />
          )}
        </button>
      </div>
    </header>
  );
}