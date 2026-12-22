#!/usr/bin/env python3

import os
import requests
import json
import time

def test_gemini_integration():
    """Test the Gemini API integration in the Flask app."""
    
    base_url = "http://127.0.0.1:5001"
    
    print("🧪 Testing Gemini API Integration...")
    print("=" * 50)
    
    # Test 1: Simple video generation request
    print("\n1. Testing video generation with Gemini...")
    
    video_request = {
        "message": "Create a simple animation showing a circle moving from left to right",
        "language": "en"
    }
    
    try:
        response = requests.post(
            f"{base_url}/api/generate-video",
            json=video_request,
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Video generation request accepted")
            print(f"   Task ID: {result.get('task_id', 'N/A')}")
            print(f"   Status: {result.get('status', 'N/A')}")
        else:
            print(f"❌ Video generation failed: {response.status_code}")
            print(f"   Error: {response.text}")
            
    except Exception as e:
        print(f"❌ Video generation test failed: {e}")
    
    # Test 2: Voice chat with Gemini
    print("\n2. Testing voice chat with Gemini...")
    
    chat_request = {
        "message": "Hello, can you explain what Manim is?",
        "language": "en"
    }
    
    try:
        response = requests.post(
            f"{base_url}/api/voice-chat",
            json=chat_request,
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Voice chat successful")
            print(f"   Response: {result.get('response', 'N/A')[:100]}...")
            print(f"   Language: {result.get('language', 'N/A')}")
        else:
            print(f"❌ Voice chat failed: {response.status_code}")
            print(f"   Error: {response.text}")
            
    except Exception as e:
        print(f"❌ Voice chat test failed: {e}")
    
    # Test 3: Check app health
    print("\n3. Testing app health...")
    
    try:
        response = requests.get(f"{base_url}/", timeout=10)
        
        if response.status_code == 200:
            print(f"✅ App is healthy and responding")
        else:
            print(f"❌ App health check failed: {response.status_code}")
            
    except Exception as e:
        print(f"❌ App health test failed: {e}")
    
    print("\n" + "=" * 50)
    print("🎉 Gemini API integration test completed!")
    print("\nNote: The app is now using Google Gemini 2.5 Flash instead of OpenRouter")
    print("API key: set" if os.getenv("GEMINI_API_KEY") else "API key: missing")

if __name__ == "__main__":
    test_gemini_integration()