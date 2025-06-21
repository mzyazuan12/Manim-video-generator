import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import { Message } from '../types';
import { User, Bot, Globe } from 'lucide-react';
import { TypewriterText } from './TypewriterText';
import { PracticeExamDisplay } from './PracticeExamDisplay';
import { useChatStore } from '../store/chat-store';

interface MessageBubbleProps {
  message: Message;
  lastAddedMessageId: string | null;
}

export function MessageBubble({ message, lastAddedMessageId }: MessageBubbleProps) {
  const isUser = message.role === 'user';
  const { videoProgress, videoProgressMessage, videoMode, isLoading } = useChatStore();
  const [currentCardIndex, setCurrentCardIndex] = useState(0);
  
  console.log('MessageBubble: message.id', message.id, 'lastAddedMessageId (prop)', lastAddedMessageId);
  // Determine if this message should be animated (only if it's the most recently added assistant message)
  const shouldAnimate = message.role === 'assistant' && message.id === lastAddedMessageId;
  
  // Show progress bar for the last assistant message when video is being generated
  const showProgress = !isUser && videoMode && isLoading && videoProgress > 0;
  
  // Check if message contains flashcards
  const hasFlashcards = message.flashcards && Array.isArray(message.flashcards) && message.flashcards.length > 0;
  const currentCard = hasFlashcards && message.flashcards ? message.flashcards[currentCardIndex] : null;
  const [showAnswer, setShowAnswer] = useState(false);

  // Check if message contains a practice exam
  const hasPracticeExam = message.questions && Array.isArray(message.questions) && message.questions.length > 0;
  
  return (
    <div className={`px-4 py-6 md:px-8 lg:px-12 ${isUser ? 'bg-white dark:bg-black' : 'bg-gray-50 dark:bg-black'}`}>
      <div className="max-w-3xl mx-auto flex gap-4">
        <div className={`flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center ${
          isUser 
            ? 'bg-gray-300 text-gray-800 dark:bg-gray-700 dark:text-gray-200' 
            : 'bg-red-600 text-white'
        }`}>
          {isUser ? (
            <User className="w-5 h-5" />
          ) : (
            <Bot className="w-5 h-5" />
          )}
        </div>
        
        <div className="flex-1 prose dark:prose-invert max-w-none prose-p:leading-relaxed prose-pre:bg-gray-100 dark:prose-pre:bg-black prose-pre:text-sm dark:text-white">
          {isUser ? (
            <>
              <ReactMarkdown>
                {message.content}
              </ReactMarkdown>
              {message.image_data && (
                <div className="mt-4">
                  <img 
                    src={`data:image/jpeg;base64,${message.image_data}`}
                    alt={message.image_filename || 'Uploaded image'}
                    className="max-w-full h-auto rounded-lg border border-gray-200 dark:border-gray-700"
                    style={{ maxHeight: '400px' }}
                  />
                  {message.image_filename && (
                    <p className="text-sm text-gray-500 dark:text-gray-400 mt-2">
                      📎 {message.image_filename}
                    </p>
                  )}
                </div>
              )}
            </>
          ) : (
            <>
              <TypewriterText 
                text={message.content}
                speed={5}
                className=""
                animate={shouldAnimate}
              />
              {message.usedWebSearch && (
                <div className="mt-2 flex items-center gap-2 text-sm text-gray-500 dark:text-gray-400">
                  <Globe className="w-4 h-4" />
                  <span>Enhanced with web search</span>
                </div>
              )}
            </>
          )}
          {message.video_url && (
            <div className="mt-4">
              <video controls width="100%" src={message.video_url}>
                Your browser does not support the video tag.
              </video>
            </div>
          )}
          
          {hasFlashcards && currentCard && (
            <div className="mt-4 p-6 bg-white dark:bg-black border border-gray-200 dark:border-gray-700 rounded-lg shadow-sm">
              <div className="flex justify-between items-center mb-4">
                <h3 className="text-lg font-semibold text-gray-800 dark:text-white">
                  {message.title || 'Flashcard Set'}
                </h3>
                <span className="text-sm text-gray-500 dark:text-white">
                  {currentCardIndex + 1} / {message.flashcards?.length}
                </span>
              </div>
              
              <div className="min-h-[200px] flex flex-col justify-center">
                <div className="text-center">
                  <div className="mb-4">
                    <h4 className="text-sm font-medium text-gray-600 dark:text-white mb-2">
                      {showAnswer ? 'Answer:' : 'Question:'}
                    </h4>
                    <p className="text-lg text-gray-800 dark:text-white">
                      {showAnswer ? currentCard.back : currentCard.front}
                    </p>
                  </div>
                  
                  <button
                    onClick={() => setShowAnswer(!showAnswer)}
                    className="px-4 py-2 bg-red-600 text-white rounded-md hover:bg-red-700 transition-colors"
                  >
                    {showAnswer ? 'Show Question' : 'Show Answer'}
                  </button>
                </div>
              </div>
              
              <div className="flex justify-between items-center mt-6">
                <button
                  onClick={() => {
                    if (currentCardIndex > 0) {
                      setCurrentCardIndex(currentCardIndex - 1);
                      setShowAnswer(false);
                    }
                  }}
                  disabled={currentCardIndex === 0}
                  className="px-4 py-2 bg-gray-200 dark:bg-black text-gray-800 dark:text-white rounded-md hover:bg-gray-300 dark:hover:bg-gray-800 transition-colors disabled:opacity-50 disabled:cursor-not-allowed border dark:border-gray-600"
                >
                  Previous
                </button>
                
                <div className="flex space-x-1">
                  {message.flashcards?.map((_, index) => (
                    <div
                      key={index}
                      className={`w-2 h-2 rounded-full ${
                        index === currentCardIndex ? 'bg-red-600' : 'bg-gray-300 dark:bg-white'
                      }`}
                    />
                  ))}
                </div>
                
                <button
                  onClick={() => {
                    if (message.flashcards && currentCardIndex < message.flashcards.length - 1) {
                      setCurrentCardIndex(currentCardIndex + 1);
                      setShowAnswer(false);
                    }
                  }}
                  disabled={message.flashcards ? currentCardIndex === message.flashcards.length - 1 : true}
                  className="px-4 py-2 bg-gray-200 dark:bg-black text-gray-800 dark:text-white rounded-md hover:bg-gray-300 dark:hover:bg-gray-800 transition-colors disabled:opacity-50 disabled:cursor-not-allowed border dark:border-gray-600"
                >
                  Next
                </button>
              </div>
            </div>
          )}

          {hasPracticeExam && (
            <PracticeExamDisplay message={message} />
          )}
          
          {showProgress && (
            <div className="mt-4 p-4 bg-gray-100 dark:bg-black rounded-lg border dark:border-gray-600">
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm font-medium text-gray-700 dark:text-white">
                  Generating Animation
                </span>
                <span className="text-sm text-gray-500 dark:text-white">
                  {Math.round(videoProgress)}%
                </span>
              </div>
              <div className="w-full bg-gray-200 dark:bg-gray-800 rounded-full h-2 mb-2">
                <div 
                  className="bg-red-600 h-2 rounded-full transition-all duration-300 ease-out"
                  style={{ width: `${videoProgress}%` }}
                ></div>
              </div>
              {videoProgressMessage && (
                <p className="text-xs text-gray-600 dark:text-white mt-1">
                  {videoProgressMessage}
                </p>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}