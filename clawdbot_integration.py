"""
Clawdbot Integration for Bybit Trading Bot
Connects your trading bot to Clawdbot for AI-powered trading signals
"""

import requests
import json
import time
from typing import Dict, Optional

class ClawdbotTradingClient:
    """Client to interact with Clawdbot for trading signals"""
    
    def __init__(self, clawdbot_url: str = "http://127.0.0.1:18791"):
        """
        Initialize Clawdbot client
        
        Args:
            clawdbot_url: Clawdbot gateway URL (default: http://127.0.0.1:18791)
        """
        self.clawdbot_url = clawdbot_url
        self.session = requests.Session()
        self.max_retries = 3
        self.timeout = 10
        
        # Check if Clawdbot is running
        if not self._check_clawdbot_connection():
            print(f"⚠️  Warning: Clawdbot not responding at {clawdbot_url}")
        else:
            print(f"✅ Clawdbot connected at {clawdbot_url}")
    
    def _check_clawdbot_connection(self) -> bool:
        """Check if Clawdbot is running and accessible"""
        try:
            response = self.session.get(
                f"{self.clawdbot_url}/_clawdbot_/canvas/",
                timeout=2
            )
            return response.status_code == 200
        except:
            return False
    
    def send_message_to_clawdbot(self, message: str, user_id: str = "trading_bot") -> Optional[str]:
        """
        Send a message to Clawdbot and get a response
        
        Args:
            message: The trading analysis or query
            user_id: User ID for Clawdbot
            
        Returns:
            AI response from Clawdbot
        """
        try:
            payload = {
                "message": message,
                "user_id": user_id,
                "timestamp": int(time.time())
            }
            
            response = self.session.post(
                f"{self.clawdbot_url}/api/message",
                json=payload,
                timeout=self.timeout
            )
            
            if response.status_code == 200:
                result = response.json()
                return result.get('response', result.get('text', None))
            else:
                print(f"⚠️  Clawdbot error: {response.status_code}")
                return None
                
        except requests.exceptions.Timeout:
            print(f"⏱️  Clawdbot request timed out")
            return None
        except Exception as e:
            print(f"❌ Clawdbot error: {e}")
            return None
    
    def get_trading_signal(self, symbol: str, market_data: Dict) -> Dict:
        """
        Get a trading signal from Clawdbot
        
        Args:
            symbol: Trading symbol (e.g., BTCUSDT)
            market_data: Market analysis data
            
        Returns:
            Dictionary with action, confidence, and reason
        """
        
        # Build a comprehensive query for Clawdbot
        prompt = f"""Analyze this market and provide a trading signal:

Symbol: {symbol}
Market Data: {json.dumps(market_data, indent=2)}

Provide your response in this exact JSON format:
{{
    "action": "buy" | "sell" | "hold",
    "confidence": <0-100>,
    "reason": "brief explanation",
    "risk_level": "low" | "medium" | "high"
}}

Only respond with the JSON, no other text."""
        
        response = self.send_message_to_clawdbot(prompt)
        
        if not response:
            return {
                'action': 'hold',
                'confidence': 0,
                'reason': 'Clawdbot unavailable',
                'risk_level': 'unknown'
            }
        
        # Try to parse JSON response
        try:
            # Clean up response if wrapped in markdown
            cleaned = response.strip()
            if cleaned.startswith('```'):
                cleaned = cleaned.split('```')[1]
                if cleaned.startswith('json'):
                    cleaned = cleaned[4:]
            cleaned = cleaned.strip()
            
            result = json.loads(cleaned)
            
            return {
                'action': result.get('action', 'hold'),
                'confidence': int(result.get('confidence', 0)),
                'reason': result.get('reason', 'No reason provided'),
                'risk_level': result.get('risk_level', 'unknown')
            }
        except json.JSONDecodeError:
            print(f"⚠️  Failed to parse Clawdbot response: {response[:100]}")
            return {
                'action': 'hold',
                'confidence': 0,
                'reason': f'Parse error: {response[:50]}',
                'risk_level': 'unknown'
            }
    
    def analyze_strategy(self, strategy_description: str) -> Dict:
        """
        Have Clawdbot analyze a trading strategy description
        
        Args:
            strategy_description: Natural language strategy description
            
        Returns:
            Parsed strategy details
        """
        
        prompt = f"""Analyze this trading strategy and provide structured details:

Strategy: {strategy_description}

Provide response in this JSON format:
{{
    "name": "strategy name",
    "symbols": ["BTC", "ETH"],
    "entry_signals": ["description"],
    "exit_signals": ["description"],
    "risk_level": "low|medium|high",
    "position_size": "% of account",
    "stop_loss": "% below entry",
    "take_profit": "% above entry"
}}

Only respond with JSON."""
        
        response = self.send_message_to_clawdbot(prompt)
        
        if not response:
            return None
        
        try:
            cleaned = response.strip()
            if cleaned.startswith('```'):
                cleaned = cleaned.split('```')[1]
                if cleaned.startswith('json'):
                    cleaned = cleaned[4:]
            cleaned = cleaned.strip()
            
            return json.loads(cleaned)
        except:
            return None
    
    def get_market_analysis(self, symbol: str, timeframe: str, price_data: Dict) -> Dict:
        """
        Get market analysis from Clawdbot
        
        Args:
            symbol: Trading symbol
            timeframe: Timeframe (1h, 4h, 1d, etc.)
            price_data: OHLCV data
            
        Returns:
            Market analysis
        """
        
        prompt = f"""Provide technical analysis for:

Symbol: {symbol}
Timeframe: {timeframe}
Current Data: {json.dumps(price_data, indent=2)}

Analyze and provide JSON response:
{{
    "trend": "bullish|bearish|sideways",
    "support": <level>,
    "resistance": <level>,
    "indicators": {{"rsi": <value>, "macd": "<signal>"}},
    "recommendation": "brief analysis"
}}

Only JSON response."""
        
        response = self.send_message_to_clawdbot(prompt)
        
        if not response:
            return None
        
        try:
            cleaned = response.strip()
            if cleaned.startswith('```'):
                cleaned = cleaned.split('```')[1]
                if cleaned.startswith('json'):
                    cleaned = cleaned[4:]
            cleaned = cleaned.strip()
            
            return json.loads(cleaned)
        except:
            return None


def integrate_clawdbot_with_trading_bot(bot_instance):
    """
    Integrate Clawdbot with your existing trading bot
    
    Usage in your main.py:
    
    from clawdbot_integration import integrate_clawdbot_with_trading_bot
    
    # In your bot's __init__:
    self.clawdbot_client = ClawdbotTradingClient()
    
    # In ask_ai_for_signal():
    if self.clawdbot_client:
        signal = self.clawdbot_client.get_trading_signal(symbol, mtf_analysis)
    """
    
    print("🤖 Clawdbot Integration Loaded")
    print("   - Replace OpenRouter/Gemini with Clawdbot AI")
    print("   - Uses Clawdbot's local AI models")
    print("   - Fast, private, no API costs")
    
    # Create Clawdbot client
    clawdbot = ClawdbotTradingClient()
    
    # Replace ask_ai_for_signal method
    original_ask_ai = bot_instance.ask_ai_for_signal
    
    def ask_ai_with_clawdbot(symbol, strategy, mtf_analysis):
        """New ask_ai_for_signal using Clawdbot"""
        
        # Try Clawdbot first
        if clawdbot._check_clawdbot_connection():
            market_context = {
                'symbol': symbol,
                'analysis': mtf_analysis,
                'strategy': strategy.name,
                'risk_percent': strategy.stop_loss_percent
            }
            
            signal = clawdbot.get_trading_signal(symbol, market_context)
            
            if signal['action'] != 'hold':
                print(f"🤖 Using Clawdbot signal")
                return signal
        
        # Fallback to original AI method
        print(f"⚠️  Clawdbot unavailable, using fallback AI")
        return original_ask_ai(symbol, strategy, mtf_analysis)
    
    # Replace the method
    bot_instance.ask_ai_for_signal = ask_ai_with_clawdbot
    
    return clawdbot


# ============================================
# USAGE EXAMPLE
# ============================================

if __name__ == "__main__":
    """Test Clawdbot integration"""
    
    print("""
    ╔═══════════════════════════════════════════════════════════════════╗
    ║                                                                   ║
    ║          🤖 CLAWDBOT TRADING INTEGRATION                         ║
    ║                                                                   ║
    ║  This module connects your Bybit trading bot to Clawdbot AI      ║
    ║  for real-time trading signal generation.                        ║
    ║                                                                   ║
    ╚═══════════════════════════════════════════════════════════════════╝
    """)
    
    # Initialize Clawdbot client
    client = ClawdbotTradingClient()
    
    # Test 1: Send a simple message
    print("\n📝 Test 1: Sending test message to Clawdbot...")
    response = client.send_message_to_clawdbot("What is Bitcoin?")
    if response:
        print(f"✅ Response: {response[:100]}...")
    else:
        print("❌ No response from Clawdbot")
    
    # Test 2: Get trading signal
    print("\n📊 Test 2: Getting trading signal...")
    market_data = {
        'symbol': 'BTCUSDT',
        'price': 45000,
        'rsi': 35,
        'macd_trend': 'bullish',
        'volume_change': '+10%'
    }
    signal = client.get_trading_signal('BTCUSDT', market_data)
    print(f"Signal: {signal}")
    
    # Test 3: Analyze strategy
    print("\n🎯 Test 3: Analyzing trading strategy...")
    strategy = "Buy when RSI < 30, sell when RSI > 70, 2% stop loss"
    analysis = client.analyze_strategy(strategy)
    if analysis:
        print(f"Strategy Analysis: {json.dumps(analysis, indent=2)}")
    else:
        print("❌ Could not analyze strategy")
    
    print("\n✅ Clawdbot integration ready!")
    print("   Use integrate_clawdbot_with_trading_bot(bot) to enable in your bot")
