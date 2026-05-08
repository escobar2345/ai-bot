#!/usr/bin/env python3
"""
Quick diagnostic to test the /chat endpoint and see what's being returned
"""
import requests
import json
import sys

# Test the local endpoint first
LOCAL_URL = "http://localhost:8000/chat"
TEST_REQUEST = {
    "user_id": "test_user",
    "message": "Hello, what's 2+2?",
    "symbol": None,
    "visual_analysis_report": None
}

print("=" * 60)
print("TESTING /chat ENDPOINT")
print("=" * 60)

try:
    print(f"\n🔄 Sending POST request to {LOCAL_URL}")
    print(f"📦 Payload: {json.dumps(TEST_REQUEST, indent=2)}")
    
    response = requests.post(LOCAL_URL, json=TEST_REQUEST, timeout=45)
    
    print(f"\n✅ Response Status Code: {response.status_code}")
    print(f"📋 Response Headers: {dict(response.headers)}")
    print(f"\n📨 Response Body:")
    print(json.dumps(response.json(), indent=2))
    
    # Check response structure
    if response.status_code == 200:
        data = response.json()
        if "response" in data:
            print(f"\n✅ 'response' key found!")
            print(f"   Response length: {len(data['response'])} characters")
            if len(data['response']) == 0:
                print("   ⚠️  WARNING: Response is EMPTY!")
        else:
            print(f"\n❌ 'response' key NOT found in response!")
            print(f"   Available keys: {list(data.keys())}")
    else:
        print(f"\n❌ Error status code: {response.status_code}")
        
except requests.exceptions.Timeout:
    print(f"\n❌ TIMEOUT after 45 seconds - API is not responding!")
    print("   Check if api_server.py is running: python api_server.py")
except requests.exceptions.ConnectionError:
    print(f"\n❌ CONNECTION ERROR - Cannot reach {LOCAL_URL}")
    print("   Make sure API server is running: python api_server.py")
except Exception as e:
    print(f"\n❌ ERROR: {type(e).__name__}: {str(e)}")

print("\n" + "=" * 60)
