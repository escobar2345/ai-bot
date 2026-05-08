#!/usr/bin/env python3
"""Test connection to local OpenCode AI"""

import os
import sys
import asyncio
from dotenv import load_dotenv

# Load environment
load_dotenv()

async def test_opencode_connection():
    print("="*60)
    print("Testing OpenCode AI Connection")
    print("="*60)
    
    # Get configuration
    api_url = os.getenv("OPENCODE_API_URL", "http://localhost:8000/v1")
    api_key = os.getenv("OPENCODE_API_KEY", "sk-local")
    model = os.getenv("OPENCODE_MODEL", "opencode/trinity-large-preview")
    
    print(f"\nConfiguration:")
    print(f"  API URL: {api_url}")
    print(f"  Model: {model}")
    print(f"  API Key: {api_key[:20]}..." if len(api_key) > 20 else f"  API Key: {api_key}")
    
    try:
        from openai import AsyncOpenAI
        
        print(f"\nInitializing AsyncOpenAI client...")
        client = AsyncOpenAI(
            base_url=api_url,
            api_key=api_key,
        )
        
        print(f"Sending test request...")
        completion = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "user", "content": "Hello! What is your name?"}
            ],
            max_tokens=100
        )
        
        response_text = completion.choices[0].message.content
        
        print("\nSUCCESS! OpenCode AI is responding:")
        print(f"  Response: {response_text[:100]}...")
        print(f"\nYour trading assistant brain is ready!")
        
        return True
        
    except Exception as e:
        print(f"\nFAILED! Connection error:")
        print(f"  {type(e).__name__}: {str(e)}")
        print(f"\nMake sure:")
        print(f"  1. OpenCode AI server is running on {api_url}")
        print(f"  2. API endpoint is accessible")
        print(f"  3. Network connectivity is OK")
        return False

async def main():
    success = await test_opencode_connection()
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    asyncio.run(main())
