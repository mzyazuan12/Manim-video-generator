#!/usr/bin/env python3
"""
Test script for practice exam functionality
Run this while the server is running in another terminal
"""

import requests
import json
import time

def test_practice_exam():
    """Test the practice exam endpoint"""
    url = 'http://127.0.0.1:5000/api/chat'
    
    # Test data
    test_data = {
        'prompt': 'Create a practice exam about Python programming basics',
        'practice_exam_mode': True,
        'num_questions': 5,
        'difficulty': 'medium',
        'session_id': 'test_session_practice_exam'
    }
    
    print("Testing Practice Exam Functionality")
    print("=" * 40)
    print(f"Request URL: {url}")
    print(f"Request Data: {json.dumps(test_data, indent=2)}")
    print("\nSending request...")
    
    try:
        response = requests.post(url, json=test_data, timeout=30)
        
        print(f"\nResponse Status: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        
        if response.status_code == 200:
            response_data = response.json()
            print(f"\nResponse Data:")
            print(json.dumps(response_data, indent=2))
            
            # Check for practice exam specific fields
            if 'questions' in response_data:
                questions = response_data['questions']
                print(f"\n✅ Found {len(questions)} questions")
                
                if len(questions) == 0:
                    print("❌ ERROR: Questions array is empty!")
                    print("This is the issue you're experiencing.")
                else:
                    print("✅ Questions generated successfully")
                    for i, q in enumerate(questions[:2], 1):  # Show first 2 questions
                        print(f"\nQuestion {i}: {q.get('question', 'N/A')}")
                        print(f"Options: {q.get('options', 'N/A')}")
            else:
                print("❌ No 'questions' field in response")
                
            # Check for exam metadata
            exam_fields = ['exam_title', 'title', 'description', 'difficulty']
            for field in exam_fields:
                if field in response_data:
                    print(f"✅ {field}: {response_data[field]}")
                    
        else:
            print(f"❌ Request failed with status {response.status_code}")
            print(f"Response: {response.text}")
            
    except requests.exceptions.ConnectionError:
        print("❌ Connection failed. Make sure the server is running on localhost:5000")
        print("Start the server with: python3 app_final.py")
    except requests.exceptions.Timeout:
        print("❌ Request timed out after 30 seconds")
    except Exception as e:
        print(f"❌ Unexpected error: {e}")

def test_regular_chat():
    """Test regular chat for comparison"""
    url = 'http://127.0.0.1:5000/api/chat'
    
    test_data = {
        'prompt': 'Explain Python variables',
        'practice_exam_mode': False,
        'session_id': 'test_session_regular_chat'
    }
    
    print("\n\nTesting Regular Chat (for comparison)")
    print("=" * 40)
    
    try:
        response = requests.post(url, json=test_data, timeout=30)
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            response_data = response.json()
            print("✅ Regular chat working")
            if 'response' in response_data:
                print(f"Response length: {len(response_data['response'])} characters")
        else:
            print(f"❌ Regular chat failed: {response.status_code}")
            
    except Exception as e:
        print(f"❌ Regular chat error: {e}")

if __name__ == '__main__':
    test_practice_exam()
    test_regular_chat()
    
    print("\n" + "=" * 50)
    print("Test completed. Check the server logs for detailed debug information.")
    print("Look for lines containing 'practice exam' or 'exam_data' in the server output.")