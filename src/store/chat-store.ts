import { create } from 'zustand';
import { Conversation, Message } from '../types';

// Function to detect language from text (analyzing all words for most frequent language)
function detectLanguage(text: string): string {
  const words = text.trim().split(/\s+/);
  const languageScores: { [key: string]: number } = {
    'zh': 0, 'ja': 0, 'ko': 0, 'es': 0, 'fr': 0, 'de': 0, 'it': 0, 'pt': 0, 'ru': 0, 'ar': 0, 'hi': 0, 'en': 0
  };
  
  // Language detection patterns and common words
  const patterns = {
    zh: { chars: /[\u4E00-\u9FFF]/, words: [] },
    ja: { chars: /[\u3040-\u309f\u30a0-\u30ff\uff66-\uff9f]/, words: [] },
    ko: { chars: /[\uAC00-\uD7AF\u1100-\u11FF\u3130-\u318F]/, words: [] },
    es: { chars: /[áéíóúüñ¿¡]/, words: ['el', 'la', 'los', 'las', 'un', 'una', 'unos', 'unas', 'y', 'o', 'pero', 'porque', 'como', 'qué', 'quién', 'dónde', 'cuándo', 'de', 'en', 'con', 'por', 'para', 'del', 'al'] },
    fr: { chars: /[àâäæçéèêëîïôœùûüÿ]/, words: ['le', 'la', 'les', 'un', 'une', 'des', 'et', 'ou', 'mais', 'car', 'comme', 'où', 'qui', 'que', 'quand', 'de', 'du', 'dans', 'sur', 'avec', 'pour', 'par'] },
    de: { chars: /[äöüß]/, words: ['der', 'die', 'das', 'ein', 'eine', 'und', 'oder', 'aber', 'wenn', 'wie', 'wo', 'wer', 'was', 'wann', 'von', 'zu', 'mit', 'für', 'auf', 'an', 'bei'] },
    it: { chars: /[àèéìíîòóùú]/, words: ['il', 'lo', 'la', 'i', 'gli', 'le', 'un', 'uno', 'una', 'e', 'o', 'ma', 'perché', 'come', 'chi', 'cosa', 'dove', 'quando', 'di', 'da', 'in', 'con', 'su', 'per'] },
    pt: { chars: /[áàâãéêíóôõúç]/, words: ['o', 'a', 'os', 'as', 'um', 'uma', 'uns', 'umas', 'e', 'ou', 'mas', 'porque', 'como', 'quem', 'que', 'onde', 'quando', 'de', 'da', 'do', 'em', 'com', 'por', 'para'] },
    ru: { chars: /[\u0400-\u04FF]/, words: [] },
    ar: { chars: /[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]/, words: [] },
    hi: { chars: /[\u0900-\u097F]/, words: [] },
    en: { chars: /^[a-zA-Z]+$/, words: ['the', 'a', 'an', 'and', 'or', 'but', 'if', 'when', 'where', 'who', 'what', 'how', 'why', 'of', 'in', 'on', 'at', 'to', 'for', 'with', 'by', 'from', 'is', 'are', 'was', 'were', 'will', 'would', 'could', 'should'] }
  };
  
  // Analyze each word
  for (const word of words) {
    const cleanWord = word.toLowerCase().replace(/[^\w\u4E00-\u9FFF\u3040-\u309f\u30a0-\u30ff\uff66-\uff9f\uAC00-\uD7AF\u1100-\u11FF\u3130-\u318F\u0400-\u04FF\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF\u0900-\u097F\u00C0-\u017F]/g, '');
    
    if (!cleanWord) continue;
    
    // Check character-based detection first (for non-Latin scripts)
    if (patterns.zh.chars.test(cleanWord)) {
      // If it also contains Japanese characters, it's likely Japanese
      if (patterns.ja.chars.test(cleanWord)) {
        languageScores.ja += 2;
      } else {
        languageScores.zh += 2;
      }
      continue;
    }
    
    if (patterns.ja.chars.test(cleanWord)) {
      languageScores.ja += 2;
      continue;
    }
    
    if (patterns.ko.chars.test(cleanWord)) {
      languageScores.ko += 2;
      continue;
    }
    
    if (patterns.ru.chars.test(cleanWord)) {
      languageScores.ru += 2;
      continue;
    }
    
    if (patterns.ar.chars.test(cleanWord)) {
      languageScores.ar += 2;
      continue;
    }
    
    if (patterns.hi.chars.test(cleanWord)) {
      languageScores.hi += 2;
      continue;
    }
    
    // For Latin-based scripts, check both characters and common words
    for (const [lang, pattern] of Object.entries(patterns)) {
      if (['zh', 'ja', 'ko', 'ru', 'ar', 'hi'].includes(lang)) continue;
      
      // Check for language-specific characters
      if (pattern.chars.test(cleanWord)) {
        languageScores[lang] += 1.5;
      }
      
      // Check for common words
      if ((pattern.words as string[]).includes(cleanWord)) {
        languageScores[lang] += 1;
      }
    }
  }
  
  // Find the language with the highest score
  let maxScore = 0;
  let detectedLang = 'en';
  
  for (const [lang, score] of Object.entries(languageScores)) {
    if (score > maxScore) {
      maxScore = score;
      detectedLang = lang;
    }
  }
  
  // If no clear winner, use more sophisticated detection
  if (maxScore === 0) {
    // Check if text contains only Latin characters and common punctuation
    if (/^[a-zA-Z\s\d.,!?;:()\[\]{}"'-]+$/.test(text)) {
      return 'en';
    }
    // If text contains non-Latin characters but no clear language detected, default to English
    return 'en';
  }

  // Only return detected language if score is significant enough
  if (maxScore < 1) {
    return 'en'; // Default to English for low confidence
  }

  return detectedLang;
}

interface ChatState {
  conversations: Conversation[];
  activeConversationId: string | null;
  isLoading: boolean;
  theme: 'light' | 'dark';
  isMobileSidebarOpen: boolean;
  videoMode: boolean; // State for video mode
  flashcardMode: boolean; // State for flashcard mode
  practiceExamMode: boolean; // State for practice exam mode
  webSearchMode: boolean; // State for web search mode
  language: string; // State for current language
  videoProgress: number; // Progress percentage for video generation (0-100)
  videoProgressMessage: string; // Current progress message
  lastAddedMessageId: string | null; // ID of the most recently added message for animation
  videoDuration: 'short' | 'medium' | 'long'; // State for video duration

  // Actions
  setActiveConversation: (id: string) => void;
  createNewConversation: () => void;
  addMessage: (message: Omit<Message, 'id' | 'timestamp'>) => void;
  deleteConversation: (id: string) => void;
  clearConversations: () => void;
  toggleTheme: () => void;
  toggleMobileSidebar: () => void;
  toggleVideoMode: () => void; // Action to toggle video mode
  toggleFlashcardMode: () => void; // Action to toggle flashcard mode
  togglePracticeExamMode: () => void; // Action to toggle practice exam mode
  toggleWebSearchMode: () => void; // Action to toggle web search mode
  setLanguage: (lang: string) => void; // Action to set language manually
  setVideoProgress: (progress: number, message: string) => void; // Action to update video progress
  setVideoDuration: (duration: 'short' | 'medium' | 'long') => void; // Action to set video duration
}

function generateId(): string {
  return Math.random().toString(36).substring(2, 10);
}

function createEmptyConversation(): Conversation {
  const id = generateId();
  return {
    id,
    title: 'New Chat',
    messages: [],
    createdAt: new Date(),
    updatedAt: new Date(),
  };
}

export const useChatStore = create<ChatState>((set, get) => {
  const initialConversation = createEmptyConversation();
  return {
    conversations: [initialConversation],
    activeConversationId: initialConversation.id, // Set the first conversation as active
    isLoading: false,
    theme: 'light',
    isMobileSidebarOpen: false,
    videoMode: false, // Default video mode to false
    flashcardMode: false, // Default flashcard mode to false
    practiceExamMode: false, // Default practice exam mode to false
    webSearchMode: false, // Default web search mode to false
    language: 'en', // Default language to English
    videoProgress: 0, // Default progress to 0
    videoProgressMessage: '', // Default progress message
    lastAddedMessageId: null, // Default to no recently added message
    videoDuration: 'medium', // Default video duration to medium

    setActiveConversation: (id) => {
      set({ activeConversationId: id });
    },

    createNewConversation: () => {
      const newConversation = createEmptyConversation();
      set((state) => ({
        conversations: [newConversation, ...state.conversations],
        activeConversationId: newConversation.id,
        isMobileSidebarOpen: false,
      }));
    },

    toggleVideoMode: () => {
      set((state) => ({ 
        videoMode: !state.videoMode,
        flashcardMode: false, // Turn off flashcards when toggling video
        practiceExamMode: false, // Turn off practice exam when toggling video
        webSearchMode: false // Turn off web search when toggling video
      }));
    },
    
    toggleFlashcardMode: () => {
      set((state) => ({ 
        flashcardMode: !state.flashcardMode,
        videoMode: false, // Turn off video when toggling flashcards
        practiceExamMode: false, // Turn off practice exam when toggling flashcards
        webSearchMode: false // Turn off web search when toggling flashcards
      }));
    },
    
    setLanguage: (lang) => set({ language: lang }),
    
    setVideoProgress: (progress, message) => set({ videoProgress: progress, videoProgressMessage: message }),
    
    setVideoDuration: (duration) => set({ videoDuration: duration }),

    togglePracticeExamMode: () => {
      set((state) => ({
        practiceExamMode: !state.practiceExamMode,
        videoMode: false, // Turn off video when toggling practice exam
        flashcardMode: false, // Turn off flashcards when toggling practice exam
        webSearchMode: false // Turn off web search when toggling practice exam
      }));
    },

    toggleWebSearchMode: () => {
      set((state) => ({
        webSearchMode: !state.webSearchMode,
        videoMode: false, // Turn off video when toggling web search
        flashcardMode: false, // Turn off flashcards when toggling web search
        practiceExamMode: false // Turn off practice exam when toggling web search
      }));
    },

    addMessage: async (message: Omit<Message, 'id' | 'timestamp'>) => {
      console.log('addMessage: Setting isLoading to true');
      set((state) => ({ isLoading: true }));
      
      try {
        const updatedState = get();
        const activeConversation = updatedState.conversations.find(c => c.id === updatedState.activeConversationId);
        if (!activeConversation) {
          console.error('addMessage: No active conversation found.');
          set({ isLoading: false }); // Reset loading state if no active conversation
          return;
        }

        // Detect language from user input and update language state
        const detectedLang = detectLanguage(message.content);
        console.log('addMessage: Detected language:', detectedLang, 'for text:', message.content);
        
        // Update language state if different from current
        if (detectedLang !== updatedState.language) {
          console.log('addMessage: Updating language from', updatedState.language, 'to', detectedLang);
          set({ language: detectedLang });
        }

        // Add user message immediately
        const userMessage: Message = {
          ...message,
          id: generateId(),
          timestamp: new Date(),
        };

        set((currentState) => {
          console.log('addMessage: Adding user message to conversation');
          return {
            conversations: currentState.conversations.map(c =>
              c.id === currentState.activeConversationId
                ? {
                    ...c,
                    messages: [...c.messages, userMessage],
                    updatedAt: new Date(),
                  }
                : c
            ),
            lastAddedMessageId: userMessage.id,
          };
        });

        // Get the updated state to ensure we use the detected language
        const latestState = get();
        
        // Prepare the request payload
        const payload: {
          session_id?: string | null;
          message?: string;
          prompt?: string;
          language: string;
          video_mode: boolean;
          flashcard_mode: boolean;
          practice_exam_mode: boolean;
          web_search_mode: boolean;
          duration: "short" | "medium" | "long";
          image_data: string | undefined;
          image_filename: string | undefined;
        } = {
          session_id: latestState.activeConversationId, // Add session_id for chat endpoint
          message: message.content, // Use 'message' instead of 'prompt' for chat endpoint
          language: latestState.language, // Use the updated language
          video_mode: latestState.videoMode,
          flashcard_mode: latestState.flashcardMode,
          practice_exam_mode: latestState.practiceExamMode,
          web_search_mode: latestState.webSearchMode,
          duration: latestState.videoDuration, // Add video duration
          image_data: message.image_data,
          image_filename: message.image_filename
        };

        // Determine the endpoint based on the mode
        const endpoint = latestState.videoMode ? '/api/generate' : '/api/chat';
        
        // Adjust payload based on endpoint
        if (latestState.videoMode) {
          // For video mode, use 'prompt' instead of 'message' and don't need session_id
          payload.prompt = payload.message;
          delete payload.message;
          delete payload.session_id;
        }
        
        console.log('addMessage: Sending request to endpoint:', endpoint, 'with payload:', payload);
        
        // Make the API request
        const response = await fetch(endpoint, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify(payload),
        });

        console.log('addMessage: Received raw response:', response);

        if (!response.ok) {
          const errorText = await response.text();
          console.error(`addMessage: HTTP error! Status: ${response.status}, Text: ${errorText}`);
          throw new Error(`HTTP error! status: ${response.status} - ${errorText}`);
        }

        const data = await response.json();
        console.log('addMessage: Received parsed data:', data);

        if (data.error) {
          console.error('addMessage: Backend returned an error:', data.error);
          throw new Error(data.error);
        }

        // Handle different response types
        let assistantMessage: Message;
        
        if (latestState.videoMode) {
          // Video mode response
          assistantMessage = {
            id: generateId(),
            role: 'assistant',
            content: data.script || data.error || 'Video generation failed',
            timestamp: new Date(),
            video_url: data.video_url,
            title: data.title,
            duration: data.duration
          };
        } else if (latestState.flashcardMode) {
          // Flashcard mode response
          assistantMessage = {
            id: generateId(),
            role: 'assistant',
            content: data.title || 'Flashcards',
            timestamp: new Date(),
            title: data.title,
            flashcards: data.flashcards || []
          };
        } else if (latestState.practiceExamMode) {
          // Practice exam mode response
          assistantMessage = {
            id: generateId(),
            role: 'assistant',
            content: data.exam_title || data.title || 'Practice Exam',
            timestamp: new Date(),
            exam_title: data.exam_title || data.title,
            questions: data.questions || [],
            total_questions: data.total_questions || (data.questions ? data.questions.length : 0),
            passing_score_percentage: data.passing_score_percentage || 70
          };
        } else {
          // Regular chat mode response
          assistantMessage = {
            id: generateId(),
            role: 'assistant',
            content: data.response || data.error || 'Failed to get response',
            timestamp: new Date(),
            title: data.title
          };
        }

        // Add assistant message
        set((state) => {
          console.log('addMessage: Adding assistant message to conversation');
          return {
            conversations: state.conversations.map(c =>
              c.id === state.activeConversationId
                ? {
                    ...c,
                    messages: [...c.messages, assistantMessage],
                    updatedAt: new Date(),
                  }
                : c
            ),
            lastAddedMessageId: assistantMessage.id,
            isLoading: false,
          };
        });

      } catch (error) {
        console.error('addMessage: Error in addMessage:', error);
        
        // Add error message
        const errorMessage: Message = {
          id: generateId(),
          role: 'assistant',
          content: `Error: ${error instanceof Error ? error.message : 'Failed to get response'}`,
          timestamp: new Date(),
        };

        set((state) => {
          console.log('addMessage: Adding error message to conversation');
          return {
            conversations: state.conversations.map(c =>
              c.id === state.activeConversationId
                ? {
                    ...c,
                    messages: [...c.messages, errorMessage],
                    updatedAt: new Date(),
                  }
                : c
            ),
            lastAddedMessageId: errorMessage.id,
            isLoading: false,
          };
        });
      } finally {
        console.log('addMessage: Finally block - ensuring isLoading is false');
        set((state) => ({ isLoading: false }));
      }
    },

    deleteConversation: (id) => {
      set((state) => {
        const updatedConversations = state.conversations.filter((conv) => conv.id !== id);
        
        // If we deleted the active conversation, set the first available as active
        let activeId = state.activeConversationId;
        if (activeId === id) {
          activeId = updatedConversations.length > 0 ? updatedConversations[0].id : null;
        }

        // If no conversations left, create a new one
        if (updatedConversations.length === 0) {
          const newConversation = createEmptyConversation();
          return {
            conversations: [newConversation],
            activeConversationId: newConversation.id,
          };
        }

        return {
          conversations: updatedConversations,
          activeConversationId: activeId,
        };
      });
    },

    clearConversations: () => {
      const newConversation = createEmptyConversation();
      set({
        conversations: [newConversation],
        activeConversationId: newConversation.id,
      });
    },

    toggleTheme: () => {
      set((state) => {
        const newTheme = state.theme === 'light' ? 'dark' : 'light';
        return { theme: newTheme };
      });
    },

    toggleMobileSidebar: () => {
      set((state) => ({
        isMobileSidebarOpen: !state.isMobileSidebarOpen,
      }));
    },
  };
});
