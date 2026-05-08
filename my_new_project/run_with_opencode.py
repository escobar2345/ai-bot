#!/usr/bin/env python3
"""
Quick Start: Run your Trading Assistant with Local OpenCode AI Brain

This script starts your AI-powered trading assistant using your local OpenCode
instance as the brain.
"""

import asyncio
import os
import sys
from dotenv import load_dotenv

# Load environment
load_dotenv()

async def run_trading_assistant():
    print("="*70)
    print("TRADING ASSISTANT - POWERED BY LOCAL OPENCODE AI BRAIN")
    print("="*70)
    
    # Show configuration
    api_url = os.getenv("OPENCODE_API_URL", "http://localhost:8000/v1")
    api_key = os.getenv("OPENCODE_API_KEY", "sk-local")
    
    print(f"\nBrain Configuration:")
    print(f"  API URL: {api_url}")
    print(f"  API Key: {api_key[:20]}...")
    print(f"\nStarting TradingAssistant...")
    print("-"*70)
    
    try:
        from chatmodel import TradingAssistant
        
        # Initialize with local OpenCode AI
        assistant = TradingAssistant(
            opencode_api_key=api_key,
            opencode_api_url=api_url
        )
        
        await assistant.start()
        
        print("\nAssistant is ready! Type 'exit' or 'quit' to stop.\n")
        
        # Interactive loop
        while True:
            try:
                user_input = input("You: ").strip()
                
                if user_input.lower() in ['exit', 'quit']:
                    print("\nGoodbye!")
                    break
                
                if not user_input:
                    continue
                
                print("\nProcessing...")
                response = await assistant.chat("console_user", user_input)
                print(f"\nAssistant: {response.get('response', 'No response')}\n")
                
            except KeyboardInterrupt:
                print("\n\nShutting down...")
                break
            except Exception as e:
                print(f"Error: {e}\n")
        
        await assistant.stop()
        
    except ImportError as e:
        print(f"ERROR: Failed to import TradingAssistant: {e}")
        print("Make sure all dependencies are installed: pip install -r requirements.txt")
        sys.exit(1)
    except Exception as e:
        print(f"ERROR: {e}")
        sys.exit(1)

if __name__ == "__main__":
    try:
        asyncio.run(run_trading_assistant())
    except KeyboardInterrupt:
        print("\n\nShutdown complete.")
    except Exception as e:
        print(f"Fatal error: {e}")
        sys.exit(1)
