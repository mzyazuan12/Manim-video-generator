import React from 'react';
import { SignUp } from '@clerk/clerk-react';
import { Bot } from 'lucide-react';
import { useTheme } from './ThemeProvider';

export function SignUpPage() {
  const { theme, toggleTheme } = useTheme();

  return (
    <div className="min-h-screen bg-white dark:bg-black flex flex-col">
      {/* Header */}
      <header className="border-b border-gray-200 dark:border-gray-700">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between items-center py-6">
            <div className="flex items-center space-x-3">
              <Bot className="w-8 h-8 text-red-600" />
              <span className="text-2xl font-bold text-gray-900 dark:text-white">TutorGPT</span>
              <span className="px-2 py-1 text-xs font-medium text-red-600 bg-red-100 dark:bg-red-900 dark:text-red-300 rounded-full">
                ALPHA
              </span>
            </div>
            <button
              onClick={toggleTheme}
              className="p-2 rounded-md text-gray-500 dark:text-gray-400 hover:text-gray-900 dark:hover:text-white transition-colors"
            >
              {theme === 'dark' ? '☀️' : '🌙'}
            </button>
          </div>
        </div>
      </header>

      {/* Sign Up Content */}
      <div className="flex-1 flex items-center justify-center py-12 px-4 sm:px-6 lg:px-8">
        <div className="max-w-md w-full space-y-8">
          <div className="text-center">
            <h2 className="text-3xl font-bold text-gray-900 dark:text-white mb-2">
              Join TutorGPT
            </h2>
            <p className="text-gray-600 dark:text-gray-400">
              Create your account and start learning with AI
            </p>
          </div>
          
          <div className="flex justify-center">
            <SignUp 
              routing="hash" 
              redirectUrl="/chat"
              signInUrl="/sign-in"
              appearance={{
                elements: {
                  formButtonPrimary: 'bg-red-600 hover:bg-red-700 text-white',
                  card: 'bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-700',
                  headerTitle: 'text-gray-900 dark:text-white',
                  headerSubtitle: 'text-gray-600 dark:text-gray-400',
                  socialButtonsBlockButton: 'border border-gray-300 dark:border-gray-600 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800',
                  formFieldLabel: 'text-gray-700 dark:text-gray-300',
                  formFieldInput: 'border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-800 text-gray-900 dark:text-white',
                  footerActionLink: 'text-red-600 hover:text-red-700'
                }
              }}
            />
          </div>
        </div>
      </div>
    </div>
  );
}