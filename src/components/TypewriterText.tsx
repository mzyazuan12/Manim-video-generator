import React, { useState, useEffect } from 'react';
import ReactMarkdown from 'react-markdown';

interface TypewriterTextProps {
  text: string;
  speed?: number; // milliseconds per character
  className?: string;
  onComplete?: () => void;
  animate?: boolean; // Whether to animate or show immediately
}

export function TypewriterText({ text, speed = 100, className = '', onComplete, animate = true }: TypewriterTextProps) {
  const [displayedText, setDisplayedText] = useState(animate ? '' : text);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [isComplete, setIsComplete] = useState(!animate);

  useEffect(() => {
    console.log('TypewriterText animate:', animate, 'text:', text);
    // If animate is false, show the full text immediately
    if (!animate && displayedText !== text) {
      setDisplayedText(text);
      setIsComplete(true);
      onComplete?.();
      return;
    }

    if (currentIndex < text.length && animate) {
      const timer = setTimeout(() => {
        setDisplayedText(prev => prev + text[currentIndex]);
        setCurrentIndex(prev => prev + 1);
      }, speed);

      return () => clearTimeout(timer);
    } else if (!isComplete) {
      setIsComplete(true);
      onComplete?.();
    }
  }, [currentIndex, text, speed, isComplete, onComplete, animate, displayedText]);

  // Reset when text changes
  useEffect(() => {
    if (animate) {
      setDisplayedText('');
      setCurrentIndex(0);
      setIsComplete(false);
    } else {
      setDisplayedText(text);
      setIsComplete(true);
    }
  }, [text, animate]);

  return (
    <div className={className}>
      <ReactMarkdown>
        {displayedText}
      </ReactMarkdown>
      {!isComplete && (
        <span className="animate-pulse text-gray-400">|</span>
      )}
    </div>
  );
}