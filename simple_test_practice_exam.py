#!/usr/bin/env python3
"""
Simple test script for practice exam functionality
"""

import requests
import json
import time

def test_practice_exam_simple():
    """Test the practice exam endpoint with a simple request"""
    url = 'http://127.0.0.1:5000/api/chat'
    
    # Simple test data
    test_data = {
        'prompt': 'Create a practice exam about basic math',
        'practice_exam_mode': True,
        'num_questions': 3
    }
    
    print("Testing Practice Exam Functionality")
    print("=" * 40)
    print(f"Request URL: {url}")
    print(f"Request Data: {json.dumps(test_data, indent=2)}")
    print("\nSending request...")
    
    try:
        # Set a longer timeout for LLM response
        response = requests.post(url, json=test_data, timeout=60)
        
        print(f"\nResponse Status: {response.status_code}")
        
        if response.status_code == 200:
            response_data = response.json()
            print(f"\nResponse received successfully!")
            
            # Check for practice exam specific fields
            if 'questions' in response_data:
                questions = response_data['questions']
                print(f"\n✅ Found {len(questions)} questions")
                
                if len(questions) == 0:
                    print("❌ ERROR: Questions array is empty!")
                    print("This confirms the issue - no questions are being generated.")
                else:
                    print("✅ Questions generated successfully!")
                    for i, q in enumerate(questions, 1):
                        print(f"\nQuestion {i}: {q.get('question', 'N/A')}")
                        print(f"Options: {q.get('options', 'N/A')}")
                        print(f"Correct Answer: {q.get('correct_answer', 'N/A')}")
            else:
                print("❌ No 'questions' field in response")
                print(f"Available fields: {list(response_data.keys())}")
                
            # Check for exam metadata
            if 'exam_title' in response_data:
                print(f"✅ Exam Title: {response_data['exam_title']}")
            if 'title' in response_data:
                print(f"✅ Title: {response_data['title']}")
                
        else:
            print(f"❌ Request failed with status {response.status_code}")
            print(f"Response: {response.text}")
            
    except requests.exceptions.ConnectionError:
        print("❌ Connection failed. Make sure the server is running on 127.0.0.1:5000")
        print("Start the server with: python3 app_final.py")
    except requests.exceptions.Timeout:
        print("❌ Request timed out after 60 seconds")
    except Exception as e:
        print(f"❌ Unexpected error: {e}")

if __name__ == '__main__':
    test_practice_exam_simple()