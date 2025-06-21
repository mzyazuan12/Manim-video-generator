#!/usr/bin/env python3
"""
Simple test server for practice exam functionality
"""

from flask import Flask, request, jsonify
import json
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)

@app.route('/api/chat', methods=['POST'])
def chat():
    """Handle chat requests including practice exam mode"""
    try:
        data = request.get_json()
        logger.info(f"Received request: {data}")
        
        if not data:
            return jsonify({'error': 'No JSON data provided'}), 400
            
        prompt = data.get('prompt', '')
        practice_exam_mode = data.get('practice_exam_mode', False)
        num_questions = data.get('num_questions', 5)
        
        logger.info(f"Practice exam mode: {practice_exam_mode}")
        logger.info(f"Number of questions: {num_questions}")
        
        if practice_exam_mode:
            # Generate mock practice exam questions
            questions = []
            for i in range(num_questions):
                question = {
                    'question': f'Sample question {i+1} about {prompt}',
                    'options': [
                        f'Option A for question {i+1}',
                        f'Option B for question {i+1}',
                        f'Option C for question {i+1}',
                        f'Option D for question {i+1}'
                    ],
                    'correct_answer': 'A',
                    'explanation': f'This is the explanation for question {i+1}'
                }
                questions.append(question)
            
            response = {
                'questions': questions,
                'exam_title': f'Practice Exam: {prompt}',
                'total_questions': num_questions,
                'practice_exam_mode': True
            }
            
            logger.info(f"Generated {len(questions)} questions")
            return jsonify(response)
        else:
            # Regular chat response
            response = {
                'response': f'This is a regular chat response to: {prompt}',
                'practice_exam_mode': False
            }
            return jsonify(response)
            
    except Exception as e:
        logger.error(f"Error processing request: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({'status': 'healthy', 'service': 'test-server'})

if __name__ == '__main__':
    print("Starting test server for practice exam functionality...")
    print("Server will run on http://127.0.0.1:5000")
    print("Press Ctrl+C to stop")
    
    try:
        app.run(host='127.0.0.1', port=5000, debug=True, threaded=True)
    except KeyboardInterrupt:
        print("\nServer stopped by user")
    except Exception as e:
        print(f"Server error: {e}")