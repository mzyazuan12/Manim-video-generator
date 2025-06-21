import React, { useState, useEffect } from 'react';
import { Bot, Globe } from 'lucide-react';
import { useChatStore } from '../store/chat-store';

export function LoadingBubble() {
  const { videoMode, videoProgress, videoProgressMessage, webSearchMode } = useChatStore();
  const [currentSource, setCurrentSource] = useState(0);
  const [glowPosition, setGlowPosition] = useState(0);
  const [searchSources, setSearchSources] = useState<string[]>([]);
  
  // Generate dynamic search sources based on common search patterns
  const generateSearchSources = () => {
    const baseSources = [
      'Google Search Results',
      'Bing Search Results', 
      'DuckDuckGo Results',
      'Wikipedia.org',
      'Scholar.google.com',
      'ResearchGate.net',
      'Academia.edu',
      'JSTOR.org',
      'PubMed.ncbi.nlm.nih.gov',
      'ArXiv.org',
      'Nature.com',
      'ScienceDirect.com',
      'IEEE.org',
      'SpringerLink.com',
      'MIT.edu',
      'Stanford.edu',
      'Harvard.edu',
      'Khan Academy',
      'Coursera.org',
      'edX.org',
      'Stack Overflow',
      'GitHub.com',
      'Medium.com',
      'Quora.com',
      'Reddit.com'
    ];
    
    // Shuffle and select 8-12 random sources
    const shuffled = baseSources.sort(() => 0.5 - Math.random());
    const count = Math.floor(Math.random() * 5) + 8; // 8-12 sources
    return shuffled.slice(0, count);
  };
  
  useEffect(() => {
    if (webSearchMode) {
      // Generate new sources when web search starts
      const newSources = generateSearchSources();
      setSearchSources(newSources);
      setCurrentSource(0);
      
      const sourceInterval = setInterval(() => {
        setCurrentSource(prev => (prev + 1) % newSources.length);
      }, 600); // Faster cycling for more dynamic feel
      
      const glowInterval = setInterval(() => {
        setGlowPosition(prev => (prev + 1) % 100);
      }, 40); // Faster glow animation
      
      return () => {
        clearInterval(sourceInterval);
        clearInterval(glowInterval);
      };
    }
  }, [webSearchMode]);
  
  return (
    <div className="px-4 py-6 md:px-8 lg:px-12 bg-gray-50 dark:bg-gray-900">
      <div className="max-w-3xl mx-auto flex gap-4">
        <div className="flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center bg-red-600 text-white">
          <Bot className="w-5 h-5" />
        </div>
        
        <div className="flex-1">
          {webSearchMode ? (
            <div className="p-4 bg-gradient-to-r from-blue-50 to-red-50 dark:from-blue-900/20 dark:to-red-900/20 rounded-lg border border-blue-200 dark:border-blue-700">
              <div className="flex items-center gap-3 mb-3">
                 <Globe className="w-6 h-6 text-blue-600 dark:text-blue-400" style={{
                   animation: 'spin-vertical 2s linear infinite'
                 }} />
                <div className="relative overflow-hidden">
                  <span 
                    className="text-lg font-medium bg-gradient-to-r from-blue-600 to-red-600 dark:from-blue-400 dark:to-red-400 bg-clip-text text-transparent"
                    style={{
                      backgroundImage: `linear-gradient(90deg, 
                        rgba(59, 130, 246, 0.3) 0%, 
                        rgba(59, 130, 246, 1) ${glowPosition}%, 
                        rgba(147, 51, 234, 1) ${glowPosition + 20}%, 
                        rgba(147, 51, 234, 0.3) 100%)`
                    }}
                  >
                    Searching the web...
                  </span>
                </div>
              </div>
              
              <div className="flex items-center gap-2 text-sm text-gray-600 dark:text-gray-300">
                 <span>Searching:</span>
                 <span className="font-mono bg-white dark:bg-gray-800 px-2 py-1 rounded border text-blue-600 dark:text-blue-400 transition-all duration-300">
                   {searchSources[currentSource] || 'Initializing search...'}
                 </span>
               </div>
              
              <div className="mt-3 flex flex-wrap gap-1">
                {searchSources.map((source, index) => (
                  <span 
                    key={source}
                    className={`text-xs px-2 py-1 rounded transition-all duration-300 ${
                      index === currentSource 
                        ? 'bg-blue-100 dark:bg-blue-900/50 text-blue-700 dark:text-blue-300 border border-blue-300 dark:border-blue-600' 
                        : 'bg-gray-100 dark:bg-gray-700 text-gray-500 dark:text-gray-400'
                    }`}
                  >
                    {source}
                  </span>
                ))}
              </div>
            </div>
          ) : videoMode && videoProgress > 0 ? (
            <div className="p-4 bg-gray-100 dark:bg-gray-800 rounded-lg">
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm font-medium text-gray-700 dark:text-gray-300">
                  Generating Animation
                </span>
                <span className="text-sm text-gray-500 dark:text-gray-400">
                  {Math.round(videoProgress)}%
                </span>
              </div>
              <div className="w-full bg-gray-200 dark:bg-gray-700 rounded-full h-2 mb-2">
                <div 
                  className="bg-red-600 h-2 rounded-full transition-all duration-300 ease-out"
                  style={{ width: `${videoProgress}%` }}
                ></div>
              </div>
              {videoProgressMessage && (
                <p className="text-xs text-gray-600 dark:text-gray-400 mt-1">
                  {videoProgressMessage}
                </p>
              )}
            </div>
          ) : (
            <div className="flex items-center">
              <div className="flex space-x-2">
                <div className="w-2 h-2 rounded-full bg-gray-400 dark:bg-gray-600 animate-bounce" style={{ animationDelay: '0ms' }} />
                <div className="w-2 h-2 rounded-full bg-gray-400 dark:bg-gray-600 animate-bounce" style={{ animationDelay: '150ms' }} />
                <div className="w-2 h-2 rounded-full bg-gray-400 dark:bg-gray-600 animate-bounce" style={{ animationDelay: '300ms' }} />
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}