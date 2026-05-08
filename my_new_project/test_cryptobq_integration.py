#!/usr/bin/env python3
\"\"\"Test cryptobq StrategyConversationEngine → chatmodel OpenCodeAnalyzer integration.\"\"\"
import asyncio
import sys
sys.path.insert(0, 'my_new_project')

async def test_strategy_builder():
    print(\"🧪 Testing cryptobq → chatmodel integration...\")
    
    from cryptobq import StrategyConversationEngine
    from chatmodel import OpenCodeAnalyzer
    
    # Use local AI client
    ai_client = OpenCodeAnalyzer()
    engine = StrategyConversationEngine(ai_client=ai_client)
    
    print(\"✅ Engine initialized with local AI\")
    
    try:
        print(\"🚀 Starting conversation (type 'quit' to exit)...\")
        result = await engine.run_conversation('test_user')
        
        if result:
            print(\"✅ StrategyAnswers extracted successfully!\")
            print(f\"   Bias: {result.bias[:100]}...\")
            print(\"🎯 Integration WORKING!\")
        else:
            print(\"⚠️  Conversation ended without strategy complete\")
            
    except Exception as e:
        print(f\"❌ Test failed: {e}\")
        import traceback
        traceback.print_exc()

if __name__ == \"__main__\":
    asyncio.run(test_strategy_builder())

