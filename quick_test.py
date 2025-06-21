#!/usr/bin/env python3
"""
Quick test of the enhanced error recovery system
"""

import requests
import json

def quick_test():
    """Quick test of the FADD_TO error fix."""
    
    url = "http://localhost:5004/api/generate"
    
    # Test the exact prompt that caused the FADD_TO error
    test_data = {
        "prompt": "君の方が可愛いよ",
        "language": "ja", 
        "video_mode": True
    }
    
    print("🧪 Testing FADD_TO Error Fix")
    print(f"📝 Prompt: {test_data['prompt']}")
    print("🔄 Sending request...")
    
    try:
        response = requests.post(url, json=test_data, timeout=60)
        
        if response.status_code == 200:
            result = response.json()
            if result.get('success'):
                print("✅ SUCCESS: Request completed without FADD_TO error!")
                if 'video_url' in result:
                    print(f"🎥 Video generated: {result['video_url']}")
                else:
                    print("📄 Response received (no video URL)")
            else:
                print(f"❌ FAILED: {result.get('error', 'Unknown error')}")
                if 'FADD_TO' in str(result.get('error', '')):
                    print("🚨 FADD_TO error still occurring!")
                else:
                    print("✅ No FADD_TO error detected")
        else:
            print(f"❌ HTTP Error: {response.status_code}")
            print(f"Response: {response.text[:200]}...")
            
    except requests.exceptions.ConnectionError:
        print("❌ Connection failed - make sure Flask app is running on port 5004")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # Test performance stats
    print("\n📊 Checking Performance Stats...")
    try:
        stats_response = requests.get("http://localhost:5004/api/performance-stats")
        if stats_response.status_code == 200:
            stats = stats_response.json()
            print("📈 Error Recovery Metrics:")
            error_metrics = [
                'animation_errors_fixed', 'unicode_errors_fixed', 
                'file_path_errors_fixed', 'name_errors_prevented'
            ]
            for metric in error_metrics:
                if metric in stats and stats[metric] > 0:
                    print(f"   ✅ {metric}: {stats[metric]}")
        else:
            print(f"❌ Could not fetch stats: {stats_response.status_code}")
    except:
        print("❌ Could not fetch performance stats")

if __name__ == "__main__":
    quick_test()