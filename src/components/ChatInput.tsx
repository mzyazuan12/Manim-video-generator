import React, { useState, KeyboardEvent, useRef, useEffect } from 'react';
import { SendHorizonal, Video, VideoOff, Globe, BookOpen, BookX, FileText, Upload, X, Mic, MicOff, Volume2, Search, Clock } from 'lucide-react'; // Added Mic, MicOff, Volume2, Search, and Clock icons
import { useChatStore } from '../store/chat-store';
// Remove import since LANGUAGE_NAMES is defined locally in this file
import VoiceAssistant from './VoiceAssistant';

// Language display names
const LANGUAGE_NAMES: Record<string, string> = {
  'en': 'English',
  'es': 'Español',
  'fr': 'Français',
  'de': 'Deutsch',
  'it': 'Italiano',
  'pt': 'Português',
  'ru': 'Русский',
  'ja': '日本語',
  'ko': '한국어',
  'zh': '中文',
  'ar': 'العربية',
  'hi': 'हिन्दी'
};

export function ChatInput() {
  const [input, setInput] = useState('');
  const [uploadedDocument, setUploadedDocument] = useState<{filename: string, text: string, image_data?: string, file_type?: string} | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [isListening, setIsListening] = useState(false);
  const [speechSupported, setSpeechSupported] = useState(false);
  const [isVoiceAssistantOpen, setIsVoiceAssistantOpen] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const recognitionRef = useRef<any>(null);
  const { addMessage, isLoading, videoMode, toggleVideoMode, flashcardMode, toggleFlashcardMode, practiceExamMode, togglePracticeExamMode, webSearchMode, toggleWebSearchMode, language, videoDuration, setVideoDuration } = useChatStore(); // Added videoDuration and setVideoDuration

  // Initialize speech recognition
  useEffect(() => {
    if ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window) {
      setSpeechSupported(true);
      const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
      recognitionRef.current = new SpeechRecognition();
      
      recognitionRef.current.continuous = false;
      recognitionRef.current.interimResults = false;
      recognitionRef.current.lang = language === 'en' ? 'en-US' : 
                                   language === 'es' ? 'es-ES' :
                                   language === 'fr' ? 'fr-FR' :
                                   language === 'de' ? 'de-DE' :
                                   language === 'it' ? 'it-IT' :
                                   language === 'pt' ? 'pt-PT' :
                                   language === 'ru' ? 'ru-RU' :
                                   language === 'ja' ? 'ja-JP' :
                                   language === 'ko' ? 'ko-KR' :
                                   language === 'zh' ? 'zh-CN' : 'en-US';
      
      recognitionRef.current.onresult = (event: any) => {
        const transcript = event.results[0][0].transcript;
        setInput(prev => prev + (prev ? ' ' : '') + transcript);
        setIsListening(false);
      };
      
      recognitionRef.current.onerror = (event: any) => {
        console.error('Speech recognition error:', event.error);
        setIsListening(false);
      };
      
      recognitionRef.current.onend = () => {
        setIsListening(false);
      };
    }
  }, [language]);

  const startListening = () => {
    if (recognitionRef.current && speechSupported) {
      setIsListening(true);
      recognitionRef.current.start();
    }
  };

  const stopListening = () => {
    if (recognitionRef.current && isListening) {
      recognitionRef.current.stop();
      setIsListening(false);
    }
  };
  
  const handleFileUpload = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;

    // Check file type
    const allowedTypes = [
      'application/pdf', 
      'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
      'image/png',
      'image/jpeg',
      'image/jpg'
    ];
    if (!allowedTypes.includes(file.type)) {
      alert('Please upload only PDF, DOCX, PNG, or JPEG files.');
      return;
    }

    setIsUploading(true);
    const formData = new FormData();
    formData.append('file', file);

    try {
      const response = await fetch('/api/upload-document', {
        method: 'POST',
        body: formData,
      });

      const result = await response.json();
      
      if (result.success) {
        setUploadedDocument({
          filename: result.filename,
          text: result.text,
          image_data: result.image_data,
          file_type: result.file_type
        });
      } else {
        alert(result.error || 'Failed to upload document');
      }
    } catch (error) {
      console.error('Upload error:', error);
      alert('Failed to upload document. Please try again.');
    } finally {
      setIsUploading(false);
      // Reset file input
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    }
  };

  const handleRemoveDocument = () => {
    setUploadedDocument(null);
  };

  const handleSubmit = () => {
    console.log('handleSubmit called. Input:', input.trim(), 'isLoading:', isLoading);
    if (input.trim() === '' || isLoading) {
      console.log('Submission prevented: input empty or loading.');
      return;
    }
    
    let content = input.trim();
    
    // If there's an uploaded document, prepend its content to the message
    if (uploadedDocument) {
      if (uploadedDocument.file_type === 'image') {
        content = `Based on the uploaded image "${uploadedDocument.filename}":\n\n${uploadedDocument.text}\n\n---\n\nUser question: ${content}`;
      } else {
        content = `Based on the following document content from "${uploadedDocument.filename}":\n\n${uploadedDocument.text}\n\n---\n\nUser question: ${content}`;
      }
    }
    
    const messagePayload = {
      role: 'user' as const,
      content: content,
      image_data: uploadedDocument?.image_data,
      image_filename: uploadedDocument?.filename
    };
    console.log('Calling addMessage with payload:', messagePayload);
    addMessage(messagePayload);
    
    setInput('');
    // Keep the document for potential follow-up questions
  };
  
  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };
  
  return (
    <div className="border-t dark:border-gray-700 bg-white dark:bg-gray-800 p-4 pb-6 sm:pb-4">
      <div className="max-w-3xl mx-auto">
        {/* Document upload section */}
        {uploadedDocument && (
          <div className="mb-3 p-3 bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-700 rounded-lg">
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <FileText className="w-4 h-4 text-blue-600 dark:text-blue-400" />
                <span className="text-sm font-medium text-blue-800 dark:text-blue-200">
                  {uploadedDocument.filename}
                </span>
                <span className="text-xs text-blue-600 dark:text-blue-400">
                  ({uploadedDocument.text.length} characters)
                </span>
              </div>
              <button
                onClick={handleRemoveDocument}
                className="p-1 text-blue-600 dark:text-blue-400 hover:bg-blue-100 dark:hover:bg-blue-800 rounded"
                title="Remove document"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>
        )}
        
        <div className="relative">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Message TutorGPT..."
            rows={1}
            disabled={isLoading}
            className="w-full px-4 py-3 pr-12 text-gray-900 dark:text-gray-100 bg-gray-100 dark:bg-gray-700 rounded-lg resize-none focus:outline-none focus:ring-2 focus:ring-red-500 disabled:opacity-50 transition-all"
            style={{
              minHeight: '56px',
              maxHeight: '200px',
            }}
          />
          
          <div className="absolute right-3 bottom-3 flex items-center space-x-1">
            {speechSupported && (
              <button
                onClick={isListening ? stopListening : startListening}
                disabled={isLoading}
                className={`p-1 rounded-md transition-colors ${
                  isListening 
                    ? 'text-red-500 dark:text-red-400 hover:bg-red-100 dark:hover:bg-red-900/20' 
                    : 'text-gray-500 dark:text-gray-400 hover:bg-gray-200 dark:hover:bg-gray-600'
                } disabled:opacity-50 disabled:pointer-events-none`}
                title={isListening ? 'Stop recording' : 'Start voice input'}
              >
                {isListening ? <MicOff className="w-5 h-5" /> : <Mic className="w-5 h-5" />}
              </button>
            )}
            <button
              onClick={() => setIsVoiceAssistantOpen(true)}
              disabled={isLoading}
              className="p-1 rounded-md text-blue-500 dark:text-blue-400 hover:bg-blue-100 dark:hover:bg-blue-900/20 disabled:opacity-50 disabled:pointer-events-none transition-colors"
              title="Open Voice Assistant"
            >
              <Volume2 className="w-5 h-5" />
            </button>
            <button
              onClick={handleSubmit}
              disabled={input.trim() === '' || isLoading}
              className="p-1 rounded-md text-gray-500 dark:text-gray-400 hover:bg-gray-200 dark:hover:bg-gray-600 disabled:opacity-50 disabled:pointer-events-none transition-colors"
            >
              <SendHorizonal className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Hidden file input */}
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.docx"
          onChange={handleFileUpload}
          className="hidden"
        />
        
        <div className="flex justify-between items-center mt-2">
          <div className="flex items-center space-x-2">
            <button 
              onClick={() => fileInputRef.current?.click()}
              disabled={isUploading}
              className={`p-1 rounded-md transition-colors ${isUploading ? 'opacity-50 cursor-not-allowed' : 'text-gray-500 dark:text-gray-400 hover:bg-gray-200 dark:hover:bg-gray-600'}`}
              title="Upload PDF or DOCX document"
            >
              <Upload className="w-5 h-5" />
            </button>
            
            <button 
              onClick={toggleVideoMode}
              className={`p-1 rounded-md transition-colors ${videoMode ? 'text-red-500 hover:bg-red-100 dark:hover:bg-red-700' : 'text-gray-500 dark:text-gray-400 hover:bg-gray-200 dark:hover:bg-gray-600'}`}
              title={videoMode ? "Switch to Text Mode" : "Switch to Video Mode"}
            >
              {videoMode ? <Video className="w-5 h-5" /> : <VideoOff className="w-5 h-5" />}
            </button>
            
            <button 
              onClick={toggleFlashcardMode}
              className={`p-1 rounded-md transition-colors ${flashcardMode ? 'text-blue-500 hover:bg-blue-100 dark:hover:bg-blue-700' : 'text-gray-500 dark:text-gray-400 hover:bg-gray-200 dark:hover:bg-gray-600'}`}
              title={flashcardMode ? "Disable Flashcards" : "Enable Flashcards"}
            >
              {flashcardMode ? <BookOpen className="w-5 h-5" /> : <BookX className="w-5 h-5" />}
            </button>

            <button 
              onClick={togglePracticeExamMode} // New toggle function for practice exam mode
              className={`p-1 rounded-md transition-colors ${practiceExamMode ? 'text-green-500 hover:bg-green-100 dark:hover:bg-green-700' : 'text-gray-500 dark:text-gray-400 hover:bg-gray-200 dark:hover:bg-gray-600'}`}
              title={practiceExamMode ? "Disable Practice Exam" : "Enable Practice Exam"}
            >
              {practiceExamMode ? <FileText className="w-5 h-5" /> : <FileText className="w-5 h-5" />} {/* Using FileText icon for both states for now */}
            </button>

            <button 
              onClick={toggleWebSearchMode}
              className={`p-1 rounded-md transition-colors ${webSearchMode ? 'text-orange-500 hover:bg-orange-100 dark:hover:bg-orange-700' : 'text-gray-500 dark:text-gray-400 hover:bg-gray-200 dark:hover:bg-gray-600'}`}
              title={webSearchMode ? "Disable Web Search" : "Enable Web Search"}
            >
              <Search className="w-5 h-5" />
            </button>
            
            {/* Video Duration Selector - Only show when video mode is enabled */}
            {videoMode && (
              <div className="flex items-center space-x-1">
                <Clock className="w-4 h-4 text-gray-500 dark:text-gray-400" />
                <select
                  value={videoDuration}
                  onChange={(e) => setVideoDuration(e.target.value as 'short' | 'medium' | 'long')}
                  className="text-xs bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300 border border-gray-300 dark:border-gray-600 rounded px-2 py-1 focus:outline-none focus:ring-1 focus:ring-red-500"
                  title="Select video duration"
                >
                  <option value="short">30s</option>
                  <option value="medium">60s</option>
                  <option value="long">120s ⚠️</option>
                </select>
              </div>
            )}
            
            <div 
              className="flex items-center p-1 rounded-md text-red-500 hover:bg-red-100 dark:hover:bg-red-700 transition-colors"
              title={`Current language: ${LANGUAGE_NAMES[language] || language}`}
            >
              <Globe className="w-5 h-5 mr-1" />
              <span className="text-xs font-medium">{LANGUAGE_NAMES[language] || language}</span>
            </div>
          </div>
          
          <p className="text-xs text-center text-gray-500 dark:text-gray-400">
            Powered by OpenRouter & Manim
          </p>
        </div>
      </div>
      
      {/* Voice Assistant Modal */}
      <VoiceAssistant 
        isOpen={isVoiceAssistantOpen} 
        onClose={() => setIsVoiceAssistantOpen(false)} 
      />
    </div>
  );
}