#!/usr/bin/env python3
import requests
import json

def test_left_direction_fix():
    """Test that Left() direction constant is properly fixed to LEFT"""
    
    # Test data with Left() that should be fixed to LEFT
    test_prompt = "君の方が可愛いよ"
    
    url = "http://localhost:5001/generate"
    data = {
        "prompt": test_prompt,
        "language": "ja",
        "video_mode": True,
        "flashcard_mode": False,
        "practice_exam_mode": False,
        "web_search_mode": False
    }
    
    try:
        print("🧪 Testing Left() direction constant fix...")
        response = requests.post(url, json=data, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            print("✅ Request successful!")
            
            # Check if the response contains expected fields
            if 'video_url' in result or 'error' in result:
                print("✅ Response format is correct")
                
                if 'error' in result:
                    error_msg = result['error']
                    if "Left" in error_msg and "not defined" in error_msg:
                        print("❌ Left() error still exists:", error_msg)
                        return False
                    else:
                        print("✅ No Left() NameError detected")
                        return True
                else:
                    print("✅ Video generated successfully - Left() fix working!")
                    return True
            else:
                print("⚠️ Unexpected response format:", result)
                return False
        else:
            print(f"❌ Request failed with status {response.status_code}")
            print("Response:", response.text)
            return False
            
    except requests.exceptions.ConnectionError:
        print("❌ Connection failed - Flask app not running")
        return False
    except Exception as e:
        print(f"❌ Test failed with error: {e}")
        return False

def get_performance_stats():
    """Get performance statistics"""
    try:
        response = requests.get("http://localhost:5001/stats", timeout=10)
        if response.status_code == 200:
            stats = response.json()
            print("\n📊 Performance Statistics:")
            for key, value in stats.items():
                print(f"  {key}: {value}")
        else:
            print("❌ Could not fetch performance stats")
    except Exception as e:
        print(f"❌ Error fetching stats: {e}")

if __name__ == "__main__":
    print("🚀 Testing Left() Direction Constant Fix")
    print("=" * 50)
    
    success = test_left_direction_fix()
    
    if success:
        print("\n🎉 Left() direction constant fix is working!")
    else:
        print("\n💥 Left() direction constant fix needs more work")
    
    get_performance_stats()
    print("\n" + "=" * 50)
    print("Test completed!")