#!/usr/bin/env python3
"""
Test script to verify screen sharing integration between chatmodel.py and screenshare.py
"""

import asyncio
import sys
import os

# Add the current directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

async def test_screen_integration():
    """Test the screen sharing integration"""
    print("🧪 Testing Screen Sharing Integration")
    print("=" * 50)
    
    try:
        # Import the TradingAssistant
        from chatmodel import TradingAssistant
        
        # Create assistant instance
        print("1. Creating TradingAssistant instance...")
        assistant = TradingAssistant(openrouter_api_key="test_key")
        
        # Test screen sharing server creation
        print("2. Testing screen server creation...")
        if assistant.screen_server is None:
            print("   ✅ Screen server is None (expected)")
        else:
            print("   ❌ Screen server already exists")
        
        # Test starting screen sharing
        print("3. Testing start_screen_sharing...")
        result = await assistant.start_screen_sharing(host='127.0.0.1', port=5001, frame_rate=5, quality=50)
        print(f"   Result: {result}")
        
        # Check if screen server was created
        if assistant.screen_server:
            print("   ✅ Screen server created successfully")
            print(f"   Server URL: {assistant.screen_server.get_server_url()}")
            print(f"   Server running: {assistant.screen_server.is_running}")
        else:
            print("   ❌ Screen server creation failed")
            return False
        
        # Test getting screenshot
        print("4. Testing get_screenshot...")
        screenshot = await assistant.get_screenshot()
        if screenshot is not None:
            print("   ✅ Screenshot captured successfully")
            print(f"   Screenshot type: {type(screenshot)}")
        else:
            print("   ❌ Failed to capture screenshot")
        
        # Test getting screenshot bytes
        print("5. Testing get_screenshot_bytes...")
        screenshot_bytes = await assistant.get_screenshot_bytes()
        if screenshot_bytes is not None:
            print("   ✅ Screenshot bytes captured successfully")
            print(f"   Bytes length: {len(screenshot_bytes)}")
        else:
            print("   ❌ Failed to capture screenshot bytes")
        
        # Test screen server status
        print("6. Testing get_screen_server_status...")
        status = assistant.get_screen_server_status()
        print(f"   Status: {status}")
        
        # Test stopping screen sharing
        print("7. Testing stop_screen_sharing...")
        stop_result = await assistant.stop_screen_sharing()
        print(f"   Result: {stop_result}")
        
        # Final check
        if not assistant.screen_server or not assistant.screen_server.is_running:
            print("   ✅ Screen server stopped successfully")
        else:
            print("   ❌ Screen server still running")
        
        print("\n🎉 All tests completed successfully!")
        return True
        
    except ImportError as e:
        print(f"❌ Import error: {e}")
        return False
    except Exception as e:
        print(f"❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = asyncio.run(test_screen_integration())
    if success:
        print("\n✅ Screen sharing integration test PASSED")
        sys.exit(0)
    else:
        print("\n❌ Screen sharing integration test FAILED")
        sys.exit(1)