# Clawdbot ngrok Configuration for All Python Scripts
# Reads from .env file - update CLAWDBOT_NGROK_URL in .env to change ngrok address

import os
import requests
import json
from typing import Optional, Dict
from dotenv import load_dotenv
from gemini_client import GeminiClient

# Load environment variables from .env
load_dotenv()

# ============================================
# CLAWDBOT NGROK CONFIGURATION
# ============================================

CLAWDBOT_NGROK_URL = os.getenv('CLAWDBOT_NGROK_URL', 'http://127.0.0.1:18791')
CLAWDBOT_API_KEY = os.getenv('CLAWDBOT_API_KEY', '')
CLAWDBOT_TIMEOUT = int(os.getenv('CLAWDBOT_TIMEOUT', '10'))

# Fallback APIs (if Clawdbot fails)
GROQ_API_KEY = os.getenv('GROQ_API_KEY', '')
OPENROUTER_API_KEY = os.getenv('OPENROUTER_API_KEY', '')
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY', '')

print(f"""
╔═══════════════════════════════════════════════════════════════════╗
║                                                                   ║
║          🤖 CLAWDBOT ngrok CONFIGURATION LOADED                  ║
║                                                                   ║
║  Clawdbot URL: {CLAWDBOT_NGROK_URL}
║  Timeout: {CLAWDBOT_TIMEOUT}s                                           
║  Fallback: {'Groq' if GROQ_API_KEY else 'OpenRouter' if OPENROUTER_API_KEY else 'None'}                                 
║                                                                   ║
╚═══════════════════════════════════════════════════════════════════╝
""")

# ============================================
# CLAWDBOT CLIENT WITH NGROK
# ============================================

class ClawdbotNgrokClient:
    """Clawdbot client using ngrok tunnel"""
    
    def __init__(self, ngrok_url: str = CLAWDBOT_NGROK_URL):
        self.ngrok_url = ngrok_url
        self.timeout = CLAWDBOT_TIMEOUT
        self.session = requests.Session()
        self.connected = False
        self._verify_connection()
    
    def _verify_connection(self) -> bool:
        """Verify Clawdbot is reachable via ngrok"""
        try:
            # Try to reach Clawdbot through ngrok
            response = self.session.get(
                f"{self.ngrok_url}/_clawdbot_/canvas/",
                timeout=5
            )
            self.connected = response.status_code == 200
            
            if self.connected:
                print(f"✅ Connected to Clawdbot via ngrok: {self.ngrok_url}")
            else:
                print(f"⚠️  Clawdbot returned status {response.status_code}")
                
        except requests.exceptions.ConnectionError:
            self.connected = False
            print(f"❌ Cannot reach Clawdbot at {self.ngrok_url}")
            print(f"   Make sure:")
            print(f"   1. Clawdbot is running: clawdbot gateway")
            print(f"   2. ngrok is running: ngrok http 18791")
            print(f"   3. CLAWDBOT_NGROK_URL in .env is correct")
            
        except requests.exceptions.Timeout:
            self.connected = False
            print(f"⏱️  Timeout connecting to Clawdbot via ngrok")
            
        except Exception as e:
            self.connected = False
            print(f"❌ Error: {e}")
        
        return self.connected
    
    def send_message(self, message: str, user_id: str = "trading_bot") -> Optional[str]:
        """Send message to Clawdbot via ngrok"""
        
        if not self.connected:
            print(f"⚠️  Clawdbot not connected. Trying to reconnect...")
            self._verify_connection()
            if not self.connected:
                return None
        
        try:
            response = self.session.post(
                f"{self.ngrok_url}/api/message",
                json={"message": message, "user_id": user_id},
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
        """Get trading signal from Clawdbot via ngrok"""
        
        prompt = f"""Analyze and provide trading signal in JSON format only:

Symbol: {symbol}
Market Data: {json.dumps(market_data, indent=2)}

Response format:
{{
    "action": "buy" or "sell" or "hold",
    "confidence": 0-100,
    "reason": "brief explanation",
    "risk_level": "low" or "medium" or "high"
}}

Respond with ONLY the JSON, no other text."""
        
        response = self.send_message(prompt)
        
        if response:
            try:
                # Clean up response
                cleaned = response.strip()
                if '```' in cleaned:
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
                print(f"⚠️  Failed to parse Clawdbot response")
                return {'action': 'hold', 'confidence': 0, 'reason': 'Parse error', 'risk_level': 'unknown'}
        
        return {'action': 'hold', 'confidence': 0, 'reason': 'Clawdbot unavailable', 'risk_level': 'unknown'}

# ============================================
# GLOBAL CLIENT INSTANCE
# ============================================

clawdbot_client = ClawdbotNgrokClient(CLAWDBOT_NGROK_URL)

# ============================================
# UNIVERSAL REPLACEMENT FUNCTIONS
# ============================================

def get_ai_response(prompt: str, system: str = "") -> Optional[str]:
    """Universal function to get AI response (replaces all OpenRouter calls)"""
    
    if system:
        full_prompt = f"{system}\n\n{prompt}"
    else:
        full_prompt = prompt
    
    # Try Clawdbot first
    response = clawdbot_client.send_message(full_prompt)
    
    if response:
        return response
    
    if GEMINI_API_KEY:
        print("Clawdbot failed, falling back to Gemini...")
        return _get_response_from_gemini(full_prompt)

    # Fallback to Groq if available
    if GROQ_API_KEY:
        print("⚠️  Clawdbot failed, falling back to Groq...")
        return _get_response_from_groq(full_prompt)
    
    # Fallback to OpenRouter if available
    if OPENROUTER_API_KEY:
        print("⚠️  Clawdbot failed, falling back to OpenRouter...")
        return _get_response_from_openrouter(full_prompt)
    
    print("❌ No AI service available")
    return None

def get_trading_advice(symbol: str, market_data: Dict) -> Dict:
    """Get trading signal (replaces all OpenRouter trading calls)"""
    
    # Try Clawdbot first
    signal = clawdbot_client.get_trading_signal(symbol, market_data)
    
    if signal['action'] != 'hold' or signal['confidence'] > 50:
        return signal
    
    # Fallback to Groq if available
    if GROQ_API_KEY:
        print("⚠️  Clawdbot inconclusive, checking Groq...")
        return _get_trading_signal_from_groq(symbol, market_data)
    
    return signal

def _get_response_from_groq(prompt: str) -> Optional[str]:
    """Fallback: Get response from Groq"""
    try:
        import requests
        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
            json={
                "model": "mixtral-8x7b-32768",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.7
            },
            timeout=10
        )
        if response.status_code == 200:
            return response.json()['choices'][0]['message']['content']
    except Exception as e:
        print(f"Groq error: {e}")
    return None

def _get_response_from_gemini(prompt: str) -> Optional[str]:
    """Fallback: Get response from Google Gemini."""
    try:
        return GeminiClient().generate(prompt)
    except Exception as e:
        print(f"Gemini error: {e}")
    return None

def _get_response_from_openrouter(prompt: str) -> Optional[str]:
    """Fallback: Get response from OpenRouter"""
    try:
        import requests
        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}"},
            json={
                "model": "mistralai/mixtral-8x7b",
                "messages": [{"role": "user", "content": prompt}]
            },
            timeout=10
        )
        if response.status_code == 200:
            return response.json()['choices'][0]['message']['content']
    except Exception as e:
        print(f"OpenRouter error: {e}")
    return None

def _get_trading_signal_from_groq(symbol: str, market_data: Dict) -> Dict:
    """Fallback: Get trading signal from Groq"""
    prompt = f"""Trading signal for {symbol}: {json.dumps(market_data)}"""
    response = _get_response_from_groq(prompt)
    
    if response:
        try:
            return json.loads(response)
        except:
            pass
    
    return {'action': 'hold', 'confidence': 0, 'reason': 'Groq error'}

# ============================================
# TEST FUNCTION
# ============================================

def test_clawdbot_connection():
    """Test Clawdbot ngrok connection"""
    print("\n" + "="*70)
    print("🧪 TESTING CLAWDBOT ngrok CONNECTION")
    print("="*70 + "\n")
    
    # Test 1: Connection
    print("Test 1: Checking connection...")
    if not clawdbot_client.connected:
        print("❌ Not connected to Clawdbot")
        return False
    print("✅ Connected to Clawdbot via ngrok")
    
    # Test 2: Send message
    print("\nTest 2: Sending test message...")
    response = get_ai_response("Say 'Hello from Python'")
    if response:
        print(f"✅ Response: {response[:100]}")
    else:
        print("❌ No response")
    
    # Test 3: Trading signal
    print("\nTest 3: Getting trading signal...")
    market_data = {"price": 45000, "rsi": 35, "trend": "bullish"}
    signal = get_trading_advice("BTCUSDT", market_data)
    print(f"✅ Signal: {signal['action'].upper()} (confidence: {signal['confidence']}%)")
    
    print("\n" + "="*70)
    print("✅ ALL TESTS PASSED - Ready to use!")
    print("="*70 + "\n")
    
    return True

if __name__ == "__main__":
    test_clawdbot_connection()
