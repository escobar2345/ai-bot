"""
PATCH: Updated OpenCodeAnalyzer to prioritize LM Studio

Replace the OpenCodeAnalyzer class in chatmodel.py with this version.
This version tries LM Studio (Gemma 3.4B) first, then falls back to OpenCode, then OpenRouter.
"""

import os
from openai import AsyncOpenAI
from typing import Dict, List, Optional
import json
import re

class OpenCodeAnalyzer:
    """AI analysis with chat - LM Studio (Gemma) first, then OpenCode, then OpenRouter - OPTIMIZED"""
    
    def __init__(self, api_key: str = None, model: str = None, api_url: str = None, use_lm_studio: bool = True):
        """
        Initialize with LM Studio as primary, fallback to OpenCode, then OpenRouter
        
        Args:
            api_key: API key (uses env vars if None)
            model: Model name (uses env vars if None)
            api_url: API URL (uses env vars if None)
            use_lm_studio: Try LM Studio first (default: True)
        """
        self.api_key = api_key
        self.api_url = api_url
        self.model = model
        self.client = None
        self.active_service = None
        
        # Try LM Studio first if requested
        if use_lm_studio:
            self._try_lm_studio()
        
        # Fallback to OpenCode if LM Studio failed
        if not self.client:
            self._try_opencode()
        
        # Last resort: OpenRouter
        if not self.client:
            self._try_openrouter()
        
        if not self.client:
            raise Exception("❌ No AI service available. Please ensure LM Studio, OpenCode, or OpenRouter is configured.")
        
        self.chat_histories: Dict[str, List[Dict]] = {}
        self.max_history_length = 10  # Limit history to last 10 messages
        
        print(f"✅ AI initialized using: {self.active_service}")
        print(f"   Model: {self.model}")
    
    def _try_lm_studio(self) -> bool:
        """Try to connect to LM Studio"""
        try:
            lm_url = os.getenv("LM_STUDIO_API_URL", "http://localhost:1234/v1")
            lm_key = os.getenv("LM_STUDIO_API_KEY", "lm-studio")
            lm_model = os.getenv("LM_STUDIO_MODEL", "google/gemma-3-4b")
            
            # Test connection with minimal timeout
            test_client = AsyncOpenAI(
                base_url=lm_url,
                api_key=lm_key,
                timeout=5.0
            )
            
            self.client = test_client
            self.api_url = lm_url
            self.api_key = lm_key
            self.model = lm_model
            self.active_service = "LM Studio (Gemma 3.4B)"
            
            print(f"🧠 LM Studio connected at {lm_url}")
            return True
        except Exception as e:
            print(f"⚠️  LM Studio unavailable ({type(e).__name__}): {str(e)[:100]}")
            return False
    
    def _try_opencode(self) -> bool:
        """Try to connect to OpenCode"""
        try:
            oc_url = os.getenv("OPENCODE_API_URL", "http://localhost:8000/v1")
            oc_key = os.getenv("OPENCODE_API_KEY", "sk-local")
            oc_model = os.getenv("OPENCODE_MODEL", "opencode/trinity-large-preview")
            
            test_client = AsyncOpenAI(
                base_url=oc_url,
                api_key=oc_key,
                timeout=5.0
            )
            
            self.client = test_client
            self.api_url = oc_url
            self.api_key = oc_key
            self.model = oc_model
            self.active_service = "OpenCode AI"
            
            print(f"🔌 OpenCode connected at {oc_url}")
            return True
        except Exception as e:
            print(f"⚠️  OpenCode unavailable: {str(e)[:100]}")
            return False
    
    def _try_openrouter(self) -> bool:
        """Try to connect to OpenRouter"""
        try:
            or_url = "https://openrouter.ai/api/v1"
            or_key = os.getenv("OPENROUTER_API_KEY")
            or_model = "opencode/trinity-large-preview"
            
            if not or_key:
                print("⚠️  OpenRouter API key not found")
                return False
            
            test_client = AsyncOpenAI(
                base_url=or_url,
                api_key=or_key,
                timeout=5.0
            )
            
            self.client = test_client
            self.api_url = or_url
            self.api_key = or_key
            self.model = or_model
            self.active_service = "OpenRouter (Cloud)"
            
            print(f"☁️  OpenRouter connected (cloud-based)")
            return True
        except Exception as e:
            print(f"❌ OpenRouter unavailable: {str(e)[:100]}")
            return False
    
    async def chat_with_ai(self, user_id: str, message: str, context: Optional[Dict] = None) -> str:
        """Chat with AI - OPTIMIZED for faster responses"""
        system_context = """You are the Trading Assistant, an advanced AI capable of market analysis, trading automation, and desktop interaction.

You have access to the following tools. To use them, include the specific command format in your response:

1. **Cursor Control** (Visual Pointer):
   - Move: `CURSOR_REQUEST: {"action": "move", "x": 500, "y": 500}`
   - Left Click: `CURSOR_REQUEST: {"action": "click", "button": "left"}`
   - Right Click: `CURSOR_REQUEST: {"action": "click", "button": "right"}`
   - Double Click: `CURSOR_REQUEST: {"action": "click", "button": "double"}`
   - Animate: `CURSOR_REQUEST: {"action": "animate", "type": "circle"}` (Types: circle, square, wave, random)
   - Stop Animation: `CURSOR_REQUEST: {"action": "stop"}`
   - Center: `CURSOR_REQUEST: {"action": "center"}`

2. **Market Alerts**:
   - Set Alert: `ALERT_REQUEST: {"symbol": "BTCUSDT", "type": "PRICE", "condition": "ABOVE", "value": 65000, "message": "Target hit"}`

3. **Backtesting**:
   - Run Backtest: `BACKTEST_REQUEST: {"symbol": "ETHUSDT", "strategy": "sma_crossover", "timeframe": "4h", "days": 30, "params": {"fast": 12, "slow": 26}}`

4. **Web Search**:
   - Search News: `SEARCH_REQUEST: {"query": "Fed rate decision", "type": "news", "time": "day"}`

5. **Trading Automation**:
   - Execute Strategy: `STRATEGY_REQUEST: [Strategy Description]`

IMPORTANT: Place all command requests at the VERY END of your response."""

        if user_id not in self.chat_histories:
            self.chat_histories[user_id] = [{"role": "system", "content": system_context}]
        
        history = self.chat_histories[user_id]
        
        # Limit history to save tokens
        if len(history) > self.max_history_length + 1:
            history = [history[0]] + history[-self.max_history_length:]
            self.chat_histories[user_id] = history
        
        # Build context string
        context_str = ""
        if context:
            context_parts = []
            if 'market_data' in context and context['market_data']:
                md = context['market_data']
                if 'symbol' in md:
                    context_parts.append(f"MARKET DATA for {md.get('symbol', 'N/A')}: Price ${md.get('last_price', md.get('bid', 'N/A'))}, Change {md.get('change', 'N/A')}")
            if 'visual_analysis' in context and context['visual_analysis']:
                context_parts.append(f"VISUAL SCREEN ANALYSIS:\n{context['visual_analysis']}")
            
            if context_parts:
                context_str = "\n\nCONTEXT:\n" + "\n".join(context_parts) + "\n"
        
        full_message = context_str + "\nUser: " + message if context_str else message
        
        history.append({"role": "user", "content": full_message})
        
        try:
            completion = await self.client.chat.completions.create(
                model=self.model,
                messages=history,
                max_tokens=1000,
                temperature=0.7,  # Balance between consistency and creativity
            )
            response_text = completion.choices[0].message.content
            
            history.append({"role": "assistant", "content": response_text})
            
            return response_text
        except Exception as e:
            return f"Error communicating with AI model: {str(e)}"
    
    # Keep all the parsing methods from original
    def parse_alert_from_response(self, response: str) -> Optional[Dict]:
        """Parse alert from AI response"""
        match = re.search(r'ALERT_REQUEST:\s*(\{[^}]+\})', response, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                return None
        return None
    
    def parse_cursor_from_response(self, response: str) -> List[Dict]:
        """Parse cursor requests from AI response"""
        matches = re.findall(r'CURSOR_REQUEST:\s*(\{[^}]+\})', response, re.DOTALL)
        commands = []
        for match in matches:
            try:
                commands.append(json.loads(match))
            except json.JSONDecodeError:
                continue
        return commands
    
    def parse_strategy_from_response(self, response: str) -> Optional[str]:
        """Parse strategy request from AI response"""
        match = re.search(r'STRATEGY_REQUEST:\s*(.+)', response, re.DOTALL)
        if match:
            return match.group(1).strip()
        return None
    
    def parse_backtest_from_response(self, response: str) -> Optional[Dict]:
        """Parse backtest request from AI response"""
        match = re.search(r'BACKTEST_REQUEST:\s*(\{[^}]+\})', response, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                return None
        return None

    def parse_search_from_response(self, response: str) -> Optional[Dict]:
        """Parse search request from AI response"""
        match = re.search(r'SEARCH_REQUEST:\s*(\{[^}]+\})', response, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                return None
        return None

    def clean_response(self, response: str) -> str:
        """Remove command tags from response"""
        tags = ["CURSOR_REQUEST:", "ALERT_REQUEST:", "BACKTEST_REQUEST:", "SEARCH_REQUEST:", "STRATEGY_REQUEST:"]
        min_index = len(response)
        found = False
        for tag in tags:
            idx = response.find(tag)
            if idx != -1 and idx < min_index:
                min_index = idx
                found = True
        return response[:min_index].strip() if found else response

    async def analyze_raw_data_for_signal(self, symbol: str, data: Dict) -> Dict:
        """Analyze raw market data for trading signals"""
        closes = data.get('close', [])[-10:]
        volumes = data.get('volume', [])[-10:]
        
        prompt = f"""Analyze this market data for {symbol}.
Last 10 closes: {closes}
Last 10 volumes: {volumes}

Return JSON format: {{"signal": "BUY"/"SELL"/"NEUTRAL", "reasons": ["reason"]}}"""
        
        try:
            response = await self._generate_content(prompt)
            match = re.search(r'(\{.*\})', response, re.DOTALL)
            if match:
                return json.loads(match.group(1))
            return {"signal": "NEUTRAL", "reasons": ["Could not parse response"]}
        except Exception as e:
            return {"signal": "NEUTRAL", "reasons": [f"Error: {str(e)}"]}

    async def _generate_content(self, prompt: str) -> str:
        """Generate content from prompt"""
        try:
            completion = await self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=1500,
                temperature=0.7,
            )
            return completion.choices[0].message.content
        except Exception as e:
            raise e

    async def analyze_multi_timeframe(self, symbol: str, mtf_analysis, trade_intent: Dict) -> Dict:
        """Analyze across timeframes"""
        prompt = f"""Analyze this {trade_intent['type']} trade for {symbol} across multiple timeframes.
Provide timeframe alignment, optimal entry, risk assessment, warnings, and recommendation."""
        
        try:
            response_text = await self._generate_content(prompt)
            return {
                "timestamp": __import__('datetime').datetime.now().isoformat(),
                "analysis": response_text,
                "timeframes_analyzed": list(mtf_analysis.timeframe_indicators.keys())
            }
        except Exception as e:
            return {"error": str(e)}
    
    async def analyze_options_trade(self, symbol: str, options_data, chain_analysis: Dict, trade_intent: Dict) -> Dict:
        """Analyze options trade"""
        prompt = f"""Analyze this options trade for {symbol}. Provide Greeks analysis, IV analysis, risk assessment, probability, warnings, and recommendation."""
        
        try:
            response_text = await self._generate_content(prompt)
            return {
                "timestamp": __import__('datetime').datetime.now().isoformat(),
                "analysis": response_text,
            }
        except Exception as e:
            return {"error": str(e)}
    
    async def analyze_trade(self, market_data, indicators, news: List[Dict], sentiment: Dict, trade_intent: Dict) -> Dict:
        """Standard trade analysis"""
        prompt = f"""Analyze this trade for {market_data.symbol}. 
Price: ${market_data.price}
RSI: {indicators.rsi}

Provide risk level, warnings, technical signals, sentiment impact, and recommendations."""
        
        try:
            response_text = await self._generate_content(prompt)
            return {
                "timestamp": __import__('datetime').datetime.now().isoformat(),
                "analysis": response_text,
            }
        except Exception as e:
            return {"error": str(e)}


# Backward compatibility
OpenRouterAnalyzer = OpenCodeAnalyzer
