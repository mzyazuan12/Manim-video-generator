import React, { useState, useEffect } from 'react';
import { Message } from '../types';

interface PracticeExamDisplayProps {
  message: Message;
}

interface Answer {
  questionIndex: number;
  selectedOptionId: string | null;
}

export function PracticeExamDisplay({ message }: PracticeExamDisplayProps) {
  const { exam_title, questions, total_questions, passing_score_percentage } = message;
  const [currentQuestionIndex, setCurrentQuestionIndex] = useState(0);
  const [selectedAnswers, setSelectedAnswers] = useState<Answer[]>([]);
  const [showResults, setShowResults] = useState(false);
  const [score, setScore] = useState(0);

  const currentQuestion = questions ? questions[currentQuestionIndex] : null;

  useEffect(() => {
    // Initialize selectedAnswers when questions are loaded
    if (questions) {
      setSelectedAnswers(
        questions.map((_, index) => ({ questionIndex: index, selectedOptionId: null }))
      );
    }
    // Reset states when a new exam message comes in
    setCurrentQuestionIndex(0);
    setShowResults(false);
    setScore(0);
  }, [questions]);

  const handleOptionSelect = (optionId: string) => {
    setSelectedAnswers(prevAnswers =>
      prevAnswers.map(ans =>
        ans.questionIndex === currentQuestionIndex
          ? { ...ans, selectedOptionId: optionId }
          : ans
      )
    );
  };

  const handleSubmitExam = () => {
    if (!questions) return;
    let correctAnswers = 0;
    questions.forEach((q, index) => {
      const userAnswer = selectedAnswers.find(ans => ans.questionIndex === index);
      if (userAnswer && userAnswer.selectedOptionId === q.correct_answer_id) {
        correctAnswers++;
      }
    });
    setScore((correctAnswers / questions.length) * 100);
    setShowResults(true);
  };

  if (!questions || questions.length === 0) {
    return null; // Or some fallback UI if questions are not available
  }

  if (showResults) {
    const passed = passing_score_percentage && score >= passing_score_percentage;
    const correctAnswers = questions?.filter((q, index) => {
      const userAnswer = selectedAnswers.find(ans => ans.questionIndex === index);
      return userAnswer && userAnswer.selectedOptionId === q.correct_answer_id;
    }).length || 0;
    const wrongAnswers = (questions?.length || 0) - correctAnswers;
    
    return (
      <div className="mt-4 p-6 bg-white dark:bg-black border border-gray-200 dark:border-gray-700 rounded-lg shadow-sm">
        <h3 className="text-xl font-semibold text-gray-800 dark:text-white mb-6">Exam Results Dashboard: {exam_title}</h3>
        
        {/* Score Summary */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
          <div className="bg-gray-50 dark:bg-gray-800 p-4 rounded-lg">
            <h4 className="text-sm font-medium text-gray-600 dark:text-gray-300 mb-1">Overall Score</h4>
            <p className={`text-2xl font-bold ${passed ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400'}`}>
              {score.toFixed(1)}%
            </p>
          </div>
          <div className="bg-green-50 dark:bg-green-900/20 p-4 rounded-lg">
            <h4 className="text-sm font-medium text-gray-600 dark:text-gray-300 mb-1">Correct Answers</h4>
            <p className="text-2xl font-bold text-green-600 dark:text-green-400">
              {correctAnswers}/{questions?.length || 0}
            </p>
          </div>
          <div className="bg-red-50 dark:bg-red-900/20 p-4 rounded-lg">
            <h4 className="text-sm font-medium text-gray-600 dark:text-gray-300 mb-1">Wrong Answers</h4>
            <p className="text-2xl font-bold text-red-600 dark:text-red-400">
              {wrongAnswers}/{questions?.length || 0}
            </p>
          </div>
        </div>

        {passing_score_percentage && (
          <div className={`p-4 rounded-lg mb-6 ${passed ? 'bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800' : 'bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800'}`}>
            <p className={`text-md font-medium ${passed ? 'text-green-800 dark:text-green-200' : 'text-red-800 dark:text-red-200'}`}>
              Passing Score: {passing_score_percentage}% - {passed ? '✅ Congratulations, you passed!' : '❌ Keep practicing!'}
            </p>
          </div>
        )}

        {/* Detailed Question Analysis */}
        <div className="mb-6">
          <h4 className="text-lg font-semibold text-gray-800 dark:text-white mb-4">Question-by-Question Analysis</h4>
          <div className="space-y-4 max-h-96 overflow-y-auto">
            {questions?.map((question, index) => {
              const userAnswer = selectedAnswers.find(ans => ans.questionIndex === index);
              const isCorrect = userAnswer && userAnswer.selectedOptionId === question.correct_answer_id;
              const userSelectedOption = question.options.find(opt => opt.id === userAnswer?.selectedOptionId);
              const correctOption = question.options.find(opt => opt.id === question.correct_answer_id);
              
              return (
                <div key={index} className={`p-4 rounded-lg border ${
                  isCorrect 
                    ? 'bg-green-50 dark:bg-green-900/20 border-green-200 dark:border-green-800' 
                    : 'bg-red-50 dark:bg-red-900/20 border-red-200 dark:border-red-800'
                }`}>
                  <div className="flex items-start gap-3">
                    <span className={`flex-shrink-0 w-6 h-6 rounded-full flex items-center justify-center text-sm font-bold ${
                      isCorrect 
                        ? 'bg-green-600 text-white' 
                        : 'bg-red-600 text-white'
                    }`}>
                      {isCorrect ? '✓' : '✗'}
                    </span>
                    <div className="flex-1">
                      <h5 className="font-medium text-gray-800 dark:text-white mb-2">
                        Question {index + 1}: {question.question_text}
                      </h5>
                      
                      {!isCorrect && (
                        <div className="space-y-2 text-sm">
                          <div className="flex items-center gap-2">
                            <span className="text-red-600 dark:text-red-400 font-medium">Your answer:</span>
                            <span className="text-gray-700 dark:text-gray-300">
                              {userSelectedOption ? `${userSelectedOption.id}. ${userSelectedOption.text}` : 'No answer selected'}
                            </span>
                          </div>
                          <div className="flex items-center gap-2">
                            <span className="text-green-600 dark:text-green-400 font-medium">Correct answer:</span>
                            <span className="text-gray-700 dark:text-gray-300">
                              {correctOption ? `${correctOption.id}. ${correctOption.text}` : 'N/A'}
                            </span>
                          </div>
                          {question.explanation && (
                            <div className="mt-2 p-3 bg-blue-50 dark:bg-blue-900/20 rounded border border-blue-200 dark:border-blue-800">
                              <span className="text-blue-800 dark:text-blue-200 font-medium text-sm">Explanation: </span>
                              <span className="text-blue-700 dark:text-blue-300 text-sm">{question.explanation}</span>
                            </div>
                          )}
                        </div>
                      )}
                      
                      {isCorrect && question.explanation && (
                        <div className="mt-2 p-3 bg-green-100 dark:bg-green-900/30 rounded border border-green-200 dark:border-green-700">
                          <span className="text-green-800 dark:text-green-200 font-medium text-sm">Explanation: </span>
                          <span className="text-green-700 dark:text-green-300 text-sm">{question.explanation}</span>
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        <button
          onClick={() => {
            setShowResults(false);
            setCurrentQuestionIndex(0);
            if (questions) {
              setSelectedAnswers(
                questions.map((_, index) => ({ questionIndex: index, selectedOptionId: null }))
              );
            }
            setScore(0);
          }}
          className="px-6 py-3 bg-red-600 text-white rounded-md hover:bg-red-700 transition-colors font-medium"
        >
          Retake Exam
        </button>
      </div>
    );
  }
  
  if (!currentQuestion) {
    return <p>Loading question...</p>; // Should not happen if questions array is populated
  }

  return (
    <div className="mt-4 p-6 bg-white dark:bg-black border border-gray-200 dark:border-gray-700 rounded-lg shadow-sm">
      <div className="flex justify-between items-center mb-4">
        <h3 className="text-lg font-semibold text-gray-800 dark:text-white">
          {exam_title || 'Practice Exam'}
        </h3>
        <span className="text-sm text-gray-500 dark:text-white">
          Question {currentQuestionIndex + 1} / {total_questions || questions.length}
        </span>
      </div>

      <div className="min-h-[200px] mb-6">
        <h4 className="text-md font-medium text-gray-700 dark:text-gray-200 mb-3">
          {currentQuestion.question_text}
        </h4>
        <div className="space-y-2">
          {currentQuestion.options.map(option => (
            <button
              key={option.id}
              onClick={() => handleOptionSelect(option.id)}
              className={`w-full text-left px-4 py-3 rounded-md border transition-colors 
                ${selectedAnswers.find(ans => ans.questionIndex === currentQuestionIndex)?.selectedOptionId === option.id
                  ? 'bg-red-100 dark:bg-red-900 border-red-500 dark:border-red-400 text-red-700 dark:text-red-200'
                  : 'bg-gray-50 dark:bg-gray-800 border-gray-300 dark:border-gray-600 hover:bg-gray-100 dark:hover:bg-gray-700 text-gray-800 dark:text-gray-100'
                }`}
            >
              <span className="font-medium mr-2">{option.id}.</span>{option.text}
            </button>
          ))}
        </div>
      </div>

      <div className="flex justify-between items-center mt-6">
        <button
          onClick={() => setCurrentQuestionIndex(prev => Math.max(0, prev - 1))}
          disabled={currentQuestionIndex === 0}
          className="px-4 py-2 bg-gray-200 dark:bg-gray-700 text-gray-800 dark:text-gray-100 rounded-md hover:bg-gray-300 dark:hover:bg-gray-600 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
        >
          Previous
        </button>
        {currentQuestionIndex === (total_questions || questions.length) - 1 ? (
          <button
            onClick={handleSubmitExam}
            className="px-6 py-2 bg-green-600 text-white rounded-md hover:bg-green-700 transition-colors"
          >
            Submit Exam
          </button>
        ) : (
          <button
            onClick={() => setCurrentQuestionIndex(prev => Math.min((total_questions || questions.length) -1, prev + 1))}
            disabled={currentQuestionIndex === (total_questions || questions.length) - 1}
            className="px-4 py-2 bg-gray-200 dark:bg-gray-700 text-gray-800 dark:text-gray-100 rounded-md hover:bg-gray-300 dark:hover:bg-gray-600 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          >
            Next
          </button>
        )}
      </div>
    </div>
  );
}