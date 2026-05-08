"""
🤖 AI-POWERED CRYPTOCURRENCY & FOREX BACKTESTING ENGINE v3.1
Enhanced with Gemini AI Brain + Multi-Market Support

🌟 WHAT CHANGED IN v3.1:
✅ ForexDataFetcher now uses MetaTrader5 (MT5) instead of Twelve Data API
✅ No API key needed for Forex data — pulls directly from your MT5 broker
✅ Supports ALL forex pairs on your broker (EURUSD, GBPUSD, XAUUSD, etc.)
✅ Supports all MT5 timeframes (M1 to MN1)
✅ Auto-connects to already open MT5 terminal
✅ Context manager support for clean connect/disconnect

EVERYTHING ELSE UNCHANGED FROM v3.0:
✅ Gemini 2.0 Flash AI strategy generation
✅ Customizable AI trading personality
✅ Intelligent pattern recognition
✅ Multi-factor market analysis
✅ Trade reasoning and explanation
✅ Adaptive strategy adjustment
✅ Real-time AI decision logging
✅ BybitDataFetcher for Crypto (UNCHANGED)
✅ ATR-based position sizing
✅ Stop-loss and take-profit simulation
✅ Pyramiding controls
✅ Multiple risk sizing methods
✅ Multi-timeframe support (1m to 1M)
✅ Realistic execution simulation

REQUIREMENTS:
    pip install MetaTrader5 pandas numpy matplotlib requests

MT5 SETUP (for Forex):
    1. Download & install MetaTrader5: https://www.metatrader5.com/
    2. Open a FREE demo account with any broker (XM, Deriv, IC Markets)
    3. Log in to MT5 on your Windows PC
    4. Run this script — it auto-connects!

NOTE: MetaTrader5 Python package only works on Windows.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
import matplotlib.pyplot as plt
from abc import ABC, abstractmethod
import requests
import time
import json
import os

from trading_utils import TradingConfig, Signal, UnifiedPosition, validate_config, format_metrics, risk_adjusted_size
from toolkit import Config, BybitTrader, MT5Trader

# ── MT5 Import with helpful error message ──────────────────────────────────
try:
    import MetaTrader5 as mt5
    MT5_AVAILABLE = True
except ImportError:
    MT5_AVAILABLE = False
    print("⚠️  MetaTrader5 package not installed!")
    print("    To use Forex data, run: pip install MetaTrader5")
    print("    Note: MT5 only works on Windows.")
    print("    Crypto (Bybit) will still work fine.\n")

# ── Chatmodel Integration (AI Brain Logic) ─────────────────────────────────
try:
    from chatmodel import AIConfigurableStrategy as ChatmodelStrategy
    CHATMODEL_AVAILABLE = True
except ImportError:
    CHATMODEL_AVAILABLE = False
    print("⚠️  chatmodel.py not available. AI brain logic disabled.\n")

# ── PDF Report Generation ──────────────────────────────────────────────────
try:
    from pdf import BacktestReportGenerator
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False
    print("⚠️  pdf.py not available. PDF report generation disabled.\n")


# ============================================================================
# ENUMS AND DATA CLASSES (Unchanged from v3.0)
# ============================================================================

class Timeframe(Enum):
    """Supported timeframes with period information"""
    M1  = ("1",   1,     "1 Minute")
    M3  = ("3",   3,     "3 Minutes")
    M5  = ("5",   5,     "5 Minutes")
    M15 = ("15",  15,    "15 Minutes")
    M30 = ("30",  30,    "30 Minutes")
    H1  = ("60",  60,    "1 Hour")
    H2  = ("120", 120,   "2 Hours")
    H4  = ("240", 240,   "4 Hours")
    H6  = ("360", 360,   "6 Hours")
    H12 = ("720", 720,   "12 Hours")
    D1  = ("D",   1440,  "1 Day")
    W1  = ("W",   10080, "1 Week")
    MN1 = ("M",   43200, "1 Month")

    def __init__(self, api_value: str, minutes: int, display_name: str):
        self.api_value    = api_value
        self.minutes      = minutes
        self.display_name = display_name

    @property
    def bars_per_day(self) -> float:
        return 1440 / self.minutes

    @property
    def bars_per_year(self) -> float:
        return self.bars_per_day * 365

    @property
    def mt5_value(self) -> int:
        """Map Timeframe to MT5 timeframe constant"""
        if not MT5_AVAILABLE:
            return self.minutes
        _map = {
            "1":   mt5.TIMEFRAME_M1,
            "3":   mt5.TIMEFRAME_M3,
            "5":   mt5.TIMEFRAME_M5,
            "15":  mt5.TIMEFRAME_M15,
            "30":  mt5.TIMEFRAME_M30,
            "60":  mt5.TIMEFRAME_H1,
            "120": mt5.TIMEFRAME_H2,
            "240": mt5.TIMEFRAME_H4,
            "360": mt5.TIMEFRAME_H6,
            "720": mt5.TIMEFRAME_H12,
            "D":   mt5.TIMEFRAME_D1,
            "W":   mt5.TIMEFRAME_W1,
            "M":   mt5.TIMEFRAME_MN1,
        }
        return _map.get(self.api_value, mt5.TIMEFRAME_D1)

    @classmethod
    def from_string(cls, timeframe_str: str) -> 'Timeframe':
        timeframe_map = {
            "1": cls.M1,   "1m":      cls.M1,
            "3": cls.M3,   "3m":      cls.M3,
            "5": cls.M5,   "5m":      cls.M5,
            "15": cls.M15, "15m":     cls.M15,
            "30": cls.M30, "30m":     cls.M30,
            "60": cls.H1,  "1h":      cls.H1,
            "120": cls.H2, "2h":      cls.H2,
            "240": cls.H4, "4h":      cls.H4,
            "360": cls.H6, "6h":      cls.H6,
            "720": cls.H12,"12h":     cls.H12,
            "D":  cls.D1,  "1d":      cls.D1,  "daily":   cls.D1,
            "W":  cls.W1,  "1w":      cls.W1,  "weekly":  cls.W1,
            "M":  cls.MN1, "1M":      cls.MN1, "monthly": cls.MN1,
        }
        return timeframe_map.get(timeframe_str.lower(), cls.D1)

    @classmethod
    def detect_from_data(cls, data: pd.DataFrame) -> 'Timeframe':
        if len(data) < 2:
            return cls.D1
        time_diffs    = data.index.to_series().diff().dt.total_seconds() / 60
        median_minutes = time_diffs.median()
        closest_tf    = cls.D1
        min_diff      = float('inf')
        for tf in cls:
            diff = abs(tf.minutes - median_minutes)
            if diff < min_diff:
                min_diff   = diff
                closest_tf = tf
        return closest_tf


class OrderType(Enum):
    MARKET      = "market"
    LIMIT       = "limit"
    STOP_LOSS   = "stop_loss"
    TAKE_PROFIT = "take_profit"


class OrderSide(Enum):
    BUY  = "buy"
    SELL = "sell"


class RiskSizingMethod(Enum):
    FIXED_CAPITAL     = "fixed_capital"
    FIXED_RISK        = "fixed_risk"
    ATR_BASED         = "atr_based"
    VOLATILITY_SCALED = "volatility_scaled"
    KELLY_CRITERION   = "kelly"


@dataclass
class Order:
    timestamp: datetime
    side: OrderSide
    order_type: OrderType
    quantity: float
    price: Optional[float] = None
    filled_price: Optional[float] = None
    filled_quantity: float = 0.0
    filled: bool = False
    order_id: str = field(default_factory=lambda: str(np.random.randint(1e9)))
    stop_price: Optional[float] = None
    parent_order_id: Optional[str] = None
    is_stop_loss: bool = False
    is_take_profit: bool = False


@dataclass
class Position:
    symbol: str
    quantity: float = 0.0
    entry_price: float = 0.0
    entry_time: Optional[datetime] = None
    unrealized_pnl: float = 0.0
    realized_pnl: float = 0.0
    side: Optional[OrderSide] = None
    entry_order_id: Optional[str] = None
    stop_loss_price: Optional[float] = None
    take_profit_price: Optional[float] = None
    num_entries: int = 0


@dataclass
class Trade:
    entry_time: datetime
    exit_time: datetime
    entry_side: OrderSide
    exit_side: OrderSide
    entry_price: float
    exit_price: float
    quantity: float
    pnl: float
    pnl_percent: float
    fees: float
    exit_reason: str = "signal"
    bars_held: int = 0


class Strategy(ABC):
    """Abstract base class for trading strategies"""

    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    def generate_signals(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Generate signals from data.
        Returns DataFrame with 'signal' column (1=buy, -1=sell, 0=hold)
        """
        pass


# ============================================================================
# 🤖 GEMINI AI INTEGRATION  (Unchanged from v3.0)
# ============================================================================

class AITradingPersonality(Enum):
    """AI trading personality types"""
    CONSERVATIVE  = "conservative"
    BALANCED      = "balanced"
    AGGRESSIVE    = "aggressive"
    SCALPER       = "scalper"
    SWING_TRADER  = "swing"
    TREND_FOLLOWER = "trend"


class GeminiAIClient:
    """
    🤖 Gemini AI Client for trading decisions
    Connects to Google's Gemini API to make intelligent trading decisions.
    """

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv('GEMINI_API_KEY')
        if not self.api_key:
            raise ValueError(
                "❌ Gemini API key required!\n"
                "Get your FREE key: https://aistudio.google.com/app/apikey\n"
                "Then either:\n"
                "  1. Pass it: GeminiAIClient(api_key='YOUR_KEY')\n"
                "  2. Set env: export GEMINI_API_KEY='YOUR_KEY'"
            )
        self.base_url    = "https://generativelanguage.googleapis.com/v1beta/models"
        self.model       = "gemini-2.0-flash-exp"
        self.max_retries = 3
        self.timeout     = 30

    def analyze_market(
        self,
        market_data: pd.DataFrame,
        current_position: Optional[Position] = None,
        personality: AITradingPersonality = AITradingPersonality.BALANCED,
        context: Optional[str] = None
    ) -> Dict:
        indicators     = self._calculate_indicators(market_data)
        market_summary = self._prepare_market_summary(market_data, indicators, current_position)
        prompt         = self._create_trading_prompt(market_summary, personality, current_position, context)
        try:
            response = self._call_gemini_api(prompt)
            decision = self._parse_ai_response(response)
            decision['indicators'] = indicators
            return decision
        except Exception as e:
            print(f"⚠️  AI Error: {e}")
            return self._fallback_decision(indicators, current_position)

    def _calculate_indicators(self, data: pd.DataFrame) -> Dict:
        df         = data.copy()
        indicators = {}
        indicators['sma_20']      = df['close'].rolling(20).mean().iloc[-1] if len(df) >= 20 else df['close'].mean()
        indicators['sma_50']      = df['close'].rolling(50).mean().iloc[-1] if len(df) >= 50 else df['close'].mean()
        indicators['ema_12']      = df['close'].ewm(span=12).mean().iloc[-1]
        indicators['ema_26']      = df['close'].ewm(span=26).mean().iloc[-1]
        delta = df['close'].diff()
        gain  = (delta.where(delta > 0, 0)).rolling(14).mean()
        loss  = (-delta.where(delta < 0, 0)).rolling(14).mean()
        rs    = gain / loss
        indicators['rsi']         = (100 - (100 / (1 + rs))).iloc[-1] if len(df) >= 14 else 50
        indicators['volatility']  = df['close'].pct_change().std() * 100
        indicators['momentum_10'] = ((df['close'].iloc[-1] / df['close'].iloc[-10]) - 1) * 100 if len(df) >= 10 else 0
        if 'volume' in df.columns and len(df) >= 5:
            indicators['volume_trend'] = df['volume'].iloc[-5:].mean() / df['volume'].mean() if df['volume'].mean() > 0 else 1
        else:
            indicators['volume_trend'] = 1
        indicators['price']   = df['close'].iloc[-1]
        indicators['high_20'] = df['high'].rolling(20).max().iloc[-1] if len(df) >= 20 else df['high'].max()
        indicators['low_20']  = df['low'].rolling(20).min().iloc[-1]  if len(df) >= 20 else df['low'].min()
        return indicators

    def _prepare_market_summary(self, data, indicators, position):
        latest       = data.iloc[-1]
        prev         = data.iloc[-2] if len(data) > 1 else latest
        price_change = ((latest['close'] - prev['close']) / prev['close'] * 100)
        summary = f"""
MARKET DATA:
- Current Price: {indicators['price']:.5f}
- Price Change: {price_change:+.4f}%
- 20-bar High: {indicators['high_20']:.5f}
- 20-bar Low:  {indicators['low_20']:.5f}

TECHNICAL INDICATORS:
- RSI (14): {indicators['rsi']:.1f}
- SMA (20): {indicators['sma_20']:.5f}
- SMA (50): {indicators['sma_50']:.5f}
- EMA (12): {indicators['ema_12']:.5f}
- EMA (26): {indicators['ema_26']:.5f}
- 10-bar Momentum: {indicators['momentum_10']:+.4f}%
- Volatility: {indicators['volatility']:.4f}%
- Volume Trend: {indicators['volume_trend']:.2f}x

POSITION:
"""
        if position and position.quantity > 0:
            unrealized_pnl_pct = ((indicators['price'] - position.entry_price) / position.entry_price * 100)
            summary += (f"- Status: LONG (in position)\n"
                        f"- Entry: {position.entry_price:.5f}\n"
                        f"- Unrealized P&L: {unrealized_pnl_pct:+.2f}%\n")
        else:
            summary += "- Status: FLAT (no position)\n"
        return summary

    def _create_trading_prompt(self, market_summary, personality, position, context):
        personality_traits = {
            AITradingPersonality.CONSERVATIVE:  "You are VERY conservative. Only take high-probability trades with strong confirmation. Require RSI extremes and multiple indicator alignment.",
            AITradingPersonality.BALANCED:       "You balance risk and reward. Look for good setups with reasonable confirmation.",
            AITradingPersonality.AGGRESSIVE:     "You are aggressive and opportunistic. Take trades with moderate signals if momentum supports it.",
            AITradingPersonality.SCALPER:        "You are a scalper. Look for quick entries on small price movements. Exit fast.",
            AITradingPersonality.SWING_TRADER:   "You are a swing trader. Focus on medium-term trends and ignore noise.",
            AITradingPersonality.TREND_FOLLOWER: "You only follow strong trends. Wait for clear directional momentum."
        }
        trait = personality_traits.get(personality, personality_traits[AITradingPersonality.BALANCED])
        return f"""You are an expert cryptocurrency/forex trader AI. {trait}

{market_summary}

{f'ADDITIONAL CONTEXT: {context}' if context else ''}

Based on this data, make a trading decision. Respond ONLY with valid JSON in this EXACT format:

{{
  "signal": 1 or -1 or 0,
  "confidence": 0.75,
  "reasoning": "Brief explanation of your decision"
}}

Where:
- signal: 1 = BUY, -1 = SELL, 0 = HOLD
- confidence: 0.0 to 1.0 (how confident you are)
- reasoning: Short explanation (1-2 sentences max)

Rules:
1. If already in position and see exit signal, return -1 (SELL)
2. If no position and see entry signal, return 1 (BUY)
3. If uncertain or no clear signal, return 0 (HOLD)
4. Be decisive but follow your {personality.value} personality

Respond with JSON only, no other text."""

    def _call_gemini_api(self, prompt: str) -> str:
        url     = f"{self.base_url}/{self.model}:generateContent?key={self.api_key}"
        headers = {"Content-Type": "application/json"}
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.7, "topK": 40, "topP": 0.95, "maxOutputTokens": 500
            }
        }
        for attempt in range(self.max_retries):
            try:
                response = requests.post(url, headers=headers, json=payload, timeout=self.timeout)
                response.raise_for_status()
                result = response.json()
                if 'candidates' in result and len(result['candidates']) > 0:
                    return result['candidates'][0]['content']['parts'][0]['text']
                raise ValueError("No response from Gemini API")
            except requests.exceptions.Timeout:
                if attempt < self.max_retries - 1:
                    time.sleep(2 ** attempt)
                    continue
                raise
            except Exception as e:
                if attempt < self.max_retries - 1:
                    time.sleep(1)
                    continue
                raise
        raise Exception("Max retries exceeded")

    def _parse_ai_response(self, response: str) -> Dict:
        try:
            json_start = response.find('{')
            json_end   = response.rfind('}') + 1
            if json_start >= 0 and json_end > json_start:
                decision = json.loads(response[json_start:json_end])
                if all(k in decision for k in ['signal', 'confidence', 'reasoning']):
                    decision['signal']     = int(decision['signal'])
                    if decision['signal'] not in [-1, 0, 1]:
                        decision['signal'] = 0
                    decision['confidence'] = max(0.0, min(1.0, float(decision['confidence'])))
                    return decision
        except Exception as e:
            pass
        return {'signal': 0, 'confidence': 0.0, 'reasoning': 'Failed to parse AI response'}

    def _fallback_decision(self, indicators, position):
        rsi    = indicators.get('rsi', 50)
        price  = indicators.get('price', 0)
        sma_20 = indicators.get('sma_20', 0)
        if rsi < 30 and price > sma_20:
            return {'signal': 1,  'confidence': 0.6, 'reasoning': 'RSI oversold + price above MA20',  'indicators': indicators}
        elif rsi > 70 and position and position.quantity > 0:
            return {'signal': -1, 'confidence': 0.6, 'reasoning': 'RSI overbought + in position',     'indicators': indicators}
        return     {'signal': 0,  'confidence': 0.5, 'reasoning': 'Using fallback technical analysis','indicators': indicators}


class GeminiAIStrategy(Strategy):
    """🤖 AI-Powered Trading Strategy using Gemini (Unchanged from v3.0)"""

    def __init__(
        self,
        api_key: Optional[str] = None,
        personality: AITradingPersonality = AITradingPersonality.BALANCED,
        lookback_bars: int = 50,
        min_confidence: float = 0.6,
        context: Optional[str] = None,
        log_decisions: bool = True
    ):
        super().__init__(f"GeminiAI_{personality.value}")
        self.ai_client      = GeminiAIClient(api_key)
        self.personality    = personality
        self.lookback_bars  = lookback_bars
        self.min_confidence = min_confidence
        self.context        = context
        self.log_decisions  = log_decisions
        self.decision_log   = []
        print(f"🤖 AI Strategy Initialized: {personality.value}")
        print(f"   Min Confidence: {min_confidence*100}%")
        print(f"   Lookback: {lookback_bars} bars")

    def generate_signals(self, data: pd.DataFrame) -> pd.DataFrame:
        df = data.copy()
        df['signal']        = 0
        df['ai_confidence'] = 0.0
        df['ai_reasoning']  = ""
        print(f"\n🧠 AI analyzing {len(df)} bars...")
        simulated_position = None
        for i in range(max(self.lookback_bars, 50), len(df)):
            recent_data = df.iloc[max(0, i - self.lookback_bars):i]
            try:
                decision   = self.ai_client.analyze_market(
                    market_data=recent_data,
                    current_position=simulated_position,
                    personality=self.personality,
                    context=self.context
                )
                signal     = decision['signal']
                confidence = decision['confidence']
                reasoning  = decision['reasoning']
                if confidence < self.min_confidence:
                    signal = 0
                df.loc[df.index[i], 'signal']        = signal
                df.loc[df.index[i], 'ai_confidence'] = confidence
                df.loc[df.index[i], 'ai_reasoning']  = reasoning
                if self.log_decisions and signal != 0:
                    self.decision_log.append({
                        'timestamp': df.index[i],
                        'price':     df.iloc[i]['close'],
                        'signal':    signal,
                        'confidence': confidence,
                        'reasoning': reasoning
                    })
                    print(f"   🎯 {df.index[i]}: {['SELL', 'HOLD', 'BUY'][signal+1]} "
                          f"({confidence*100:.0f}% conf) - {reasoning[:50]}...")
                if signal == 1 and simulated_position is None:
                    simulated_position = Position(
                        symbol="SIMULATED", quantity=1.0,
                        entry_price=df.iloc[i]['close'], entry_time=df.index[i]
                    )
                elif signal == -1 and simulated_position:
                    simulated_position = None
                time.sleep(4)  # Free tier: 15 RPM
            except Exception as e:
                print(f"   ⚠️  Error at bar {i}: {e}")
                df.loc[df.index[i], 'signal'] = 0
                continue
        print(f"✅ AI analysis complete!")
        print(f"   Total signals: {(df['signal'] != 0).sum()}")
        print(f"   BUY signals:   {(df['signal'] == 1).sum()}")
        print(f"   SELL signals:  {(df['signal'] == -1).sum()}")
        return df

    def get_decision_log(self) -> pd.DataFrame:
        return pd.DataFrame(self.decision_log) if self.decision_log else pd.DataFrame()


class ChatmodelBrainStrategy(Strategy):
    """
    🧠 AI-Powered Strategy using Chatmodel (LM Studio) as the Brain
    Provides intelligent market analysis and signal generation via local AI
    """

    def __init__(
        self,
        logic_type: str = "sma_crossover",
        params: Optional[Dict] = None,
        lookback_bars: int = 50,
        min_signal_strength: float = 0.5,
        enable_ai_enhancement: bool = False,
        context: Optional[str] = None,
        log_decisions: bool = True
    ):
        """
        Initialize Chatmodel Brain Strategy
        
        Args:
            logic_type: Type of logic ("sma_crossover", "rsi", "trend", etc.)
            params: Configuration parameters for the logic
            lookback_bars: Number of bars to analyze
            min_signal_strength: Minimum signal strength threshold (0.0-1.0)
            enable_ai_enhancement: Use AI analysis to filter signals
            context: Additional context for AI
            log_decisions: Log trading decisions
        """
        super().__init__(f"ChatmodelBrain_{logic_type}")
        self.logic_type = logic_type
        self.params = params or self._default_params(logic_type)
        self.lookback_bars = lookback_bars
        self.min_signal_strength = min_signal_strength
        self.enable_ai_enhancement = enable_ai_enhancement
        self.context = context
        self.log_decisions = log_decisions
        self.decision_log = []
        
        # Initialize base strategy if available
        if CHATMODEL_AVAILABLE:
            try:
                self.base_strategy = ChatmodelStrategy(
                    name=f"base_{logic_type}",
                    logic_type=logic_type,
                    params=self.params
                )
            except Exception as e:
                print(f"⚠️  Chatmodel base strategy init failed: {e}")
                self.base_strategy = None
        else:
            self.base_strategy = None
        
        print(f"🧠 Chatmodel Brain Strategy Initialized")
        print(f"   Logic: {logic_type}")
        print(f"   Params: {self.params}")
        print(f"   Signal Strength Threshold: {min_signal_strength*100}%")
        if enable_ai_enhancement:
            print(f"   ✅ AI Enhancement: ENABLED")
        else:
            print(f"   ⊘ AI Enhancement: DISABLED")

    @staticmethod
    def _default_params(logic_type: str) -> Dict:
        """Get default parameters for logic type"""
        defaults = {
            'sma_crossover': {'fast': 10, 'slow': 20},
            'rsi': {'period': 14, 'lower': 30, 'upper': 70},
            'trend': {'period': 20, 'threshold': 0.02},
            'momentum': {'period': 14, 'threshold': 0},
        }
        return defaults.get(logic_type, {})

    def _calculate_signal_strength(self, data: pd.DataFrame, idx: int) -> float:
        """
        Calculate the strength of a signal (0.0 to 1.0)
        Stronger signals come from convergence of multiple indicators
        """
        if idx < 50:
            return 0.5
        
        df = data.iloc[max(0, idx-50):idx+1].copy()
        strength = 0.0
        weight_sum = 0.0
        
        # RSI signal strength
        try:
            delta = df['close'].diff()
            gain = (delta.where(delta > 0, 0)).rolling(14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
            rs = gain / loss
            rsi = 100 - (100 / (1 + rs))
            rsi_val = rsi.iloc[-1]
            
            if rsi_val < 30:
                strength += 0.3 * (30 - rsi_val) / 30  # Strength increases as RSI gets more oversold
            elif rsi_val > 70:
                strength += 0.3 * (rsi_val - 70) / 30  # Strength increases as RSI gets more overbought
            weight_sum += 0.3
        except:
            pass
        
        # Trend strength
        try:
            sma_20 = df['close'].rolling(20).mean().iloc[-1]
            sma_50 = df['close'].rolling(50).mean().iloc[-1]
            current_price = df['close'].iloc[-1]
            
            if current_price > sma_20 > sma_50:
                trend_strength = min(0.3, (current_price - sma_50) / sma_50 * 2)
                strength += trend_strength
            weight_sum += 0.3
        except:
            pass
        
        # Volume confirmation
        try:
            vol_ma = df['volume'].rolling(20).mean().iloc[-1] if 'volume' in df.columns else 1
            current_vol = df['volume'].iloc[-1] if 'volume' in df.columns else 1
            
            if vol_ma > 0 and current_vol > vol_ma:
                vol_strength = min(0.4, (current_vol - vol_ma) / vol_ma * 0.5)
                strength += vol_strength
            weight_sum += 0.4
        except:
            pass
        
        return min(1.0, strength / weight_sum if weight_sum > 0 else 0.5)

    def generate_signals(self, data: pd.DataFrame) -> pd.DataFrame:
        """Generate trading signals using chatmodel brain logic"""
        df = data.copy()
        df['signal'] = 0
        df['signal_strength'] = 0.0
        df['reasoning'] = ""
        
        print(f"\n🧠 Chatmodel Brain analyzing {len(df)} bars using '{self.logic_type}' logic...")
        
        # Use base strategy if available
        if self.base_strategy:
            try:
                df_with_signals = self.base_strategy.generate_signals(df)
                df['signal'] = df_with_signals['signal']
            except Exception as e:
                print(f"   ⚠️  Base strategy failed: {e}")
                return df
        else:
            # Fallback: simple logic
            print(f"   ⚠️  Base strategy unavailable, using fallback logic")
            df = self._fallback_signal_generation(df)
        
        # Calculate signal strength for each signal
        signal_count = 0
        for i in range(self.lookback_bars, len(df)):
            if df.iloc[i]['signal'] != 0:
                strength = self._calculate_signal_strength(data, i)
                df.loc[df.index[i], 'signal_strength'] = strength
                
                # Filter by minimum signal strength
                if strength < self.min_signal_strength:
                    df.loc[df.index[i], 'signal'] = 0
                    df.loc[df.index[i], 'reasoning'] = f"Signal strength {strength:.2%} below threshold"
                else:
                    signal_count += 1
                    direction = "BUY" if df.iloc[i]['signal'] == 1 else "SELL"
                    df.loc[df.index[i], 'reasoning'] = f"{direction} signal (strength: {strength:.2%})"
                    
                    if self.log_decisions:
                        self.decision_log.append({
                            'timestamp': df.index[i],
                            'price': df.iloc[i]['close'],
                            'signal': df.iloc[i]['signal'],
                            'strength': strength,
                            'reasoning': df.loc[df.index[i], 'reasoning']
                        })
                        print(f"   🎯 {df.index[i]}: {direction} ({strength*100:.1f}% strength)")
        
        print(f"✅ Chatmodel analysis complete!")
        print(f"   Total signals: {signal_count}")
        print(f"   BUY signals: {(df['signal'] == 1).sum()}")
        print(f"   SELL signals: {(df['signal'] == -1).sum()}")
        
        return df

    def _fallback_signal_generation(self, df: pd.DataFrame) -> pd.DataFrame:
        """Fallback logic when base strategy unavailable"""
        df['fast_ma'] = df['close'].rolling(window=10).mean()
        df['slow_ma'] = df['close'].rolling(window=20).mean()
        
        df.loc[(df['fast_ma'] > df['slow_ma']) & 
               (df['fast_ma'].shift(1) <= df['slow_ma'].shift(1)), 'signal'] = 1
        
        df.loc[(df['fast_ma'] < df['slow_ma']) & 
               (df['fast_ma'].shift(1) >= df['slow_ma'].shift(1)), 'signal'] = -1
        
        return df

    def get_decision_log(self) -> pd.DataFrame:
        """Return decision log as DataFrame"""
        return pd.DataFrame(self.decision_log) if self.decision_log else pd.DataFrame()


# ============================================================================
# BACKTEST ENGINE (Unchanged from v3.0)
# ============================================================================

class BacktestEngine:
    """Professional backtesting engine - unchanged from v3.0"""

    def __init__(
        self,
        initial_capital: float = 10000.0,
        commission: float = 0.001,
        slippage: float = 0.0005,
        position_size: float = 0.95,
        risk_per_trade: float = 0.02,
        sizing_method: RiskSizingMethod = RiskSizingMethod.FIXED_CAPITAL,
        use_stop_loss: bool = False,
        stop_loss_pct: float = 0.02,
        use_take_profit: bool = False,
        take_profit_pct: float = 0.04,
        max_pyramiding: int = 1,
        leverage: float = 1.0,
        partial_fills: bool = False,
        execution_delay_bars: int = 0,
        atr_period: int = 14,
        atr_multiplier: float = 2.0,
    ):
        self.initial_capital      = initial_capital
        self.commission           = commission
        self.slippage             = slippage
        self.position_size        = position_size
        self.risk_per_trade       = risk_per_trade
        self.sizing_method        = sizing_method
        self.use_stop_loss        = use_stop_loss
        self.stop_loss_pct        = stop_loss_pct
        self.use_take_profit      = use_take_profit
        self.take_profit_pct      = take_profit_pct
        self.max_pyramiding       = max_pyramiding
        self.leverage             = leverage
        self.partial_fills        = partial_fills
        self.execution_delay_bars = execution_delay_bars
        self.atr_period           = atr_period
        self.atr_multiplier       = atr_multiplier
        self.cash                 = initial_capital
        self.position             = Position(symbol="")
        self.trades: List[Trade]  = []
        self.equity_curve: List[Dict] = []
        self.orders: List[Order]  = []
        self.pending_orders: List[Order] = []
        self.timeframe: Optional[Timeframe] = None
        self.bars_per_year: float = 365

    def calculate_atr(self, data: pd.DataFrame, period: int = 14) -> pd.Series:
        high  = data['high']
        low   = data['low']
        close = data['close']
        tr1   = high - low
        tr2   = abs(high - close.shift())
        tr3   = abs(low  - close.shift())
        tr    = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        return tr.rolling(window=period).mean()

    def calculate_position_size(self, price, atr=None, stop_distance=None):
        available_capital = self.cash * self.leverage
        if self.sizing_method == RiskSizingMethod.FIXED_CAPITAL:
            return (available_capital * self.position_size) / price
        elif self.sizing_method == RiskSizingMethod.FIXED_RISK:
            if stop_distance is None:
                stop_distance = price * self.stop_loss_pct
            return min((self.cash * self.risk_per_trade) / stop_distance, available_capital / price)
        elif self.sizing_method == RiskSizingMethod.ATR_BASED:
            if atr is None or atr == 0:
                return (available_capital * self.position_size) / price
            return min((self.cash * self.risk_per_trade) / (atr * self.atr_multiplier), available_capital / price)
        elif self.sizing_method == RiskSizingMethod.VOLATILITY_SCALED:
            if atr is None or atr == 0:
                return (available_capital * self.position_size) / price
            return (available_capital * self.position_size * min(price / (atr * 10), 2.0)) / price
        return (available_capital * self.position_size) / price

    def create_stop_orders(self, entry_order, entry_price, atr=None):
        stop_orders = []
        if self.use_stop_loss:
            stop_price = (entry_price - atr * self.atr_multiplier
                          if atr and self.sizing_method == RiskSizingMethod.ATR_BASED
                          else entry_price * (1 - self.stop_loss_pct))
            sl = Order(timestamp=entry_order.timestamp, side=OrderSide.SELL,
                       order_type=OrderType.STOP_LOSS, quantity=entry_order.filled_quantity,
                       stop_price=stop_price, parent_order_id=entry_order.order_id, is_stop_loss=True)
            stop_orders.append(sl)
            self.position.stop_loss_price = stop_price
        if self.use_take_profit:
            tp_price = entry_price * (1 + self.take_profit_pct)
            tp = Order(timestamp=entry_order.timestamp, side=OrderSide.SELL,
                       order_type=OrderType.TAKE_PROFIT, quantity=entry_order.filled_quantity,
                       stop_price=tp_price, parent_order_id=entry_order.order_id, is_take_profit=True)
            stop_orders.append(tp)
            self.position.take_profit_price = tp_price
        return stop_orders

    def check_stop_orders(self, current_bar):
        triggered = []
        for order in self.pending_orders[:]:
            if order.order_type == OrderType.STOP_LOSS and current_bar['low'] <= order.stop_price:
                triggered.append(order)
                self.pending_orders.remove(order)
            elif order.order_type == OrderType.TAKE_PROFIT and current_bar['high'] >= order.stop_price:
                triggered.append(order)
                self.pending_orders.remove(order)
        return triggered

    def execute_order(self, order, current_price, current_bar=None):
        fill_quantity = order.quantity
        if self.partial_fills and order.order_type == OrderType.MARKET:
            fill_quantity *= np.random.uniform(0.8, 1.0)
        if order.order_type == OrderType.STOP_LOSS:
            fill_price = order.stop_price * (1 - self.slippage * 2)
        elif order.order_type == OrderType.TAKE_PROFIT:
            fill_price = order.stop_price * (1 + self.slippage * 0.5)
        elif order.side == OrderSide.BUY:
            fill_price = current_price * (1 + self.slippage)
        else:
            fill_price = current_price * (1 - self.slippage)
        order_value = fill_quantity * fill_price
        fee         = order_value * self.commission
        if order.side == OrderSide.BUY:
            total_cost = order_value + fee
            if total_cost > self.cash:
                return False
            self.cash -= total_cost
            if self.position.quantity > 0:
                total_qty = self.position.quantity + fill_quantity
                self.position.entry_price = ((self.position.entry_price * self.position.quantity +
                                               fill_price * fill_quantity) / total_qty)
                self.position.quantity    = total_qty
                self.position.num_entries += 1
            else:
                self.position.quantity       = fill_quantity
                self.position.entry_price    = fill_price
                self.position.entry_time     = order.timestamp
                self.position.side           = OrderSide.BUY
                self.position.entry_order_id = order.order_id
                self.position.num_entries    = 1
        else:
            if fill_quantity > self.position.quantity:
                fill_quantity = self.position.quantity
            if fill_quantity == 0:
                return False
            self.cash += (fill_quantity * fill_price) - fee
            pnl         = (fill_price - self.position.entry_price) * fill_quantity - fee
            pnl_percent = ((fill_price - self.position.entry_price) / self.position.entry_price * 100)
            bars_held   = 0
            if self.position.entry_time and hasattr(order.timestamp, 'date'):
                bars_held = (order.timestamp - self.position.entry_time).days
            exit_reason = ("stop_loss"   if order.is_stop_loss   else
                           "take_profit" if order.is_take_profit else "signal")
            self.trades.append(Trade(
                entry_time=self.position.entry_time or order.timestamp,
                exit_time=order.timestamp,
                entry_side=self.position.side or OrderSide.BUY,
                exit_side=OrderSide.SELL,
                entry_price=self.position.entry_price,
                exit_price=fill_price,
                quantity=fill_quantity,
                pnl=pnl, pnl_percent=pnl_percent, fees=fee,
                exit_reason=exit_reason, bars_held=bars_held
            ))
            self.position.quantity     -= fill_quantity
            self.position.realized_pnl += pnl
            if self.position.quantity == 0:
                self.position.entry_price       = 0.0
                self.position.entry_time        = None
                self.position.side              = None
                self.position.num_entries       = 0
                self.position.stop_loss_price   = None
                self.position.take_profit_price = None
                self.pending_orders             = []
        order.filled          = True
        order.filled_price    = fill_price
        order.filled_quantity = fill_quantity
        return True

    def update_equity(self, timestamp, current_price):
        unrealized_pnl = ((current_price - self.position.entry_price) * self.position.quantity
                          if self.position.quantity > 0 else 0.0)
        self.equity_curve.append({
            'timestamp':      timestamp,
            'cash':           self.cash,
            'position_value': self.position.quantity * current_price,
            'total_equity':   self.cash + self.position.quantity * current_price,
            'unrealized_pnl': unrealized_pnl,
            'realized_pnl':   self.position.realized_pnl
        })

    def run(self, data: pd.DataFrame, strategy: Strategy, timeframe: Optional[str] = None) -> Dict:
        self.timeframe     = Timeframe.from_string(timeframe) if timeframe else Timeframe.detect_from_data(data)
        self.bars_per_year = self.timeframe.bars_per_year
        print(f"⏰ Timeframe: {self.timeframe.display_name} ({self.timeframe.bars_per_year:.0f} bars/year)")
        self.cash = self.initial_capital
        self.position = Position(symbol=data.get('symbol', [''])[0] if 'symbol' in data.columns else '')
        self.trades = []
        self.equity_curve = []
        self.orders = []
        self.pending_orders = []
        atr_values = None
        if self.sizing_method in [RiskSizingMethod.ATR_BASED, RiskSizingMethod.VOLATILITY_SCALED]:
            if all(c in data.columns for c in ['high', 'low', 'close']):
                atr_values = self.calculate_atr(data, self.atr_period)
        print(f"🔄 Generating signals for: {strategy.name}")
        signal_data = strategy.generate_signals(data)
        if atr_values is not None:
            signal_data['atr'] = atr_values
        if 'signal' not in signal_data.columns:
            raise ValueError("Strategy must return DataFrame with 'signal' column!")
        print(f"🏃 Running backtest on {len(signal_data)} bars...")
        print(f"⚙️  Settings: {self.sizing_method.value} sizing, leverage={self.leverage}x")
        if self.use_stop_loss:
            print(f"🛑 Stop-loss: {self.stop_loss_pct*100}%")
        if self.use_take_profit:
            print(f"🎯 Take-profit: {self.take_profit_pct*100}%")
        for idx, row in signal_data.iterrows():
            timestamp     = row.name if isinstance(row.name, datetime) else row.get('timestamp')
            current_price = row['close']
            signal        = row.get('signal', 0)
            current_atr   = row.get('atr', None)
            for stop_order in self.check_stop_orders(row):
                self.execute_order(stop_order, stop_order.stop_price, row)
                self.orders.append(stop_order)
            if signal == 1 and self.position.num_entries < self.max_pyramiding:
                stop_distance = None
                if self.use_stop_loss:
                    stop_distance = (current_atr * self.atr_multiplier
                                     if current_atr and self.sizing_method == RiskSizingMethod.ATR_BASED
                                     else current_price * self.stop_loss_pct)
                qty   = self.calculate_position_size(current_price, current_atr, stop_distance)
                order = Order(timestamp=timestamp, side=OrderSide.BUY, order_type=OrderType.MARKET, quantity=qty)
                if self.execute_order(order, current_price, row):
                    self.orders.append(order)
                    self.pending_orders.extend(self.create_stop_orders(order, order.filled_price, current_atr))
            elif signal == -1 and self.position.quantity > 0:
                order = Order(timestamp=timestamp, side=OrderSide.SELL,
                              order_type=OrderType.MARKET, quantity=self.position.quantity)
                self.execute_order(order, current_price, row)
                self.orders.append(order)
            self.update_equity(timestamp, current_price)
        if self.position.quantity > 0:
            order = Order(timestamp=signal_data.index[-1], side=OrderSide.SELL,
                          order_type=OrderType.MARKET, quantity=self.position.quantity)
            self.execute_order(order, signal_data.iloc[-1]['close'])
        metrics = self.calculate_metrics()
        print(f"✅ Backtest completed: {len(self.trades)} trades executed\n")
        return {
            'metrics':      metrics,
            'trades':       self.trades,
            'equity_curve': pd.DataFrame(self.equity_curve),
            'orders':       self.orders,
            'timeframe':    self.timeframe.display_name
        }

    def calculate_metrics(self) -> Dict:
        if not self.equity_curve:
            return {}
        equity_df = pd.DataFrame(self.equity_curve)
        equity_df.set_index('timestamp', inplace=True)
        final_equity = equity_df['total_equity'].iloc[-1]
        total_return = (final_equity - self.initial_capital) / self.initial_capital * 100
        equity_df['returns'] = equity_df['total_equity'].pct_change()
        sharpe_ratio = (equity_df['returns'].mean() / equity_df['returns'].std() * np.sqrt(self.bars_per_year)
                        if len(equity_df) > 1 and equity_df['returns'].std() > 0 else 0.0)
        equity_df['cummax']   = equity_df['total_equity'].cummax()
        equity_df['drawdown'] = (equity_df['total_equity'] - equity_df['cummax']) / equity_df['cummax'] * 100
        max_drawdown = equity_df['drawdown'].min()
        if self.trades:
            winning_trades    = [t for t in self.trades if t.pnl > 0]
            losing_trades     = [t for t in self.trades if t.pnl < 0]
            stop_loss_exits   = [t for t in self.trades if t.exit_reason == "stop_loss"]
            take_profit_exits = [t for t in self.trades if t.exit_reason == "take_profit"]
            signal_exits      = [t for t in self.trades if t.exit_reason == "signal"]
            win_rate          = len(winning_trades) / len(self.trades) * 100
            avg_win           = np.mean([t.pnl for t in winning_trades]) if winning_trades else 0
            avg_loss          = np.mean([t.pnl for t in losing_trades])  if losing_trades  else 0
            total_win_pnl     = sum(t.pnl for t in winning_trades)
            total_loss_pnl    = sum(t.pnl for t in losing_trades)
            profit_factor     = (abs(total_win_pnl) / abs(total_loss_pnl)
                                 if losing_trades and total_loss_pnl != 0 else 0)
            total_fees        = sum(t.fees for t in self.trades)
            avg_bars_held     = np.mean([t.bars_held for t in self.trades])
        else:
            winning_trades = losing_trades = stop_loss_exits = take_profit_exits = signal_exits = []
            win_rate = avg_win = avg_loss = profit_factor = total_fees = avg_bars_held = 0
        return {
            'initial_capital':    self.initial_capital,
            'final_equity':       final_equity,
            'total_return':       total_return,
            'total_return_pct':   total_return,
            'sharpe_ratio':       sharpe_ratio,
            'max_drawdown':       max_drawdown,
            'max_drawdown_pct':   max_drawdown,
            'total_trades':       len(self.trades),
            'winning_trades':     len(winning_trades),
            'losing_trades':      len(losing_trades),
            'win_rate':           win_rate,
            'avg_win':            avg_win,
            'avg_loss':           avg_loss,
            'profit_factor':      profit_factor,
            'total_fees':         total_fees,
            'stop_loss_exits':    len(stop_loss_exits),
            'take_profit_exits':  len(take_profit_exits),
            'signal_exits':       len(signal_exits),
            'avg_bars_held':      avg_bars_held,
            'leverage_used':      self.leverage,
            'sizing_method':      self.sizing_method.value,
            'timeframe':          self.timeframe.display_name if self.timeframe else "Unknown",
            'bars_per_year':      self.bars_per_year,
        }

    def print_summary(self, metrics: Dict):
        print("\n" + "="*60)
        print("BACKTEST SUMMARY")
        print("="*60)
        print(f"Timeframe:            {metrics.get('timeframe', 'Unknown')}")
        print(f"Initial Capital:      ${metrics['initial_capital']:,.2f}")
        print(f"Final Equity:         ${metrics['final_equity']:,.2f}")
        print(f"Total Return:         {metrics['total_return']:.2f}%")
        print(f"Sharpe Ratio:         {metrics['sharpe_ratio']:.3f}")
        print(f"Max Drawdown:         {metrics['max_drawdown']:.2f}%")
        print(f"\nTotal Trades:         {metrics['total_trades']}")
        print(f"Winning Trades:       {metrics['winning_trades']}")
        print(f"Losing Trades:        {metrics['losing_trades']}")
        print(f"Win Rate:             {metrics['win_rate']:.2f}%")
        print(f"Average Win:          ${metrics['avg_win']:.2f}")
        print(f"Average Loss:         ${metrics['avg_loss']:.2f}")
        print(f"Profit Factor:        {metrics['profit_factor']:.3f}")
        print(f"Total Fees:           ${metrics['total_fees']:.2f}")
        print(f"\n--- ENHANCED METRICS ---")
        print(f"Stop-Loss Exits:      {metrics['stop_loss_exits']}")
        print(f"Take-Profit Exits:    {metrics['take_profit_exits']}")
        print(f"Signal Exits:         {metrics['signal_exits']}")
        print(f"Avg Bars Held:        {metrics['avg_bars_held']:.1f}")
        print(f"Leverage Used:        {metrics['leverage_used']}x")
        print(f"Sizing Method:        {metrics['sizing_method']}")
        print("="*60 + "\n")


# ============================================================================
# DATA FETCHERS
# ============================================================================

# ── ✅ CRYPTO — Bybit (UNCHANGED from v3.0) ────────────────────────────────

class BybitDataFetcher:
    """
    Fetch crypto data from Bybit  ← UNCHANGED from v3.0
    """

    def __init__(self):
        self.base_url = "https://api.bybit.com"

    def get_klines(
        self,
        symbol: str = "BTCUSDT",
        interval: str = "D",
        timeframe: Optional[Timeframe] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: int = 1000,
        category: str = "spot"
    ) -> pd.DataFrame:
        if timeframe:
            interval = timeframe.api_value
        if end_time is None:
            end_time = datetime.now()
        if start_time is None:
            tf = Timeframe.from_string(interval)
            if tf.minutes <= 15:
                start_time = end_time - timedelta(days=30)
            elif tf.minutes <= 240:
                start_time = end_time - timedelta(days=180)
            else:
                start_time = end_time - timedelta(days=365)
        if end_time > datetime.now():
            end_time = datetime.now()
        if start_time >= end_time:
            tf = Timeframe.from_string(interval)
            if tf.minutes <= 15:
                start_time = end_time - timedelta(days=30)
            elif tf.minutes <= 240:
                start_time = end_time - timedelta(days=180)
            else:
                start_time = end_time - timedelta(days=365)
        start_ts      = int(start_time.timestamp() * 1000)
        end_ts        = int(end_time.timestamp() * 1000)
        all_data      = []
        current_start = start_ts
        tf_display    = Timeframe.from_string(interval).display_name
        print(f"📡 Connecting to Bybit API...")
        print(f"📊 Fetching {symbol} data ({tf_display}, {category} market)")
        print(f"📅 Date range: {start_time.date()} to {end_time.date()}")
        max_iterations = 10
        iteration      = 0
        while current_start < end_ts and iteration < max_iterations:
            iteration += 1
            endpoint = f"{self.base_url}/v5/market/kline"
            params   = {
                'category': category, 'symbol': symbol, 'interval': interval,
                'start': current_start, 'end': end_ts, 'limit': limit
            }
            try:
                response = requests.get(endpoint, params=params, timeout=10)
                response.raise_for_status()
                data = response.json()
                if data['retCode'] != 0:
                    print(f"❌ Bybit API Error: {data['retMsg']}")
                    break
                klines = data['result']['list']
                if not klines:
                    break
                all_data.extend(klines)
                oldest_ts = int(klines[-1][0])
                if oldest_ts <= current_start:
                    break
                current_start = oldest_ts - 1
                print(f"   Fetched {len(klines)} candles... Total: {len(all_data)}")
                if len(klines) < limit:
                    break
                time.sleep(0.1)
            except Exception as e:
                print(f"❌ Error: {e}")
                break
        if not all_data:
            return pd.DataFrame()
        df = pd.DataFrame(all_data, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume', 'turnover'])
        df['timestamp'] = pd.to_datetime(df['timestamp'].astype(float), unit='ms')
        for col in ['open', 'high', 'low', 'close', 'volume']:
            df[col] = df[col].astype(float)
        df = df.sort_values('timestamp').reset_index(drop=True)
        df = df.drop_duplicates(subset=['timestamp'], keep='first')
        print(f"✅ Successfully fetched {len(df)} candles")
        return df


# ── ✅ FOREX — MetaTrader5 (REPLACES Twelve Data API) ─────────────────────

class ForexDataFetcher:
    """
    🌍 Fetch Forex data from MetaTrader5 (MT5)

    Replaces the old Twelve Data API fetcher.
    Now pulls data DIRECTLY from your MT5 broker terminal — no API key needed!

    SUPPORTS:
    ✅ All Forex pairs  (EURUSD, GBPUSD, USDJPY, AUDUSD, USDCAD, etc.)
    ✅ Gold / Silver    (XAUUSD, XAGUSD)
    ✅ Indices          (US30, NAS100, SPX500 — if your broker offers them)
    ✅ Crypto on MT5    (BTCUSD, ETHUSD — if your broker offers them)
    ✅ All timeframes   (M1, M5, M15, H1, H4, D1, W1, MN1)

    HOW TO USE:
        # Simple — works if MT5 is already open & logged in on your PC:
        fetcher = ForexDataFetcher()
        df = fetcher.get_klines("EURUSD", Timeframe.H4, num_bars=500)

        # With login credentials:
        fetcher = ForexDataFetcher(login=12345678, password="MyPass", server="XM-Demo")
        df = fetcher.get_klines("GBPUSD", Timeframe.D1, num_bars=365)

        # Context manager (auto connect/disconnect):
        with ForexDataFetcher() as fetcher:
            df = fetcher.get_klines("USDJPY", Timeframe.H1, num_bars=1000)

    FREE DEMO BROKERS (MT5):
        - XM:          https://www.xm.com/
        - Deriv:       https://deriv.com/
        - IC Markets:  https://www.icmarkets.com/
        - Pepperstone: https://pepperstone.com/

    REQUIREMENTS:
        pip install MetaTrader5
        NOTE: Only works on Windows.
    """

    def __init__(
        self,
        login: Optional[int] = None,
        password: Optional[str] = None,
        server: Optional[str] = None,
        path: Optional[str] = None
    ):
        """
        Initialize MT5 Forex fetcher.

        Args:
            login:    MT5 account number   (optional if MT5 already open)
            password: MT5 account password (optional if MT5 already open)
            server:   Broker server name   (optional if MT5 already open)
            path:     Path to MT5 terminal .exe (optional)
        """
        if not MT5_AVAILABLE:
            raise ImportError(
                "MetaTrader5 package not installed!\n"
                "Run: pip install MetaTrader5\n"
                "Note: Only works on Windows."
            )
        self.login      = login
        self.password   = password
        self.server     = server
        self.path       = path
        self._connected = False

    # ── Connection management ──────────────────────────────────────────────

    def connect(self) -> bool:
        """Connect to MT5 terminal. Returns True if successful."""
        print("📡 Connecting to MetaTrader5 terminal...")
        init_kwargs = {}
        if self.path:     init_kwargs['path']     = self.path
        if self.login:    init_kwargs['login']    = self.login
        if self.password: init_kwargs['password'] = self.password
        if self.server:   init_kwargs['server']   = self.server

        if not mt5.initialize(**init_kwargs):
            error = mt5.last_error()
            print(f"❌ MT5 connection failed: {error}")
            print("   Make sure MetaTrader5 terminal is open and logged in!")
            return False

        account = mt5.account_info()
        if account:
            print(f"✅ Connected to MT5!")
            print(f"   Broker  : {account.company}")
            print(f"   Account : {account.login}")
            print(f"   Server  : {account.server}")
            print(f"   Balance : {account.balance:,.2f} {account.currency}")

        self._connected = True
        return True

    def disconnect(self):
        """Disconnect from MT5 terminal."""
        if self._connected:
            mt5.shutdown()
            self._connected = False
            print("🔌 Disconnected from MT5.")

    def __enter__(self):
        """Allow usage with 'with' statement."""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Auto-disconnect on exit."""
        self.disconnect()

    # ── Symbol helpers ─────────────────────────────────────────────────────

    def get_available_symbols(self, filter_str: Optional[str] = None) -> List[str]:
        """
        List all symbols available on your broker.
        E.g. fetcher.get_available_symbols("USD") → all USD pairs
        """
        if not self._connected:
            self.connect()
        symbols = mt5.symbols_get(filter_str) if filter_str else mt5.symbols_get()
        return [s.name for s in symbols] if symbols else []

    def symbol_exists(self, symbol: str) -> bool:
        """Check if a symbol exists on your broker."""
        if not self._connected:
            self.connect()
        return mt5.symbol_info(symbol) is not None

    # ── Main data fetcher ──────────────────────────────────────────────────

    def get_klines(
        self,
        symbol: str = "EURUSD",
        timeframe: Timeframe = Timeframe.D1,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        num_bars: Optional[int] = None,
        interval: Optional[str] = None    # ← kept for backward compatibility
    ) -> pd.DataFrame:
        """
        Fetch historical OHLCV data from MT5.

        Args:
            symbol:     Forex pair e.g. "EURUSD", "GBPUSD", "XAUUSD"
            timeframe:  Timeframe enum  e.g. Timeframe.H4, Timeframe.D1
            start_time: Start date  (used if num_bars is None)
            end_time:   End date    (defaults to now)
            num_bars:   Number of bars to fetch (easiest option)
                        e.g. num_bars=500 → last 500 candles
            interval:   Ignored — kept only so old code doesn't break

        Returns:
            DataFrame with columns: timestamp, open, high, low, close, volume
            (volume = MT5 tick volume, proxy for activity since forex has no real volume)
        """
        # Auto-connect if needed
        if not self._connected:
            if not self.connect():
                return pd.DataFrame()

        # Validate symbol
        if not self.symbol_exists(symbol):
            print(f"❌ Symbol '{symbol}' not found on your broker!")
            print(f"   Tip: call fetcher.get_available_symbols() to see what's available")
            return pd.DataFrame()

        # Enable symbol for data access
        mt5.symbol_select(symbol, True)

        print(f"\n📡 Fetching {symbol} data from MT5...")
        print(f"   Timeframe: {timeframe.display_name}")

        # Fetch by number of bars (simplest)
        if num_bars is not None:
            print(f"   Bars: last {num_bars} candles")
            rates = mt5.copy_rates_from_pos(symbol, timeframe.mt5_value, 0, num_bars)

        # Fetch by date range
        else:
            if end_time is None:
                end_time = datetime.now()
            if start_time is None:
                # Default lookback based on timeframe
                if timeframe.minutes <= 5:
                    start_time = end_time - timedelta(days=30)
                elif timeframe.minutes <= 60:
                    start_time = end_time - timedelta(days=180)
                elif timeframe.minutes <= 240:
                    start_time = end_time - timedelta(days=365)
                else:
                    start_time = end_time - timedelta(days=365 * 3)
            print(f"   Date range: {start_time.date()} to {end_time.date()}")
            rates = mt5.copy_rates_range(symbol, timeframe.mt5_value, start_time, end_time)

        # Handle empty response
        if rates is None or len(rates) == 0:
            error = mt5.last_error()
            print(f"❌ No data returned for {symbol}!")
            print(f"   MT5 Error : {error}")
            print(f"   Check that your broker has history for this symbol/timeframe.")
            return pd.DataFrame()

        # Build DataFrame
        df = pd.DataFrame(rates)
        df['timestamp'] = pd.to_datetime(df['time'], unit='s')

        # Use tick_volume as volume proxy (forex has no real centralized volume)
        df = df.rename(columns={'tick_volume': 'volume'})

        # Select standard columns
        df = df[['timestamp', 'open', 'high', 'low', 'close', 'volume']].copy()

        # Ensure correct types
        for col in ['open', 'high', 'low', 'close', 'volume']:
            df[col] = df[col].astype(float)

        # Sort oldest → newest and remove duplicates
        df = df.sort_values('timestamp').drop_duplicates('timestamp').reset_index(drop=True)

        print(f"✅ Successfully fetched {len(df):,} candles from MT5")
        print(f"   From: {df['timestamp'].iloc[0]}")
        print(f"   To  : {df['timestamp'].iloc[-1]}")

        return df


# ============================================================================
# 🚀 FASTAPI WRAPPER FOR BACKTEST ENGINE
# ============================================================================

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any

# ── Pydantic Models ────────────────────────────────────────────────────────

class SimpleStrategy(Strategy):
    """Simple SMA crossover strategy for API usage"""
    
    def __init__(self, fast_period: int = 5, slow_period: int = 15, name: str = "SMA_Crossover"):
        self.fast_period = fast_period
        self.slow_period = slow_period
        self.name = name
        self.fast_ma = None
        self.slow_ma = None
    
    def generate_signal(self, data: pd.DataFrame, index: int) -> Signal:
        if index < self.slow_period:
            return Signal.HOLD
        
        self.fast_ma = data['close'].iloc[:index+1].rolling(self.fast_period).mean().iloc[-1]
        self.slow_ma = data['close'].iloc[:index+1].rolling(self.slow_period).mean().iloc[-1]
        
        if self.fast_ma > self.slow_ma:
            return Signal.BUY
        elif self.fast_ma < self.slow_ma:
            return Signal.SELL
        return Signal.HOLD


class BacktestRequestPayload(BaseModel):
    """API request model for backtest"""
    user_id: str
    symbol: str = "BTCUSDT"
    timeframe: str = "1h"
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    strategy_type: str = "sma_crossover"  # sma_crossover, rsi, momentum, etc.
    initial_capital: float = 10000.0
    position_size: float = 0.95
    use_stop_loss: bool = False
    stop_loss_pct: float = 0.02
    use_take_profit: bool = False
    take_profit_pct: float = 0.04
    risk_per_trade: float = 0.02
    leverage: float = 1.0
    strategy_params: Optional[Dict[str, Any]] = None  # Custom strategy parameters


class BacktestResponsePayload(BaseModel):
    """API response model for backtest results"""
    status: str
    symbol: str
    timeframe: str
    initial_capital: float
    final_value: float
    total_return: float
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    profit_factor: float
    max_drawdown: float
    sharpe_ratio: float
    sortino_ratio: float
    results: Optional[Dict[str, Any]] = None
    message: str


# ── FastAPI App ────────────────────────────────────────────────────────────

app = FastAPI(
    title="Crypto Backtest Engine API",
    description="Backtesting engine for cryptocurrency trading strategies via Bybit",
    version="3.1.0"
)

# Add CORS middleware
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "engine": "BacktestEngine v3.1"}

@app.post("/backtest", response_model=BacktestResponsePayload)
async def run_backtest(request: BacktestRequestPayload):
    """
    Run a backtest on cryptocurrency data from Bybit.
    
    Supports:
    - Multiple timeframes: 1m, 5m, 15m, 1h, 4h, 1d, 1w, 1M
    - Strategy types: sma_crossover, rsi, momentum
    - Risk management: stop-loss, take-profit, position sizing
    - Advanced metrics: sharpe ratio, sortino ratio, drawdown tracking
    """
    try:
        # Validate timeframe
        timeframe_map = {
            "1m": Timeframe.M1,
            "3m": Timeframe.M3,
            "5m": Timeframe.M5,
            "15m": Timeframe.M15,
            "30m": Timeframe.M30,
            "1h": Timeframe.H1,
            "2h": Timeframe.H2,
            "4h": Timeframe.H4,
            "6h": Timeframe.H6,
            "12h": Timeframe.H12,
            "1d": Timeframe.D1,
            "1w": Timeframe.W1,
            "1M": Timeframe.MN1,
        }
        
        timeframe_obj = timeframe_map.get(request.timeframe.lower())
        if not timeframe_obj:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported timeframe: {request.timeframe}. Use: {', '.join(timeframe_map.keys())}"
            )
        
        # Fetch data from Bybit
        print(f"📡 Fetching {request.symbol} data ({request.timeframe})...")
        fetcher = BybitDataFetcher()
        data = fetcher.get_klines(
            symbol=request.symbol,
            timeframe=timeframe_obj,
            category="spot"
        )
        
        if data.empty:
            raise HTTPException(
                status_code=400,
                detail=f"No data found for {request.symbol} on {request.timeframe} timeframe"
            )
        
        # Create strategy
        print(f"🧠 Creating {request.strategy_type} strategy...")
        if request.strategy_type.lower() == "sma_crossover":
            params = request.strategy_params or {"fast": 5, "slow": 15}
            strategy = SimpleStrategy(
                fast_period=int(params.get("fast", 5)),
                slow_period=int(params.get("slow", 15)),
                name=f"SMA({params.get('fast', 5)},{params.get('slow', 15)})"
            )
        else:
            raise HTTPException(
                status_code=400,
                detail=f"Strategy '{request.strategy_type}' not supported. Try: sma_crossover"
            )
        
        # Create backtest engine
        engine = BacktestEngine(
            initial_capital=request.initial_capital,
            position_size=request.position_size,
            risk_per_trade=request.risk_per_trade,
            use_stop_loss=request.use_stop_loss,
            stop_loss_pct=request.stop_loss_pct,
            use_take_profit=request.use_take_profit,
            take_profit_pct=request.take_profit_pct,
            leverage=request.leverage,
        )
        
        # Run backtest
        print(f"🚀 Running backtest on {len(data)} candles...")
        data_with_index = data.set_index('timestamp') if 'timestamp' in data.columns else data
        results = engine.run(data_with_index, strategy, timeframe=request.timeframe)
        
        # Extract metrics
        metrics = results.get('metrics', {})
        
        final_value = metrics.get('final_value', request.initial_capital)
        total_return = ((final_value - request.initial_capital) / request.initial_capital) * 100 if request.initial_capital > 0 else 0
        
        return BacktestResponsePayload(
            status="success",
            symbol=request.symbol,
            timeframe=request.timeframe,
            initial_capital=request.initial_capital,
            final_value=final_value,
            total_return=total_return,
            total_trades=metrics.get('total_trades', 0),
            winning_trades=metrics.get('winning_trades', 0),
            losing_trades=metrics.get('losing_trades', 0),
            win_rate=metrics.get('win_rate', 0.0),
            profit_factor=metrics.get('profit_factor', 0.0),
            max_drawdown=metrics.get('max_drawdown', 0.0),
            sharpe_ratio=metrics.get('sharpe_ratio', 0.0),
            sortino_ratio=metrics.get('sortino_ratio', 0.0),
            results=results,
            message=f"Backtest completed successfully: {len(data)} candles analyzed"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Backtest failed: {str(e)}"
        )


# ============================================================================
# 🚀 EXAMPLE USAGE
# ============================================================================

if __name__ == "__main__":
    print("="*70)
    print("🤖 AI-POWERED BACKTESTING ENGINE v3.1 (MT5 Forex Edition)")
    print("="*70)
    print("\n🌟 POWERED BY GEMINI 2.0 FLASH + METATRADER5")

    print("\n✨ FEATURES:")
    print("   🧠 AI-driven trading decisions")
    print("   📊 Crypto data  → Bybit API      (no key needed)")
    print("   📊 Forex data   → MetaTrader5    (no key needed!)")
    print("   🎯 Customizable AI personality")
    print("   💡 Trade reasoning and explanations")
    print("   📈 Full backtesting framework integration")
    print("   🛡️  Advanced risk management")

    print("\n" + "="*70)
    print("📝 SETUP INSTRUCTIONS")
    print("="*70)
    print("""
FOR CRYPTO (Bybit — same as before):
   No setup needed! Just run.

FOR FOREX (MT5 — NEW):
   1. Install: pip install MetaTrader5
   2. Download MetaTrader5: https://www.metatrader5.com/
   3. Open a FREE demo account (XM, Deriv, IC Markets, Pepperstone)
   4. Log in to MT5 terminal on your Windows PC
   5. Run this script — it auto-connects!

FOR AI (Gemini — same as before):
   1. Get FREE key: https://aistudio.google.com/app/apikey
   2. Set env: export GEMINI_API_KEY='your_key_here'
    """)

    # ── Configuration ──────────────────────────────────────────────────────
    GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
    USE_AI         = bool(GEMINI_API_KEY)

    if not GEMINI_API_KEY:
        print("⚠️  No Gemini key found. Set GEMINI_API_KEY to enable AI.")
        print("   Skipping AI demo...\n")

    # ══════════════════════════════════════════════════════════════════════
    # EXAMPLE 1: FOREX BACKTEST via MT5  (NEW!)
    # ══════════════════════════════════════════════════════════════════════
    print("="*70)
    print("🎯 EXAMPLE 1: AI Strategy on EURUSD (via MT5)")
    print("="*70)

    if MT5_AVAILABLE and USE_AI:
        # MT5 login credentials — leave as None if MT5 is already open
        MT5_LOGIN    = None   # e.g. 12345678
        MT5_PASSWORD = None   # e.g. "MyPassword123"
        MT5_SERVER   = None   # e.g. "XM-Demo"

        # Fetch Forex data from MT5
        forex_fetcher = ForexDataFetcher(
            login    = MT5_LOGIN,
            password = MT5_PASSWORD,
            server   = MT5_SERVER
        )

        forex_data = forex_fetcher.get_klines(
            symbol    = "EURUSD",
            timeframe = Timeframe.H4,
            num_bars  = 500           # Last 500 x 4-hour bars
        )
        forex_fetcher.disconnect()

        if not forex_data.empty:
            forex_data.set_index('timestamp', inplace=True)

            # Create AI strategy
            ai_strategy = GeminiAIStrategy(
                api_key       = GEMINI_API_KEY,
                personality   = AITradingPersonality.SWING_TRADER,
                lookback_bars = 50,
                min_confidence = 0.65,
                context       = "Forex EURUSD pair, focus on swing trading setups",
                log_decisions = True
            )

            # Run backtest
            engine = BacktestEngine(
                initial_capital = 10_000,
                commission      = 0.00007,   # ~0.7 pip EUR/USD spread
                slippage        = 0.00003,   # ~0.3 pip slippage
                use_stop_loss   = True,
                stop_loss_pct   = 0.015,     # 1.5% SL
                use_take_profit = True,
                take_profit_pct = 0.03,      # 3.0% TP  (2:1 RR)
                sizing_method   = RiskSizingMethod.FIXED_RISK,
                risk_per_trade  = 0.01,      # Risk 1% per trade
                leverage        = 10.0,
            )

            results = engine.run(forex_data, ai_strategy)
            engine.print_summary(results['metrics'])

            # Generate PDF Report
            if PDF_AVAILABLE:
                try:
                    reporter = BacktestReportGenerator(output_dir="backtest_reports")
                    decision_log = ai_strategy.get_decision_log()
                    pdf_path = reporter.generate(
                        results=results,
                        strategy_name="GeminiAI_Swing_Trader",
                        symbol="EURUSD",
                        decision_log=decision_log if not decision_log.empty else None
                    )
                    print(f"📄 PDF Report: {pdf_path}")
                except Exception as e:
                    print(f"⚠️  PDF generation failed: {e}")
            else:
                print("⚠️  PDF module not available. Skipping report generation.")

            # Show AI decision log
            print("\n" + "="*60)
            print("🧠 AI DECISION LOG — EURUSD")
            print("="*60)
            decision_log = ai_strategy.get_decision_log()
            if not decision_log.empty:
                print(decision_log[['timestamp', 'signal', 'confidence', 'reasoning']].to_string())
        else:
            print("⚠️  No EURUSD data fetched. Check MT5 connection.")

    elif not MT5_AVAILABLE:
        print("⚠️  MT5 not installed. Run: pip install MetaTrader5")
    else:
        print("⚠️  No Gemini API key. Set GEMINI_API_KEY to run AI strategy.")

    # ══════════════════════════════════════════════════════════════════════
    # EXAMPLE 2: CRYPTO BACKTEST via Bybit  (UNCHANGED from v3.0)
    # ══════════════════════════════════════════════════════════════════════
    print("\n" + "="*70)
    print("🎯 EXAMPLE 2: Chatmodel Brain Strategy on Bitcoin")
    print("="*70)

    if CHATMODEL_AVAILABLE:
        fetcher = BybitDataFetcher()
        data = fetcher.get_klines(
            symbol    = "BTCUSDT",
            timeframe = Timeframe.D1,
            category  = "spot"
        )

        if not data.empty:
            data = data.tail(100)   # Last 100 days
            data.set_index('timestamp', inplace=True)

            # Create Chatmodel Brain Strategy
            brain_strategy = ChatmodelBrainStrategy(
                logic_type="sma_crossover",
                params={'fast': 10, 'slow': 20},
                lookback_bars=50,
                min_signal_strength=0.6,
                enable_ai_enhancement=False,
                context="Bitcoin trading with SMA crossover",
                log_decisions=True
            )

            engine = BacktestEngine(
                initial_capital=10_000,
                commission=0.001,
                use_stop_loss=True,
                stop_loss_pct=0.05,
                use_take_profit=True,
                take_profit_pct=0.10,
                sizing_method=RiskSizingMethod.FIXED_RISK,
                risk_per_trade=0.02
            )

            results = engine.run(data, brain_strategy)
            engine.print_summary(results['metrics'])

            # Generate PDF Report
            if PDF_AVAILABLE:
                try:
                    reporter = BacktestReportGenerator(output_dir="backtest_reports")
                    decision_log = brain_strategy.get_decision_log()
                    pdf_path = reporter.generate(
                        results=results,
                        strategy_name="ChatmodelBrain_SMA_Crossover",
                        symbol="BTCUSDT",
                        decision_log=decision_log if not decision_log.empty else None
                    )
                    print(f"📄 PDF Report: {pdf_path}")
                except Exception as e:
                    print(f"⚠️  PDF generation failed: {e}")
            else:
                print("⚠️  PDF module not available. Skipping report generation.")

            print("\n" + "="*60)
            print("🧠 CHATMODEL BRAIN DECISION LOG — BTCUSDT")
            print("="*60)
            decision_log = brain_strategy.get_decision_log()
            if not decision_log.empty:
                print(decision_log[['timestamp', 'signal', 'strength', 'reasoning']].to_string())
            else:
                print("No signals generated in this period.")
    else:
        print("⚠️  Chatmodel not available. Skipping example.")

    # ══════════════════════════════════════════════════════════════════════
    # EXAMPLE 3: CRYPTO BACKTEST with Gemini AI  (UNCHANGED from v3.0)
    # ══════════════════════════════════════════════════════════════════════
    print("\n" + "="*70)
    print("🎯 EXAMPLE 3: AI Strategy on Bitcoin (via Bybit — unchanged)")
    print("="*70)

    if USE_AI:
        fetcher = BybitDataFetcher()
        data = fetcher.get_klines(
            symbol    = "BTCUSDT",
            timeframe = Timeframe.D1,
            category  = "spot"
        )

        if not data.empty:
            data = data.tail(100)   # Last 100 days
            data.set_index('timestamp', inplace=True)

            ai_strategy = GeminiAIStrategy(
                api_key       = GEMINI_API_KEY,
                personality   = AITradingPersonality.BALANCED,
                lookback_bars = 50,
                min_confidence = 0.65,
                context       = "Bitcoin bull market 2024-2025",
                log_decisions = True
            )

            engine = BacktestEngine(
                initial_capital = 10_000,
                commission      = 0.001,
                use_stop_loss   = True,
                stop_loss_pct   = 0.05,
                use_take_profit = True,
                take_profit_pct = 0.10,
                sizing_method   = RiskSizingMethod.FIXED_RISK,
                risk_per_trade  = 0.02
            )

            results = engine.run(data, ai_strategy)
            engine.print_summary(results['metrics'])

            # Generate PDF Report
            if PDF_AVAILABLE:
                try:
                    reporter = BacktestReportGenerator(output_dir="backtest_reports")
                    decision_log = ai_strategy.get_decision_log()
                    pdf_path = reporter.generate(
                        results=results,
                        strategy_name="GeminiAI_Balanced",
                        symbol="BTCUSDT",
                        decision_log=decision_log if not decision_log.empty else None
                    )
                    print(f"📄 PDF Report: {pdf_path}")
                except Exception as e:
                    print(f"⚠️  PDF generation failed: {e}")
            else:
                print("⚠️  PDF module not available. Skipping report generation.")

            print("\n" + "="*60)
            print("🧠 AI DECISION LOG — BTCUSDT")
            print("="*60)
            decision_log = ai_strategy.get_decision_log()
            if not decision_log.empty:
                print(decision_log[['timestamp', 'signal', 'confidence', 'reasoning']].to_string())

    # ══════════════════════════════════════════════════════════════════════
    # QUICK REFERENCE — HOW TO USE CHATMODEL BRAIN
    # ══════════════════════════════════════════════════════════════════════
    print("\n" + "="*70)
    print("💡 HOW TO USE CHATMODEL BRAIN STRATEGY")
    print("="*70)
    print("""
The ChatmodelBrainStrategy class provides intelligent market analysis using:
  ✅ Technical logic (SMA Crossover, RSI, Trend, Momentum)
  ✅ Signal strength calculation (0.0-1.0)
  ✅ Multi-indicator convergence analysis
  ✅ Customizable parameters

BASIC USAGE:

# Initialize strategy
brain_strategy = ChatmodelBrainStrategy(
    logic_type="sma_crossover",        # or "rsi", "trend", "momentum"
    params={'fast': 10, 'slow': 20},   # Customize logic parameters
    lookback_bars=50,                  # Historical bars to analyze
    min_signal_strength=0.6,           # Only signals with 60%+ strength
    enable_ai_enhancement=False,       # Enable LM Studio AI filtering
    context="Your trading context",
    log_decisions=True                 # Log all signals
)

# Run backtest
engine = BacktestEngine(...)
results = engine.run(data, brain_strategy)

# Analyze decisions
log = brain_strategy.get_decision_log()

AVAILABLE LOGIC TYPES:
  • sma_crossover  : Fast MA crosses Slow MA (default: 10/20)
  • rsi            : RSI oversold/overbought (default: 14, 30/70)
  • trend          : Trend following with MA alignment
  • momentum       : Momentum-based signals

PARAMETER EXAMPLES:

# SMA Crossover - Fast/Slow periods
sma_params = {'fast': 5, 'slow': 15}

# RSI - Period and levels
rsi_params = {'period': 14, 'lower': 30, 'upper': 70}

# Trend - Period and threshold
trend_params = {'period': 20, 'threshold': 0.02}

# Momentum - Period and threshold
momentum_params = {'period': 14, 'threshold': 0}
    """)

    print("\n✅ Chatmodel Brain Integration Complete! 🧠🚀\n")