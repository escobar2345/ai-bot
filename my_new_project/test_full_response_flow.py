#!/usr/bin/env python3
"""
Comprehensive test for the /chat endpoint to diagnose response issues
Run this after starting api_server.py to test the full response flow
"""
import requests
import json
import time
import asyncio
from pathlib import Path

def test_chat_endpoint():
    """Test the /chat endpoint with timing"""
    
    LOCAL_URL = "http://localhost:8000/chat"
    
    test_cases = [
        {
            "name": "Simple greeting",
            "request": {
                "user_id": "test_user_1",
                "message": "Hello, how are you?",
                "symbol": None,
                "visual_analysis_report": None
            }
        },
        {
            "name": "Trading question",
            "request": {
                "user_id": "test_user_2",
                "message": "What's the current price of BTCUSDT?",
                "symbol": "BTCUSDT",
                "visual_analysis_report": None
            }
        },
        {
            "name": "Simple math",
            "request": {
                "user_id": "test_user_3",
                "message": "What is 2+2?",
                "symbol": None,
                "visual_analysis_report": None
            }
        },
    ]
    
    print("=" * 80)
    print("TESTING /chat ENDPOINT - Response Flow Diagnosis")
    print("=" * 80)
    
    for i, test in enumerate(test_cases, 1):
        print(f"\n[Test {i}] {test['name']}")
        print("-" * 80)
        
        try:
            print(f"📤 Sending: {test['request']['message']}")
            start_time = time.time()
            
            response = requests.post(
                LOCAL_URL, 
                json=test['request'], 
                timeout=45
            )
            
            elapsed = time.time() - start_time
            
            print(f"✅ Status Code: {response.status_code}")
            print(f"⏱️  Response Time: {elapsed:.2f} seconds")
            
            if response.status_code == 200:
                data = response.json()
                
                # Check response structure
                if "response" in data:
                    response_text = data["response"]
                    print(f"✅ Response key found!")
                    print(f"   Length: {len(response_text)} characters")
                    print(f"   Content: {response_text[:200]}{'...' if len(response_text) > 200 else ''}")
                    
                    if len(response_text) == 0:
                        print("   ⚠️  WARNING: Response is EMPTY!")
                    if len(response_text) > 5000:
                        print("   ⚠️  WARNING: Response is very long!")
                else:
                    print(f"❌ 'response' key NOT found!")
                    print(f"   Available keys: {list(data.keys())}")
                    print(f"   Full response: {json.dumps(data, indent=2)}")
                    
                # Check for error indicators
                if "error" in data or "detail" in data:
                    print(f"⚠️  Error in response: {data.get('error') or data.get('detail')}")
                    
            elif response.status_code == 503:
                print(f"❌ Status 503: API not initialized")
                print(f"   Detail: {response.json().get('detail', 'Unknown')}")
            elif response.status_code == 504:
                print(f"❌ Status 504: Timeout on server side")
                print(f"   Detail: {response.json().get('detail', 'Unknown')}")
            else:
                print(f"❌ Unexpected status code: {response.status_code}")
                print(f"   Response: {response.text[:500]}")
                
        except requests.exceptions.Timeout:
            print(f"❌ TIMEOUT - Request took >45 seconds!")
            print("   The API server is too slow or not responding")
            print("   Possible causes:")
            print("   1. LM Studio model is too large/slow")
            print("   2. Market data fetching is slow")
            print("   3. Vision analysis is slow")
            
        except requests.exceptions.ConnectionError:
            print(f"❌ CONNECTION ERROR - Cannot reach {LOCAL_URL}")
            print("   Make sure api_server.py is running!")
            print("   Run: python api_server.py")
            
        except Exception as e:
            print(f"❌ ERROR: {type(e).__name__}: {str(e)}")
    
    print("\n" + "=" * 80)
    print("Test Complete!")
    print("\nIf you're still getting timeouts:")
    print("1. Check that LM Studio is running and responding quickly")
    print("2. Try running the server with smaller model")
    print("3. Check your network connection")
    print("4. Review api_server.py logs for errors")
    print("=" * 80)

if __name__ == "__main__":
    test_chat_endpoint()
