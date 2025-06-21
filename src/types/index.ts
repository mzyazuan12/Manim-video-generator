export interface Flashcard {
  front: string;
  back: string;
}

export interface ExamOption {
  id: string;
  text: string;
}

export interface ExamQuestion {
  question_text: string;
  question_type: 'multiple_choice' | 'true_false' | 'short_answer'; // Add more types as needed
  options: ExamOption[];
  correct_answer_id: string;
  explanation?: string;
}

export interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
  video_url?: string; // Optional URL for video content
  flashcards?: Flashcard[]; // Optional flashcards array
  title?: string; // Optional title for flashcard sets or exams
  total_cards?: number; // Optional total number of cards
  usedWebSearch?: boolean; // Optional flag indicating if web search was used
  duration?: number; // Optional video duration in seconds
  
  // Fields for image uploads
  image_data?: string; // Optional base64 image data
  image_filename?: string; // Optional image filename

  // Fields for Practice Exams
  exam_title?: string;
  questions?: ExamQuestion[];
  total_questions?: number;
  passing_score_percentage?: number;
}

export interface Conversation {
  id: string;
  title: string;
  messages: Message[];
  createdAt: Date;
  updatedAt: Date;
}