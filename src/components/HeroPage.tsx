import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useUser, SignedIn, SignedOut, UserButton } from '@clerk/clerk-react';
import { Bot, Video, BookOpen, Zap, Users, Star, ArrowRight, Play } from 'lucide-react';
import { useTheme } from './ThemeProvider';

export function HeroPage() {
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const { isSignedIn } = useUser();

  const features = [
    {
      icon: <Video className="w-8 h-8" />,
      title: "AI-Generated Videos",
      description: "Transform any topic into engaging animated videos using advanced Manim animations"
    },
    {
      icon: <BookOpen className="w-8 h-8" />,
      title: "Interactive Flashcards",
      description: "Create personalized flashcard sets for effective spaced repetition learning"
    },
    {
      icon: <Zap className="w-8 h-8" />,
      title: "Instant Explanations",
      description: "Get clear, comprehensive explanations on any subject in seconds"
    },
    {
      icon: <Users className="w-8 h-8" />,
      title: "Personalized Learning",
      description: "Adaptive AI that adjusts to your learning style and pace"
    }
  ];

  const testimonials = [
    {
      name: "Sarah Chen",
      role: "Computer Science Student",
      content: "TutorGPT helped me understand complex algorithms through visual animations. Game changer!",
      rating: 5
    },
    {
      name: "Dr. Michael Rodriguez",
      role: "Physics Professor",
      content: "I use TutorGPT to create engaging content for my lectures. Students love the visual approach.",
      rating: 5
    },
    {
      name: "Emma Thompson",
      role: "High School Teacher",
      content: "The flashcard feature is incredible for helping students prepare for exams.",
      rating: 5
    }
  ];

  return (
    <div className="min-h-screen bg-white dark:bg-black">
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
            <div className="flex items-center space-x-4">
              <button
                onClick={toggleTheme}
                className="p-2 rounded-md text-gray-500 dark:text-gray-400 hover:text-gray-900 dark:hover:text-white transition-colors"
              >
                {theme === 'dark' ? '☀️' : '🌙'}
              </button>
              <SignedIn>
                <UserButton 
                  appearance={{
                    elements: {
                      avatarBox: "w-10 h-10"
                    }
                  }}
                  afterSignOutUrl="/"
                />
              </SignedIn>
              <SignedOut>
                <Link
                  to="/sign-in"
                  className="px-4 py-2 bg-red-600 text-white font-medium rounded-lg hover:bg-red-700 transition-colors"
                >
                  Sign In
                </Link>
              </SignedOut>
            </div>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="py-20 px-4 sm:px-6 lg:px-8 relative overflow-hidden">
        <div className="absolute inset-0 flex justify-center items-center z-0 opacity-40">
          <video
            autoPlay
            loop
            muted
            className="w-full h-full object-cover"
            src="/Anime_student_struggling_202505311821.mp4"
          >
            Your browser does not support the video tag.
          </video>
        </div>
        <div className="max-w-7xl mx-auto text-center relative z-10">
          <h1 className="text-5xl md:text-6xl font-bold text-gray-900 dark:text-white mb-6">
            Learn Anything with
            <span className="text-red-600 block">AI-Powered Visuals</span>
          </h1>
          <p className="text-xl text-gray-600 dark:text-white mb-8 max-w-3xl mx-auto">
            Transform complex topics into engaging animated videos, interactive flashcards, and personalized explanations. 
            Your AI tutor that adapts to your learning style.
          </p>
          <div className="flex flex-col sm:flex-row gap-4 justify-center">
            <SignedIn>
              <Link
                to="/chat"
                className="inline-flex items-center px-8 py-4 bg-red-600 text-white font-semibold rounded-lg hover:bg-red-700 transition-colors"
              >
                Go to Chat
                <ArrowRight className="ml-2 w-5 h-5" />
              </Link>
            </SignedIn>
            <SignedOut>
              <Link
                to="/sign-in"
                className="inline-flex items-center px-8 py-4 bg-red-600 text-white font-semibold rounded-lg hover:bg-red-700 transition-colors"
              >
                Get Started
                <ArrowRight className="ml-2 w-5 h-5" />
              </Link>
            </SignedOut>
            <button className="inline-flex items-center px-8 py-4 border border-gray-300 dark:border-gray-600 text-gray-700 dark:text-white font-semibold rounded-lg hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors">
              <Play className="mr-2 w-5 h-5" />
              Watch Demo
            </button>
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section className="py-20 bg-gray-50 dark:bg-black border-t border-gray-200 dark:border-gray-700">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center mb-16">
            <h2 className="text-4xl font-bold text-gray-900 dark:text-white mb-4">
              Powerful Learning Features
            </h2>
            <p className="text-xl text-gray-600 dark:text-white max-w-2xl mx-auto">
              Everything you need to master any subject, powered by cutting-edge AI technology
            </p>
          </div>
          <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-8">
            {features.map((feature, index) => (
              <div key={index} className="text-center p-6 bg-white dark:bg-black rounded-lg border border-gray-200 dark:border-gray-700 hover:shadow-lg transition-shadow">
                <div className="text-red-600 mb-4 flex justify-center">
                  {feature.icon}
                </div>
                <h3 className="text-xl font-semibold text-gray-900 dark:text-white mb-2">
                  {feature.title}
                </h3>
                <p className="text-gray-600 dark:text-white">
                  {feature.description}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Testimonials Section */}
      <section className="py-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center mb-16">
            <h2 className="text-4xl font-bold text-gray-900 dark:text-white mb-4">
              Loved by Learners Worldwide
            </h2>
            <p className="text-xl text-gray-600 dark:text-white max-w-2xl mx-auto">
              Join thousands of students and educators who are transforming their learning experience
            </p>
          </div>
          <div className="grid md:grid-cols-3 gap-8">
            {testimonials.map((testimonial, index) => (
              <div key={index} className="bg-white dark:bg-black p-6 rounded-lg border border-gray-200 dark:border-gray-700 hover:shadow-lg transition-shadow">
                <div className="flex mb-4">
                  {[...Array(testimonial.rating)].map((_, i) => (
                    <Star key={i} className="w-5 h-5 text-yellow-400 fill-current" />
                  ))}
                </div>
                <p className="text-gray-600 dark:text-white mb-4 italic">
                  "{testimonial.content}"
                </p>
                <div>
                  <p className="font-semibold text-gray-900 dark:text-white">{testimonial.name}</p>
                  <p className="text-sm text-gray-500 dark:text-white">{testimonial.role}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="py-20 bg-red-600">
        <div className="max-w-4xl mx-auto text-center px-4 sm:px-6 lg:px-8">
          <h2 className="text-4xl font-bold text-white mb-4">
            Ready to Transform Your Learning?
          </h2>
          <p className="text-xl text-red-100 mb-8">
            Start your personalized learning journey today. No credit card required.
          </p>
          <SignedIn>
            <Link
              to="/chat"
              className="inline-flex items-center px-8 py-4 bg-white text-red-600 font-semibold rounded-lg hover:bg-gray-100 transition-colors"
            >
              Start Learning Now
              <ArrowRight className="ml-2 w-5 h-5" />
            </Link>
          </SignedIn>
          <SignedOut>
            <Link
              to="/sign-in"
              className="inline-flex items-center px-8 py-4 bg-white text-red-600 font-semibold rounded-lg hover:bg-gray-100 transition-colors"
            >
              Start Learning Now
              <ArrowRight className="ml-2 w-5 h-5" />
            </Link>
          </SignedOut>
        </div>
      </section>

      {/* Footer */}
      <footer className="bg-gray-900 text-white py-12">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col md:flex-row justify-between items-center">
            <div className="flex items-center space-x-2 mb-4 md:mb-0">
              <Bot className="w-6 h-6 text-red-400" />
              <span className="text-xl font-bold">TutorGPT</span>
            </div>
            <div className="text-gray-400 text-sm">
              © 2024 TutorGPT. Empowering learners with AI.
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}