import React from 'react';
import { Link } from 'react-router-dom';
import { Bot, Home } from 'lucide-react';
import { ChatContainer } from './ChatContainer';
import { Sidebar } from './Sidebar';
import { cn } from '../utils/cn';
import { useChatStore } from '../store/chat-store';
import { useTheme } from './ThemeProvider';

export function ChatPage() {
  const { isMobileSidebarOpen } = useChatStore();
  const { theme, toggleTheme } = useTheme();

  return (
    <div className="flex h-screen bg-gray-50 dark:bg-black overflow-hidden">
      {/* Header with navigation */}
      <div className="fixed top-0 left-0 right-0 z-50 bg-white dark:bg-black border-b border-gray-200 dark:border-gray-700 lg:hidden">
        <div className="flex items-center justify-between px-4 py-3">
          <Link to="/" className="flex items-center space-x-2 text-gray-900 dark:text-white hover:text-red-600 transition-colors">
            <Home className="w-5 h-5" />
            <span className="font-medium">Home</span>
          </Link>
          <div className="flex items-center space-x-2">
            <Bot className="w-6 h-6 text-red-600" />
            <span className="text-lg font-bold text-gray-900 dark:text-white">TutorGPT</span>
          </div>
          <button
            onClick={toggleTheme}
            className="p-2 rounded-md text-gray-500 dark:text-gray-400 hover:text-gray-900 dark:hover:text-white transition-colors"
          >
            {theme === 'dark' ? '☀️' : '🌙'}
          </button>
        </div>
      </div>

      {/* Sidebar with navigation link */}
      <div className="relative">
        <Sidebar />
        {/* Add home link to sidebar for desktop */}
        <div className="hidden lg:block absolute top-4 left-4 z-10">
          <Link 
            to="/" 
            className="flex items-center space-x-2 text-gray-600 dark:text-gray-400 hover:text-red-600 transition-colors p-2 rounded-md hover:bg-gray-100 dark:hover:bg-gray-800"
          >
            <Home className="w-4 h-4" />
            <span className="text-sm font-medium">Home</span>
          </Link>
        </div>
      </div>
      
      <main className={cn(
        "flex-1 transition-all duration-300 ease-in-out",
        isMobileSidebarOpen && "lg:ml-64",
        "pt-16 lg:pt-0 h-screen" // Add top padding for mobile header and full height
      )}>
        <ChatContainer />
      </main>
      
      {/* Overlay for mobile */}
      {isMobileSidebarOpen && (
        <div 
          className="fixed inset-0 bg-black/50 z-40 lg:hidden"
          onClick={() => useChatStore.getState().toggleMobileSidebar()}
        />
      )}
    </div>
  );
}