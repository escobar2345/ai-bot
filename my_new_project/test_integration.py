#!/usr/bin/env python3
"""
Integration test and setup helper for Quossi ClawdBot + FastAPI + WhatsApp
"""

import asyncio
import os
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

try:
    from fastapi_bridge import get_bridge
    from whatsapp_integration import get_whatsapp_client
except ImportError as e:
    print(f"❌ Import error: {e}")
    print("Make sure fastapi_bridge.py and whatsapp_integration.py are in the same directory")
    sys.exit(1)


async def test_fastapi_connection():
    """Test connection to FastAPI server."""
    print("\n🔍 Testing FastAPI Connection...")
    
    try:
        bridge = await get_bridge()
        connected = await bridge.verify_connection()
        
        if connected:
            print("✅ FastAPI server is reachable")
            return True
        else:
            print("❌ FastAPI server connection failed")
            return False
    except Exception as e:
        print(f"❌ Connection error: {e}")
        return False


async def test_whatsapp_integration():
    """Test WhatsApp integration setup."""
    print("\n🔍 Testing WhatsApp Integration...")
    
    try:
        bridge = await get_bridge()
        status = await bridge.check_whatsapp_status()
        
        if status.get("available"):
            print("✅ WhatsApp integration is available")
            print(f"   Provider: {status.get('provider')}")
            print(f"   Phone: {status.get('phone_number')}")
            print(f"   Connected: {status.get('connected')}")
            return True
        else:
            print("⚠️  WhatsApp integration not available")
            print("   You may need to configure WhatsApp provider settings")
            return False
    except Exception as e:
        print(f"❌ WhatsApp test error: {e}")
        return False


async def test_chat_functionality():
    """Test chat with Trading Assistant."""
    print("\n🔍 Testing Chat Functionality...")
    
    try:
        bridge = await get_bridge()
        
        response = await bridge.send_chat_message(
            user_id="test_user_integration",
            message="Hello, can you respond to test the connection?"
        )
        
        if response.get("response"):
            print("✅ Chat is working")
            print(f"   Response: {response.get('response')[:100]}...")
            return True
        elif response.get("error"):
            print(f"⚠️  Chat returned error: {response.get('error')}")
            return False
        else:
            print(f"⚠️  Unexpected response: {response}")
            return False
    except Exception as e:
        print(f"❌ Chat test error: {e}")
        return False


async def test_whatsapp_send():
    """Test WhatsApp message sending."""
    print("\n🔍 Testing WhatsApp Send...")
    
    phone = os.getenv("TEST_WHATSAPP_NUMBER")
    if not phone:
        print("⚠️  Skipping - TEST_WHATSAPP_NUMBER not set in .env")
        print("   Add TEST_WHATSAPP_NUMBER=+1234567890 to .env to test")
        return None
    
    try:
        bridge = await get_bridge()
        
        result = await bridge.send_whatsapp_message(
            user_id="test_user_integration",
            phone_number=phone,
            message="Integration test message from Quossi"
        )
        
        if result.get("success"):
            print("✅ WhatsApp message sent successfully")
            print(f"   Message ID: {result.get('message_id')}")
            return True
        else:
            print(f"❌ WhatsApp send failed: {result.get('error')}")
            return False
    except Exception as e:
        print(f"❌ WhatsApp send error: {e}")
        return False


async def check_env_setup():
    """Check if .env is properly configured."""
    print("\n🔍 Checking Environment Configuration...")
    
    required_vars = {
        "FASTAPI_BASE_URL": "FastAPI server URL",
        "WHATSAPP_PROVIDER": "WhatsApp provider (twilio/messagebird/custom)",
        "WHATSAPP_PHONE_NUMBER": "Your WhatsApp business number",
    }
    
    optional_vars = {
        "FASTAPI_AUTH_TOKEN": "FastAPI authentication token",
        "WHATSAPP_TWILIO_API_KEY": "Twilio account SID (if using Twilio)",
        "WHATSAPP_MESSAGEBIRD_API_KEY": "MessageBird API key (if using MessageBird)",
    }
    
    all_set = True
    
    print("\nRequired Variables:")
    for var, description in required_vars.items():
        value = os.getenv(var)
        if value:
            print(f"  ✅ {var}: {description}")
        else:
            print(f"  ❌ {var}: {description} - NOT SET")
            all_set = False
    
    print("\nOptional Variables:")
    for var, description in optional_vars.items():
        value = os.getenv(var)
        if value:
            print(f"  ✅ {var}: {description} (configured)")
        else:
            print(f"  ⚠️  {var}: {description} (not set)")
    
    return all_set


async def run_full_test():
    """Run full integration test suite."""
    print("=" * 60)
    print("🚀 QUOSSI CLAWDBOT + FASTAPI + WHATSAPP INTEGRATION TEST")
    print("=" * 60)
    
    # Check environment
    env_ok = await check_env_setup()
    
    if not env_ok:
        print("\n⚠️  Some required environment variables are not set.")
        print("   Please configure your .env file before running tests.")
        return False
    
    # Run tests
    results = {}
    
    results["fastapi"] = await test_fastapi_connection()
    results["whatsapp"] = await test_whatsapp_integration()
    
    if results["fastapi"]:
        results["chat"] = await test_chat_functionality()
    else:
        print("\n⏭️  Skipping chat test - FastAPI not reachable")
        results["chat"] = None
    
    results["send"] = await test_whatsapp_send()
    
    # Summary
    print("\n" + "=" * 60)
    print("📊 TEST SUMMARY")
    print("=" * 60)
    
    for test_name, result in results.items():
        if result is True:
            status = "✅ PASS"
        elif result is False:
            status = "❌ FAIL"
        else:
            status = "⏭️  SKIP"
        print(f"  {test_name.upper():15} {status}")
    
    # Final verdict
    critical_pass = results.get("fastapi") and results.get("whatsapp")
    
    if critical_pass:
        print("\n✅ Integration is ready to use!")
        print("\nNext steps:")
        print("  1. Start FastAPI server: uvicorn api_server:app --reload")
        print("  2. Start Quossi: npm run dev")
        print("  3. Use fastapi_bridge in your Quossi app")
        return True
    else:
        print("\n❌ Integration test failed. Check errors above.")
        return False


if __name__ == "__main__":
    success = asyncio.run(run_full_test())
    sys.exit(0 if success else 1)
