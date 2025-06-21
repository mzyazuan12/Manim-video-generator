#!/usr/bin/env python3
"""
Comprehensive Error Recovery Test Suite
Tests all the enhanced error handling and debugging capabilities
"""

import requests
import json
import time

def test_error_recovery():
    """Test the enhanced error recovery system with various problematic inputs."""
    
    base_url = "http://localhost:5004"
    
    # Test cases that previously caused errors
    test_cases = [
        {
            "name": "FADD_TO Animation Error",
            "prompt": "君の方が可愛いよ",  # This previously caused FADD_TO error
            "language": "ja",
            "expected_fixes": ["animation_errors_fixed", "unicode_errors_fixed"]
        },
        {
            "name": "Invalid File Path Error", 
            "prompt": "Create a heart animation with SVG",
            "language": "en",
            "expected_fixes": ["file_path_errors_fixed"]
        },
        {
            "name": "Unicode Escape Sequences",
            "prompt": "Create text with special characters: \\w0f93\\u53a1",
            "language": "en", 
            "expected_fixes": ["unicode_errors_fixed"]
        },
        {
            "name": "Multiple Animation Errors",
            "prompt": "Use FADEIN, FADEOUT, TRANSFORM animations",
            "language": "en",
            "expected_fixes": ["animation_errors_fixed", "name_errors_prevented"]
        }
    ]
    
    print("🔧 Testing Enhanced Error Recovery System")
    print("=" * 50)
    
    # Get initial performance stats
    try:
        stats_response = requests.get(f"{base_url}/api/performance-stats")
        initial_stats = stats_response.json() if stats_response.status_code == 200 else {}
        print(f"📊 Initial Performance Stats: {initial_stats}")
    except:
        print("⚠️  Could not fetch initial stats")
        initial_stats = {}
    
    results = []
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\n🧪 Test {i}: {test_case['name']}")
        print(f"   Prompt: {test_case['prompt']}")
        
        try:
            # Make request
            response = requests.post(f"{base_url}/api/generate", 
                json={
                    "prompt": test_case['prompt'],
                    "language": test_case['language'],
                    "video_mode": True
                },
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                if result.get('success'):
                    print(f"   ✅ Success: Video generated")
                    if 'video_url' in result:
                        print(f"   🎥 Video URL: {result['video_url']}")
                    results.append({"test": test_case['name'], "status": "success"})
                else:
                    print(f"   ❌ Failed: {result.get('error', 'Unknown error')}")
                    results.append({"test": test_case['name'], "status": "failed", "error": result.get('error')})
            else:
                print(f"   ❌ HTTP Error: {response.status_code}")
                results.append({"test": test_case['name'], "status": "http_error", "code": response.status_code})
                
        except Exception as e:
            print(f"   ❌ Exception: {str(e)}")
            results.append({"test": test_case['name'], "status": "exception", "error": str(e)})
        
        # Wait between tests
        time.sleep(2)
    
    # Get final performance stats
    print("\n📈 Final Performance Analysis")
    print("=" * 30)
    
    try:
        stats_response = requests.get(f"{base_url}/api/performance-stats")
        if stats_response.status_code == 200:
            final_stats = stats_response.json()
            print(f"📊 Final Performance Stats:")
            
            for key, value in final_stats.items():
                if key in initial_stats:
                    change = value - initial_stats[key]
                    if change > 0:
                        print(f"   {key}: {value} (+{change})")
                    else:
                        print(f"   {key}: {value}")
                else:
                    print(f"   {key}: {value}")
                    
            # Highlight error recovery metrics
            error_metrics = [
                'animation_errors_fixed', 'unicode_errors_fixed', 
                'file_path_errors_fixed', 'emergency_fallbacks', 'name_errors_prevented'
            ]
            
            print("\n🛠️  Error Recovery Metrics:")
            for metric in error_metrics:
                if metric in final_stats:
                    count = final_stats[metric] - initial_stats.get(metric, 0)
                    if count > 0:
                        print(f"   ✅ {metric}: {count} errors fixed")
                        
        else:
            print(f"❌ Could not fetch final stats: {stats_response.status_code}")
            
    except Exception as e:
        print(f"❌ Error fetching final stats: {e}")
    
    # Summary
    print("\n📋 Test Summary")
    print("=" * 20)
    
    success_count = sum(1 for r in results if r['status'] == 'success')
    total_count = len(results)
    
    print(f"✅ Successful tests: {success_count}/{total_count}")
    print(f"📊 Success rate: {(success_count/total_count)*100:.1f}%")
    
    if success_count == total_count:
        print("\n🎉 All error recovery tests passed!")
        print("🔧 Enhanced debugging system is working correctly")
    else:
        print("\n⚠️  Some tests failed - check error recovery implementation")
        for result in results:
            if result['status'] != 'success':
                print(f"   ❌ {result['test']}: {result.get('error', result['status'])}")

if __name__ == "__main__":
    print("🚀 Starting Enhanced Error Recovery Test Suite")
    print("Make sure the Flask app is running on localhost:5004")
    print()
    
    try:
        test_error_recovery()
    except KeyboardInterrupt:
        print("\n⏹️  Test interrupted by user")
    except Exception as e:
        print(f"\n💥 Test suite error: {e}")
    
    print("\n🏁 Test suite completed")