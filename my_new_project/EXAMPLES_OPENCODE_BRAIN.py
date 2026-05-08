#!/usr/bin/env python3
"""
Example: Using your Local OpenCode AI Brain

This file shows how to use your local OpenCode AI instance as the brain
controlling your trading system.
"""

import asyncio
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

async def example_1_simple_query():
    """Example 1: Simple query to your AI brain"""
    print("\n" + "="*60)
    print("EXAMPLE 1: Simple Query to OpenCode AI Brain")
    print("="*60)
    
    from chatmodel import TradingAssistant
    
    assistant = TradingAssistant()
    await assistant.start()
    
    # Ask your brain a question
    response = await assistant.chat(
        user_id="trader_001",
        message="What is Bitcoin's current price?"
    )
    
    print(f"\nYou: What is Bitcoin's current price?")
    print(f"Brain: {response['response']}")
    
    await assistant.stop()

async def example_2_market_analysis():
    """Example 2: Market analysis by your brain"""
    print("\n" + "="*60)
    print("EXAMPLE 2: Market Analysis by Your Brain")
    print("="*60)
    
    from chatmodel import TradingAssistant
    
    assistant = TradingAssistant()
    await assistant.start()
    
    # Ask brain to analyze a market
    response = await assistant.chat(
        user_id="trader_001",
        message="Analyze BTCUSDT on 4h timeframe. Is it bullish or bearish?"
    )
    
    print(f"\nYou: Analyze BTCUSDT on 4h timeframe. Is it bullish or bearish?")
    print(f"Brain Analysis:\n{response['response']}")
    
    await assistant.stop()

async def example_3_trading_strategy():
    """Example 3: Create and test a trading strategy with your brain"""
    print("\n" + "="*60)
    print("EXAMPLE 3: Trading Strategy by Your Brain")
    print("="*60)
    
    from chatmodel import TradingAssistant
    
    assistant = TradingAssistant()
    await assistant.start()
    
    # Ask brain to create and backtest a strategy
    response = await assistant.chat(
        user_id="trader_001",
        message="""Create a trading strategy:
        - Buy when RSI < 30 and price is above 50-day MA
        - Sell when RSI > 70
        - Use 4h timeframe
        - Risk 2% per trade
        Then backtest it on BTCUSDT for the last 90 days"""
    )
    
    print(f"\nYou: [Strategy Request]")
    print(f"Brain Response:\n{response['response']}")
    
    await assistant.stop()

async def example_4_multi_conversation():
    """Example 4: Multi-turn conversation with your brain"""
    print("\n" + "="*60)
    print("EXAMPLE 4: Multi-Turn Conversation with Your Brain")
    print("="*60)
    
    from chatmodel import TradingAssistant
    
    assistant = TradingAssistant()
    await assistant.start()
    
    user_id = "trader_001"
    
    # First message
    print("\nTurn 1:")
    response1 = await assistant.chat(
        user_id=user_id,
        message="What are the current market conditions?"
    )
    print(f"Brain: {response1['response'][:200]}...")
    
    # Second message (brain remembers context)
    print("\nTurn 2:")
    response2 = await assistant.chat(
        user_id=user_id,
        message="Based on that, should I trade long or short on BTCUSDT?"
    )
    print(f"Brain: {response2['response'][:200]}...")
    
    # Third message
    print("\nTurn 3:")
    response3 = await assistant.chat(
        user_id=user_id,
        message="What stop loss and take profit should I use?"
    )
    print(f"Brain: {response3['response']}")
    
    await assistant.stop()

async def example_5_check_brain_connection():
    """Example 5: Verify your brain is working"""
    print("\n" + "="*60)
    print("EXAMPLE 5: Verify Brain Connection")
    print("="*60)
    
    api_url = os.getenv("OPENCODE_API_URL", "http://localhost:8000/v1")
    api_key = os.getenv("OPENCODE_API_KEY", "sk-local")
    
    print(f"\nChecking OpenCode AI Brain Connection...")
    print(f"  URL: {api_url}")
    print(f"  Key: {api_key[:15]}...")
    
    try:
        from openai import AsyncOpenAI
        
        client = AsyncOpenAI(
            base_url=api_url,
            api_key=api_key
        )
        
        # Send test query
        completion = await client.chat.completions.create(
            model="opencode/trinity-large-preview",
            messages=[{"role": "user", "content": "Hello! Respond with a single word."}],
            max_tokens=10
        )
        
        response = completion.choices[0].message.content
        print(f"\n✅ Brain is ACTIVE and responding!")
        print(f"   Response: {response}")
        
    except Exception as e:
        print(f"\n❌ Brain connection failed: {e}")
        print(f"   Make sure OpenCode AI is running on {api_url}")

async def main():
    """Run examples"""
    print("\n" + "█"*60)
    print("█ OpenCode AI Brain - Usage Examples")
    print("█"*60)
    
    print("""
Which example would you like to run?

1. Simple Query
2. Market Analysis
3. Trading Strategy
4. Multi-Turn Conversation
5. Check Brain Connection
0. Run All Examples

Enter choice (0-5):
""")
    
    choice = input().strip()
    
    if choice == "1":
        await example_1_simple_query()
    elif choice == "2":
        await example_2_market_analysis()
    elif choice == "3":
        await example_3_trading_strategy()
    elif choice == "4":
        await example_4_multi_conversation()
    elif choice == "5":
        await example_5_check_brain_connection()
    elif choice == "0":
        print("\nRunning all examples...\n")
        await example_5_check_brain_connection()
        await example_1_simple_query()
        await example_2_market_analysis()
        # Skip 3 and 4 in batch mode
        print("\n(Examples 3 and 4 skipped in batch mode)")
    else:
        print("Invalid choice")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nExamples cancelled.")
    except Exception as e:
        print(f"Error: {e}")
