#!/usr/bin/env python3
"""
Verify that the response flow is working correctly
Run this AFTER starting api_server.py to diagnose response issues
"""
import requests
import json
import time

def test_response_flow():
    LOCAL_URL = "http://localhost:8000/chat"
    
    print("=" * 80)
    print("RESPONSE FLOW VERIFICATION TEST")
    print("=" * 80)
    print("\n✅ This script will:")
    print("   1. Send a test message to /chat endpoint")
    print("   2. Verify response format")
    print("   3. Show you server logs")
    print("\n" + "=" * 80)
    
    test_request = {
        "user_id": "test_diagnostic",
        "message": "Say 'Hello from Gemma!'",
        "symbol": None,
        "visual_analysis_report": None
    }
    
    print(f"\n📤 Sending test message...")
    print(f"   URL: {LOCAL_URL}")
    print(f"   Message: {test_request['message']}")
    
    try:
        start_time = time.time()
        response = requests.post(
            LOCAL_URL,
            json=test_request,
            timeout=45
        )
        elapsed = time.time() - start_time
        
        print(f"\n⏱️  Response Time: {elapsed:.2f} seconds")
        print(f"📊 Status Code: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            
            print(f"\n✅ SUCCESS! Response received:")
            print(f"   Keys in response: {list(data.keys())}")
            
            if "response" in data:
                response_text = data["response"]
                print(f"\n📝 AI Response ({len(response_text)} chars):")
                print(f"   {response_text}")
                
                if len(response_text) > 0:
                    print(f"\n✅ RESPONSE FLOW IS WORKING!")
                else:
                    print(f"\n⚠️  Response is empty! Check LM Studio")
            else:
                print(f"❌ 'response' key missing from response!")
                print(f"   Received: {json.dumps(data, indent=2)}")
                
        elif response.status_code == 503:
            print(f"\n❌ Status 503: Trading Assistant not initialized")
            print(f"   Check that api_server.py startup completed successfully")
            
        elif response.status_code == 504:
            print(f"\n❌ Status 504: Timeout")
            print(f"   LM Studio is too slow")
            print(f"   Try with a simpler model or check system resources")
            
        else:
            print(f"\n❌ Unexpected status: {response.status_code}")
            print(f"   Response: {response.text[:200]}")
            
    except requests.exceptions.Timeout:
        print(f"\n❌ TIMEOUT - Request took >45 seconds")
        print(f"   This means LM Studio is not responding")
        print(f"   Check:")
        print(f"   1. Is LM Studio running and listening on localhost:1234?")
        print(f"   2. Is the model loaded?")
        print(f"   3. Check system resources (RAM, CPU)")
        
    except requests.exceptions.ConnectionError:
        print(f"\n❌ CONNECTION ERROR")
        print(f"   Cannot reach {LOCAL_URL}")
        print(f"   Make sure api_server.py is running!")
        print(f"   Run: cd my_new_project && python api_server.py")
        
    except Exception as e:
        print(f"\n❌ ERROR: {type(e).__name__}: {str(e)}")
    
    print("\n" + "=" * 80)
    print("CHECK YOUR SERVER LOGS (PowerShell running api_server.py) FOR:")
    print("   🔄 [CHAT] Calling AI with message")
    print("   📥 [CHAT] AI Response received")
    print("   🔄 [AI_CALL] Sending to LM Studio")
    print("   ✅ [AI_RESPONSE] Got response")
    print("   ✅ [API] Returning valid response")
    print("=" * 80)

if __name__ == "__main__":
    test_response_flow()
