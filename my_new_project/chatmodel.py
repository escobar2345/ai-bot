# -*- coding: utf-8 -*-
"""
Advanced Trading AI Assistant - Multi-Timeframe Analysis, Options, Custom Alerts & AI Chat
OPTIMIZED VERSION: Faster AI responses, reduced token usage, better performance
"""

import asyncio
import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import aiohttp
import os
from dataclasses import dataclass, asdict, field
from enum import Enum
import re
import threading

import MetaTrader5 as mt5
from toolkit import BybitTrader, MT5Trader

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

try:
    import websockets
    HAS_WEBSOCKETS = True
except ImportError:
    HAS_WEBSOCKETS = False
    print("⚠️  websockets not installed. Live Bybit data disabled. pip install websockets")

try:
    from openai import AsyncOpenAI
except ImportError:
    print("Please install: pip install openai")

from gemini_client import GeminiClient

import numpy as np
import pandas as pd

try:
    import mss
    import cv2
    from PIL import ImageGrab, Image
    from eye import EyeAnalyzer
    VISUAL_ENABLED = True
except ImportError as e:
    print(f"Visual analysis dependencies not found, disabling feature: {e}")
    VISUAL_ENABLED = False

try:
    from cursormodel import UniversalBot, AIBrain
    CURSOR_ENABLED = True
except ImportError:
    print("[!] cursormodel.py not found. Cursor control disabled.")
    CURSOR_ENABLED = False
    UniversalBot = None
    AIBrain = None

try:
    from screenshare import ScreenShareServer
    # SCREENSHARE DISABLED: Only enable on-demand via /screenshare/start endpoint
    SCREENSHARE_ENABLED = False  # Force disable auto-start - use API endpoints instead
except ImportError:
    SCREENSHARE_ENABLED = False
    print("[!] screenshare.py not found. Screen sharing disabled.")

# NOTE: Backtesting import deferred to avoid circular dependency with cryptobacktest
# These will be imported lazily when needed
BACKTESTING_AVAILABLE = False
BacktestEngine = None
Strategy = None
BacktestFetcher = None
BacktestTimeframe = None
RiskSizingMethod = None



try:
    from cryptobq import StrategyConversationEngine, StrategyAnswers, StrategyCodeGenerator
    STRATEGY_BUILDER_AVAILABLE = True
except ImportError:
    STRATEGY_BUILDER_AVAILABLE = False
    print("[!] cryptobq.py not found. Conversational strategy builder disabled.")

if VISUAL_ENABLED:
    def capture_screen() -> np.ndarray:
        """Capture the primary monitor for analysis."""
        with mss.mss() as sct:
            monitor = sct.monitors[1]
            sct_img = sct.grab(monitor)
            img = np.array(sct_img)
            img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        return img

class Timeframe(Enum):
    """Available timeframes for analysis"""
    M1 = "1m"
    M5 = "5m"
    M15 = "15m"
    M30 = "30m"
    H1 = "1h"
    H4 = "4h"
    D1 = "1d"
    W1 = "1wk"
    MN1 = "1mo"

class AlertType(Enum):
    """Types of alerts"""
    PRICE = "price"
    INDICATOR = "indicator"
    NEWS = "news"
    VOLUME = "volume"
    VOLATILITY = "volatility"
    CUSTOM = "custom"

class AlertCondition(Enum):
    """Alert trigger conditions"""
    ABOVE = "above"
    BELOW = "below"
    CROSSES_ABOVE = "crosses_above"
    CROSSES_BELOW = "crosses_below"
    EQUALS = "equals"
    PERCENT_CHANGE = "percent_change"
    CONTAINS = "contains"

@dataclass
class MarketData:
    """Structure for market data"""
    symbol: str
    timestamp: str
    timeframe: str
    price: float
    volume: float
    bid: float
    ask: float
    high_24h: float
    low_24h: float
    change_percent: float

@dataclass
class TimeframeData:
    """Data for a specific timeframe"""
    timeframe: str
    prices: List[float]
    volumes: List[float]
    highs: List[float]
    lows: List[float]
    closes: List[float]
    timestamps: List[str]

@dataclass
class TechnicalIndicators:
    """Technical analysis indicators"""
    rsi: float
    macd: Dict[str, float]
    moving_averages: Dict[str, float]
    bollinger_bands: Dict[str, float]
    volume_profile: str
    stochastic: Dict[str, float]
    atr: float
    adx: float

@dataclass
class OptionsData:
    """Options chain data and Greeks"""
    symbol: str
    underlying_price: float
    expiration: str
    strike: float
    option_type: str
    bid: float
    ask: float
    last: float
    delta: float
    gamma: float
    theta: float
    vega: float
    rho: float
    implied_volatility: float
    open_interest: int
    volume: int
    intrinsic_value: float
    time_value: float

@dataclass
class MultiTimeframeAnalysis:
    """Analysis across multiple timeframes"""
    symbol: str
    timestamp: str
    timeframe_data: Dict[str, TimeframeData]
    timeframe_indicators: Dict[str, TechnicalIndicators]
    trend_alignment: Dict[str, str]
    support_resistance: Dict[str, List[float]]

@dataclass
class UserAlert:
    """User-defined custom alert"""
    id: str
    symbol: str
    alert_type: AlertType
    condition: AlertCondition
    value: Any
    message: str
    is_active: bool = True
    triggered_count: int = 0
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    last_triggered: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

class OptionsCalculator:
    """Calculate options Greeks and analyze options strategies"""
    
    @staticmethod
    def calculate_greeks(S: float, K: float, T: float, r: float, 
                        sigma: float, option_type: str = 'call') -> Dict[str, float]:
        """Calculate Black-Scholes Greeks"""
        from scipy.stats import norm
        
        if T <= 0 or sigma <= 0:
            return {'delta': 0.0, 'gamma': 0.0, 'theta': 0.0, 'vega': 0.0, 'rho': 0.0}
        
        d1 = (np.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
        d2 = d1 - sigma * np.sqrt(T)
        
        if option_type.lower() == 'call':
            delta = norm.cdf(d1)
            theta = ((-S * norm.pdf(d1) * sigma) / (2 * np.sqrt(T)) - 
                    r * K * np.exp(-r * T) * norm.cdf(d2)) / 365
            rho = K * T * np.exp(-r * T) * norm.cdf(d2) / 100
        else:
            delta = norm.cdf(d1) - 1
            theta = ((-S * norm.pdf(d1) * sigma) / (2 * np.sqrt(T)) + 
                    r * K * np.exp(-r * T) * norm.cdf(-d2)) / 365
            rho = -K * T * np.exp(-r * T) * norm.cdf(-d2) / 100
        
        gamma = norm.pdf(d1) / (S * sigma * np.sqrt(T))
        vega = S * norm.pdf(d1) * np.sqrt(T) / 100
        
        return {
            'delta': round(delta, 4),
            'gamma': round(gamma, 4),
            'theta': round(theta, 4),
            'vega': round(vega, 4),
            'rho': round(rho, 4)
        }
    
    @staticmethod
    def calculate_implied_volatility(option_price: float, S: float, K: float, 
                                    T: float, r: float, option_type: str = 'call') -> float:
        """Calculate implied volatility"""
        from scipy.optimize import brentq
        from scipy.stats import norm
        
        def bs_price(sigma):
            d1 = (np.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
            d2 = d1 - sigma * np.sqrt(T)
            
            if option_type.lower() == 'call':
                return S * norm.cdf(d1) - K * np.exp(-r * T) * norm.cdf(d2)
            else:
                return K * np.exp(-r * T) * norm.cdf(-d2) - S * norm.cdf(-d1)
        
        try:
            iv = brentq(lambda sigma: bs_price(sigma) - option_price, 0.01, 5.0)
            return round(iv, 4)
        except:
            return 0.0
    
    def analyze_options_chain(self, symbol: str, options_data: List[Dict]) -> Dict:
        """Analyze entire options chain"""
        analysis = {
            'max_pain': 0.0,
            'put_call_ratio': 0.0,
            'iv_rank': 0.0,
            'skew': {},
            'high_volume_strikes': [],
            'high_oi_strikes': []
        }
        
        if not options_data:
            return analysis
        
        total_call_oi = sum(d.get('openInterest', 0) for d in options_data if d.get('type') == 'call')
        total_put_oi = sum(d.get('openInterest', 0) for d in options_data if d.get('type') == 'put')
        
        if total_call_oi > 0:
            analysis['put_call_ratio'] = round(total_put_oi / total_call_oi, 2)
        
        sorted_by_volume = sorted(options_data, key=lambda x: x.get('volume', 0), reverse=True)
        analysis['high_volume_strikes'] = [
            {'strike': d.get('strike'), 'volume': d.get('volume'), 'type': d.get('type')}
            for d in sorted_by_volume[:5]
        ]
        
        sorted_by_oi = sorted(options_data, key=lambda x: x.get('openInterest', 0), reverse=True)
        analysis['high_oi_strikes'] = [
            {'strike': d.get('strike'), 'oi': d.get('openInterest'), 'type': d.get('type')}
            for d in sorted_by_oi[:5]
        ]
        
        return analysis

class DataFetcher:
    """Fetches data from multiple sources"""
    
    def __init__(self):
        self.session = None
        self.request_count = 0
        self.last_request_time = 0
        self.cache = {}  # NEW: Simple cache for market data
        self.cache_duration = 30  # Cache data for 30 seconds
        
    async def init_session(self):
        self.session = aiohttp.ClientSession()
    
    async def close_session(self):
        if self.session:
            await self.session.close()
    
    async def _rate_limit(self, wait_time: float = 0.5):
        """Optimized rate limiting - reduced from 1s to 0.5s for faster responses"""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        
        if time_since_last < wait_time:
            await asyncio.sleep(wait_time - time_since_last)
        
        self.last_request_time = time.time()
        self.request_count += 1
    
    def _get_from_cache(self, key: str) -> Optional[Any]:
        """Get data from cache if recent"""
        if key in self.cache:
            data, timestamp = self.cache[key]
            if time.time() - timestamp < self.cache_duration:
                return data
        return None
    
    def _set_cache(self, key: str, data: Any):
        """Store data in cache"""
        self.cache[key] = (data, time.time())
    
    async def fetch_crypto_price_coingecko(self, coin_id: str) -> MarketData:
        """Fetch real-time cryptocurrency price from CoinGecko API with caching"""
        cache_key = f"coingecko_{coin_id}"
        cached = self._get_from_cache(cache_key)
        if cached:
            return cached
        
        url = f"https://api.coingecko.com/api/v3/simple/price"
        params = {
            'ids': coin_id,
            'vs_currencies': 'usd',
            'include_24hr_vol': 'true',
            'include_24hr_change': 'true',
            'include_last_updated_at': 'true'
        }
        
        try:
            await self._rate_limit()
            
            async with self.session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=10)) as response:
                if response.status != 200:
                    print(f"⚠️  CoinGecko HTTP {response.status} for {coin_id}")
                    return None
                
                data = await response.json()
                
                if coin_id not in data:
                    print(f"⚠️  Coin '{coin_id}' not found in CoinGecko")
                    return None
                
                coin_data = data[coin_id]
                
                result = MarketData(
                    symbol=coin_id.upper(),
                    timestamp=datetime.now().isoformat(),
                    timeframe="realtime",
                    price=coin_data.get('usd', 0),
                    volume=coin_data.get('usd_24h_vol', 0),
                    bid=coin_data.get('usd', 0),
                    ask=coin_data.get('usd', 0),
                    high_24h=coin_data.get('usd', 0) * (1 + abs(coin_data.get('usd_24h_change', 0))/200),
                    low_24h=coin_data.get('usd', 0) * (1 - abs(coin_data.get('usd_24h_change', 0))/200),
                    change_percent=coin_data.get('usd_24h_change', 0)
                )
                
                self._set_cache(cache_key, result)
                return result
        except Exception as e:
            print(f"⚠️  Error fetching {coin_id} from CoinGecko: {e}")
            return None
    
    async def fetch_crypto_chart_coingecko(self, coin_id: str, days: int = 7) -> TimeframeData:
        """Fetch historical crypto price data from CoinGecko"""
        url = f"https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart"
        params = {
            'vs_currency': 'usd',
            'days': days
        }
        
        try:
            await self._rate_limit()
            
            async with self.session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=10)) as response:
                if response.status != 200:
                    print(f"⚠️  CoinGecko HTTP {response.status} for {coin_id} chart")
                    return None
                
                data = await response.json()
                
                prices_data = data.get('prices', [])
                volumes_data = data.get('total_volumes', [])
                
                if not prices_data:
                    return None
                
                timestamps = [datetime.fromtimestamp(p[0]/1000).isoformat() for p in prices_data]
                prices = [p[1] for p in prices_data]
                volumes = [v[1] for v in volumes_data] if volumes_data else [0] * len(prices)
                
                return TimeframeData(
                    timeframe=f"{days}d",
                    prices=prices,
                    volumes=volumes,
                    highs=prices,
                    lows=prices,
                    closes=prices,
                    timestamps=timestamps
                )
        except Exception as e:
            print(f"⚠️  Error fetching {coin_id} chart from CoinGecko: {e}")
            return None
    
    async def fetch_multi_timeframe_data(self, symbol: str, 
                                        timeframes: List[Timeframe]) -> Dict[str, TimeframeData]:
        """Fetch data for multiple timeframes"""
        timeframe_data = {}
        
        for tf in timeframes:
            try:
                data = await self.fetch_timeframe_data(symbol, tf.value)
                if data:
                    timeframe_data[tf.value] = data
            except Exception as e:
                print(f"Error fetching {tf.value} data: {e}")
        
        return timeframe_data
    
    async def fetch_timeframe_data(self, symbol: str, interval: str, max_retries: int = 3) -> TimeframeData:
        """Fetch data for a specific timeframe with retry logic and caching"""
        cache_key = f"timeframe_{symbol}_{interval}"
        cached = self._get_from_cache(cache_key)
        if cached:
            return cached
        
        period_map = {
            "1m": "1d", "5m": "5d", "15m": "5d", "30m": "5d",
            "1h": "1mo", "4h": "3mo", "1d": "2y", "1wk": "5y", "1mo": "10y"
        }
        period = period_map.get(interval, "1mo")
        
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
        params = {"interval": interval, "range": period}
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
        }
        
        for attempt in range(max_retries):
            try:
                await self._rate_limit()
                
                async with self.session.get(url, params=params, headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as response:
                    if response.status == 429:
                        wait_time = (attempt + 1) * 5
                        print(f"⚠️  Rate limited on {interval}. Waiting {wait_time}s... (attempt {attempt + 1}/{max_retries})")
                        await asyncio.sleep(wait_time)
                        continue
                    
                    if response.status != 200:
                        print(f"⚠️  HTTP {response.status} for {symbol} {interval}")
                        return None
                    
                    data = await response.json()
                    
                    if 'chart' not in data or 'result' not in data['chart']:
                        print(f"⚠️  Invalid response format for {symbol} {interval}")
                        return None
                    
                    result = data['chart']['result'][0]
                    timestamps = result.get('timestamp', [])
                    quote = result['indicators']['quote'][0]
                    
                    timeframe_data = TimeframeData(
                        timeframe=interval,
                        prices=quote.get('close', []),
                        volumes=quote.get('volume', []),
                        highs=quote.get('high', []),
                        lows=quote.get('low', []),
                        closes=quote.get('close', []),
                        timestamps=[datetime.fromtimestamp(ts).isoformat() for ts in timestamps]
                    )
                    
                    self._set_cache(cache_key, timeframe_data)
                    return timeframe_data
            except asyncio.TimeoutError:
                print(f"⚠️  Timeout fetching {symbol} {interval} (attempt {attempt + 1}/{max_retries})")
                if attempt < max_retries - 1:
                    await asyncio.sleep(2)
            except Exception as e:
                print(f"⚠️  Error fetching {symbol} {interval}: {e}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(2)
        
        return None
    
    async def fetch_market_data_yahoo(self, symbol: str, timeframe: str = "1m", max_retries: int = 3) -> MarketData:
        """Fetch real-time data with retry logic and caching"""
        cache_key = f"market_{symbol}"
        cached = self._get_from_cache(cache_key)
        if cached:
            return cached
        
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
        params = {"interval": timeframe, "range": "1d"}
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json',
            'Accept-Language': 'en-US,en;q=0.9',
        }
        
        for attempt in range(max_retries):
            try:
                await self._rate_limit()
                
                async with self.session.get(url, params=params, headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as response:
                    if response.status == 429:
                        wait_time = (attempt + 1) * 5
                        print(f"⚠️  Rate limited. Waiting {wait_time}s... (attempt {attempt + 1}/{max_retries})")
                        await asyncio.sleep(wait_time)
                        continue
                    
                    if response.status != 200:
                        print(f"⚠️  HTTP {response.status} for {symbol}")
                        return None
                    
                    data = await response.json()
                    result = data['chart']['result'][0]
                    meta = result['meta']
                    
                    market_data = MarketData(
                        symbol=symbol,
                        timestamp=datetime.now().isoformat(),
                        timeframe=timeframe,
                        price=meta['regularMarketPrice'],
                        volume=meta.get('regularMarketVolume', 0),
                        bid=meta.get('bid', 0),
                        ask=meta.get('ask', 0),
                        high_24h=meta.get('regularMarketDayHigh', 0),
                        low_24h=meta.get('regularMarketDayLow', 0),
                        change_percent=meta.get('regularMarketChangePercent', 0)
                    )
                    
                    self._set_cache(cache_key, market_data)
                    return market_data
            except asyncio.TimeoutError:
                print(f"⚠️  Timeout fetching {symbol} (attempt {attempt + 1}/{max_retries})")
                if attempt < max_retries - 1:
                    await asyncio.sleep(2)
            except Exception as e:
                print(f"⚠️  Error fetching {symbol}: {e}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(2)
        
        return None
    
    async def fetch_options_chain(self, symbol: str, expiration: Optional[str] = None) -> List[Dict]:
        """Fetch options chain - integrate with proper API in production"""
        return []
    
    async def fetch_news(self, symbol: str, keywords: Optional[List[str]] = None) -> List[Dict]:
        """Fetch news with keyword filtering"""
        news = [
            {
                "title": f"Market update for {symbol}",
                "description": "Latest market movements and analysis",
                "url": "https://example.com",
                "publishedAt": datetime.now().isoformat(),
                "source": "Financial News",
                "sentiment": "neutral"
            }
        ]
        
        if keywords:
            filtered_news = []
            for article in news:
                text = (article['title'] + ' ' + article['description']).lower()
                if any(keyword.lower() in text for keyword in keywords):
                    filtered_news.append(article)
            return filtered_news
        
        return news
    
    async def fetch_sentiment_data(self, symbol: str) -> Dict:
        """Fetch market sentiment"""
        return {
            "sentiment_score": 0.0,
            "mentions": 0,
            "trending": False,
            "fear_greed_index": 50
        }

class TechnicalAnalyzer:
    """Calculate technical indicators"""
    
    def calculate_rsi(self, prices: List[float], period: int = 14) -> float:
        """Calculate RSI"""
        clean_prices = [p for p in prices if p is not None]
        
        if len(clean_prices) < period + 1:
            return 50.0
        
        prices_array = np.array(clean_prices, dtype=float)
        deltas = np.diff(prices_array)
        gains = np.where(deltas > 0, deltas, 0)
        losses = np.where(deltas < 0, -deltas, 0)
        
        avg_gain = np.mean(gains[-period:])
        avg_loss = np.mean(losses[-period:])
        
        if avg_loss == 0:
            return 100.0
        
        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        return round(rsi, 2)
    
    def calculate_macd(self, prices: List[float]) -> Dict[str, float]:
        """Calculate MACD"""
        clean_prices = [p for p in prices if p is not None]
        
        if len(clean_prices) < 26:
            return {"macd": 0.0, "signal": 0.0, "histogram": 0.0}
        
        prices_array = np.array(clean_prices, dtype=float)
        ema_12 = self._ema(prices_array, 12)
        ema_26 = self._ema(prices_array, 26)
        
        macd_line = ema_12 - ema_26
        signal_line = self._ema(np.array([macd_line]), 9)
        histogram = macd_line - signal_line
        
        return {
            "macd": round(float(macd_line), 4),
            "signal": round(float(signal_line), 4),
            "histogram": round(float(histogram), 4)
        }
    
    def _ema(self, prices: np.ndarray, period: int) -> float:
        """Calculate EMA"""
        if len(prices) < period:
            return float(np.mean(prices))
        
        multiplier = 2 / (period + 1)
        ema = np.mean(prices[:period])
        
        for price in prices[period:]:
            ema = (price * multiplier) + (ema * (1 - multiplier))
        
        return ema
    
    def calculate_bollinger_bands(self, prices: List[float], period: int = 20, 
                                std_dev: int = 2) -> Dict[str, float]:
        """Calculate Bollinger Bands"""
        clean_prices = [p for p in prices if p is not None]
        
        if len(clean_prices) < period:
            avg = np.mean(clean_prices) if clean_prices else 0.0
            return {"upper": avg, "middle": avg, "lower": avg}
        
        recent_prices = clean_prices[-period:]
        middle = np.mean(recent_prices)
        std = np.std(recent_prices)
        
        return {
            "upper": round(middle + (std * std_dev), 2),
            "middle": round(middle, 2),
            "lower": round(middle - (std * std_dev), 2)
        }
    
    def calculate_atr(self, highs: List[float], lows: List[float], 
                    closes: List[float], period: int = 14) -> float:
        """Calculate ATR"""
        clean_data = [(h, l, c) for h, l, c in zip(highs, lows, closes) 
                    if h is not None and l is not None and c is not None]
        
        if len(clean_data) < period + 1:
            return 0.0
        
        clean_highs = [d[0] for d in clean_data]
        clean_lows = [d[1] for d in clean_data]
        clean_closes = [d[2] for d in clean_data]
        
        tr_list = []
        for i in range(1, len(clean_highs)):
            high_low = clean_highs[i] - clean_lows[i]
            high_close = abs(clean_highs[i] - clean_closes[i-1])
            low_close = abs(clean_lows[i] - clean_closes[i-1])
            tr = max(high_low, high_close, low_close)
            tr_list.append(tr)
        
        atr = np.mean(tr_list[-period:])
        return round(atr, 4)
    
    def calculate_indicators(self, timeframe_data: TimeframeData) -> TechnicalIndicators:
        """Calculate all indicators"""
        prices = timeframe_data.closes
        
        clean_prices = [p for p in prices if p is not None]
        
        sma_20 = round(np.mean(clean_prices[-20:]) if len(clean_prices) >= 20 else np.mean(clean_prices), 2) if clean_prices else 0.0
        sma_50 = round(np.mean(clean_prices[-50:]) if len(clean_prices) >= 50 else np.mean(clean_prices), 2) if clean_prices else 0.0
        ema_12 = round(self._ema(np.array(clean_prices, dtype=float), 12), 2) if clean_prices else 0.0
        
        return TechnicalIndicators(
            rsi=self.calculate_rsi(prices),
            macd=self.calculate_macd(prices),
            moving_averages={
                "sma_20": sma_20,
                "sma_50": sma_50,
                "ema_12": ema_12
            },
            bollinger_bands=self.calculate_bollinger_bands(prices),
            volume_profile="Normal",
            stochastic={"k": 50.0, "d": 50.0},
            atr=self.calculate_atr(timeframe_data.highs, timeframe_data.lows, timeframe_data.closes),
            adx=50.0
        )
    
    def analyze_trend_alignment(self, timeframe_indicators: Dict[str, TechnicalIndicators]) -> Dict[str, str]:
        """Determine trend across timeframes"""
        trends = {}
        
        for tf, indicators in timeframe_indicators.items():
            ma_short = indicators.moving_averages.get('ema_12', 0)
            ma_long = indicators.moving_averages.get('sma_50', 0)
            
            if ma_short > ma_long * 1.01:
                trend = "bullish"
            elif ma_short < ma_long * 0.99:
                trend = "bearish"
            else:
                trend = "neutral"
            
            trends[tf] = trend
        
        return trends

class AlertManager:
    """Manage custom alerts"""
    
    def __init__(self):
        self.alerts: Dict[str, UserAlert] = {}
        self.alert_history: List[Dict] = []
    
    def create_alert(self, symbol: str, alert_type: AlertType, condition: AlertCondition,
                    value: Any, message: str, metadata: Dict = None) -> UserAlert:
        """Create new alert"""
        alert_id = f"{symbol}_{alert_type.value}_{int(time.time())}"
        
        alert = UserAlert(
            id=alert_id,
            symbol=symbol,
            alert_type=alert_type,
            condition=condition,
            value=value,
            message=message,
            metadata=metadata or {}
        )
        
        self.alerts[alert_id] = alert
        return alert
    
    async def check_alerts(self, symbol: str, market_data: MarketData, 
                        indicators: TechnicalIndicators, news: List[Dict]) -> List[UserAlert]:
        """Check triggered alerts"""
        triggered = []
        
        for alert_id, alert in self.alerts.items():
            if not alert.is_active or alert.symbol != symbol:
                continue
            
            should_trigger = False
            
            if alert.alert_type == AlertType.PRICE:
                should_trigger = self._check_price_alert(alert, market_data.price)
            elif alert.alert_type == AlertType.INDICATOR:
                should_trigger = self._check_indicator_alert(alert, indicators)
            elif alert.alert_type == AlertType.NEWS:
                should_trigger = self._check_news_alert(alert, news)
            elif alert.alert_type == AlertType.VOLUME:
                should_trigger = self._check_volume_alert(alert, market_data.volume)
            elif alert.alert_type == AlertType.VOLATILITY:
                should_trigger = self._check_volatility_alert(alert, indicators.atr)
            
            if should_trigger:
                alert.triggered_count += 1
                alert.last_triggered = datetime.now().isoformat()
                triggered.append(alert)
                
                self.alert_history.append({
                    "alert_id": alert.id,
                    "symbol": alert.symbol,
                    "message": alert.message,
                    "timestamp": datetime.now().isoformat(),
                    "current_value": market_data.price
                })
        
        return triggered
    
    def _check_price_alert(self, alert: UserAlert, current_price: float) -> bool:
        """Check price alert"""
        target_price = float(alert.value)
        
        if alert.condition == AlertCondition.ABOVE:
            return current_price > target_price
        elif alert.condition == AlertCondition.BELOW:
            return current_price < target_price
        elif alert.condition == AlertCondition.EQUALS:
            return abs(current_price - target_price) < (target_price * 0.001)
        
        return False
    
    def _check_indicator_alert(self, alert: UserAlert, indicators: TechnicalIndicators) -> bool:
        """Check indicator alert"""
        indicator_name = alert.metadata.get('indicator', 'rsi')
        target_value = float(alert.value)
        
        if indicator_name == 'rsi':
            current_value = indicators.rsi
        else:
            return False
        
        if alert.condition == AlertCondition.ABOVE:
            return current_value > target_value
        elif alert.condition == AlertCondition.BELOW:
            return current_value < target_value
        
        return False
    
    def _check_news_alert(self, alert: UserAlert, news: List[Dict]) -> bool:
        """Check news alert"""
        keywords = alert.metadata.get('keywords', [])
        
        for article in news:
            text = (article['title'] + ' ' + article['description']).lower()
            if any(keyword.lower() in text for keyword in keywords):
                return True
        
        return False
    
    def _check_volume_alert(self, alert: UserAlert, current_volume: float) -> bool:
        """Check volume alert"""
        target_volume = float(alert.value)
        return current_volume > target_volume if alert.condition == AlertCondition.ABOVE else False
    
    def _check_volatility_alert(self, alert: UserAlert, atr: float) -> bool:
        """Check volatility alert"""
        target_atr = float(alert.value)
        return atr > target_atr if alert.condition == AlertCondition.ABOVE else False
    
    def get_active_alerts(self, symbol: Optional[str] = None) -> List[UserAlert]:
        """Get active alerts"""
        alerts = [a for a in self.alerts.values() if a.is_active]
        if symbol:
            alerts = [a for a in alerts if a.symbol == symbol]
        return alerts
    
    def deactivate_alert(self, alert_id: str):
        """Deactivate alert"""
        if alert_id in self.alerts:
            self.alerts[alert_id].is_active = False
    
    def delete_alert(self, alert_id: str):
        """Delete alert"""
        if alert_id in self.alerts:
            del self.alerts[alert_id]

class BybitWebSocket:
    """Handle real-time Bybit data via WebSocket"""
    def __init__(self):
        self.url = "wss://stream.bybit.com/v5/public/linear"
        self.ws = None
        self.running = False
        self.data = {}
        self.subs = set()
    
    async def connect(self):
        if not HAS_WEBSOCKETS: return
        try:
            self.ws = await websockets.connect(self.url)
            self.running = True
            asyncio.create_task(self._listen())
            asyncio.create_task(self._heartbeat())
            print("✅ Bybit WebSocket connected")
        except Exception as e:
            print(f"❌ Bybit WS connection failed: {e}")

    async def disconnect(self):
        self.running = False
        if self.ws:
            await self.ws.close()

    async def _heartbeat(self):
        while self.running:
            await asyncio.sleep(20)
            if self.ws:
                try:
                    await self.ws.send(json.dumps({"op": "ping"}))
                except:
                    break

    async def subscribe(self, symbol: str):
        if not self.ws or not self.running: return
        symbol = symbol.upper()
        if "USDT" not in symbol and "PERP" not in symbol:
            symbol += "USDT"
        
        topics = [
            f"tickers.{symbol}",
            f"orderbook.50.{symbol}",
            f"kline.1.{symbol}",
            f"publicTrade.{symbol}"
        ]
        
        new_topics = [t for t in topics if t not in self.subs]
        if new_topics:
            req = {"op": "subscribe", "args": new_topics}
            try:
                await self.ws.send(json.dumps(req))
                self.subs.update(new_topics)
            except Exception as e:
                print(f"Subscribe error: {e}")

    async def _listen(self):
        while self.running:
            try:
                msg = await self.ws.recv()
                data = json.loads(msg)
                
                if "topic" in data:
                    topic = data["topic"]
                    parts = topic.split(".")
                    symbol = parts[-1]
                    data_type = parts[0]
                    
                    if symbol not in self.data:
                        self.data[symbol] = {}
                    
                    if data_type == "orderbook":
                        if data['type'] == 'snapshot':
                            self.data[symbol]['orderbook'] = data['data']
                        elif data['type'] == 'delta':
                            self.data[symbol]['orderbook_update'] = data['data']
                    
                    elif data_type == "tickers":
                        self.data[symbol]['ticker'] = data['data']
                        
                    elif data_type == "kline":
                        self.data[symbol]['kline'] = data['data']
                        
                    elif data_type == "publicTrade":
                        self.data[symbol]['trade'] = data['data']
                        
            except Exception as e:
                if self.running:
                    await asyncio.sleep(1)

    def get_data(self, symbol: str) -> Dict:
        s = symbol.upper()
        if "USDT" not in s and "PERP" not in s:
            s += "USDT"
        return self.data.get(s, {})

# Fallback Strategy class if backtesting module not available
if not BACKTESTING_AVAILABLE:
    class Strategy:
        """Fallback Strategy base class for when cryptobacktest is not available"""
        def __init__(self, name: str):
            self.name = name
        def generate_signals(self, data: pd.DataFrame) -> pd.DataFrame:
            return data

class AIConfigurableStrategy(Strategy):
    """
    A concrete Strategy implementation that can be configured via JSON parameters
    Allows the AI to create strategies on the fly without writing Python code.
    """
    def __init__(self, name: str, logic_type: str, params: Dict):
        super().__init__(name)
        self.logic_type = logic_type
        self.params = params

    def generate_signals(self, data: pd.DataFrame) -> pd.DataFrame:
        df = data.copy()
        df['signal'] = 0
        
        # Ensure we have numeric data
        for col in ['close', 'high', 'low', 'open', 'volume']:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')

        if self.logic_type == 'sma_crossover':
            fast = int(self.params.get('fast', 10))
            slow = int(self.params.get('slow', 20))
            df['fast_ma'] = df['close'].rolling(window=fast).mean()
            df['slow_ma'] = df['close'].rolling(window=slow).mean()
            
            # Buy when fast crosses above slow
            df.loc[(df['fast_ma'] > df['slow_ma']) & (df['fast_ma'].shift(1) <= df['slow_ma'].shift(1)), 'signal'] = 1
            # Sell when fast crosses below slow
            df.loc[(df['fast_ma'] < df['slow_ma']) & (df['fast_ma'].shift(1) >= df['slow_ma'].shift(1)), 'signal'] = -1
            
        elif self.logic_type == 'rsi':
            period = int(self.params.get('period', 14))
            lower = float(self.params.get('lower', 30))
            upper = float(self.params.get('upper', 70))
            
            # Calculate RSI
            delta = df['close'].diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
            rs = gain / loss
            df['rsi'] = 100 - (100 / (1 + rs))
            
            df.loc[df['rsi'] < lower, 'signal'] = 1
            df.loc[df['rsi'] > upper, 'signal'] = -1
            
        return df

class OpenCodeAnalyzer:
    """AI analysis with chat via OpenRouter - OPTIMIZED with Idefics2 + Gemma-3-1B integration"""
    
    def __init__(self, api_key: str = None, model: str = "google/gemma-3-1b", api_url: str = None, vision_model: str = "HuggingFaceM4/idefics2-8b"):
        self.model = model or os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
        self.client = GeminiClient(api_key=os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"), model=self.model)
        self.chat_histories: Dict[str, List[Dict]] = {}
        self.max_history_length = 3
        self.context_window_limit = 4000
        self.vision_model = os.getenv("GEMINI_VISION_MODEL", self.model)
        self.vision_client = None
        print(f"Gemini AI brain activated: {self.model}")
        return
        # Load from .env if not provided
        if api_url is None:
            api_url = os.getenv("LM_STUDIO_API_URL", "http://localhost:1234/v1")
        if api_key is None:
            api_key = os.getenv("LM_STUDIO_API_KEY", "lm-studio")
        if model is None:
            model = os.getenv("LM_STUDIO_CHAT_MODEL", "google/gemma-3-1b")
        if vision_model is None:
            vision_model = os.getenv("LM_STUDIO_VISION_MODEL", "HuggingFaceM4/idefics2-8b")
        
        self.api_key = api_key
        self.api_url = api_url
        self.model = model
        self.vision_model = vision_model
        
        print(f"🔌 Connecting to AI at {api_url}")
        print(f"🤖 Chat Model: {model}")
        print(f"👁️  Vision Model: {vision_model}")
        
        self.client = AsyncOpenAI(
            base_url=api_url,
            api_key=api_key,
        )
        self.chat_histories: Dict[str, List[Dict]] = {}
        self.max_history_length = 3  # REDUCED from 10 to 3 for 4,000 token context window
        self.context_window_limit = 4000  # NEW: Total context window limit (reduced from 16,000)
        
        # Initialize vision client for Idefics2
        self.vision_client = None
        if VISUAL_ENABLED:
            try:
                self.vision_client = self.eye_analyzer  # Use TradingAssistant's analyzer
                print("✅ Vision client linked to EyeAnalyzer")
            except Exception as e:
                print(f"⚠️ Vision client initialization failed: {e}")
    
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
   
   *Use these commands to interact with TradingView or other applications. You can move the cursor to specific coordinates and perform clicks to draw, select tools, or navigate.*
2. **Browser Control** (TradingView Automation):
   - Open Symbol: `BROWSER_REQUEST: {"action": "open_symbol", "symbol": "BTCUSDT"}`
   - Change Timeframe: `BROWSER_REQUEST: {"action": "change_timeframe", "timeframe": "4h"}`
   - Add Indicator: `BROWSER_REQUEST: {"action": "add_indicator", "indicator_name": "RSI"}`
   - Change Chart Type: `BROWSER_REQUEST: {"action": "change_chart_type", "chart_type": "heikin_ashi"}`
   - Zoom: `BROWSER_REQUEST: {"action": "zoom", "direction": "in", "times": 3}`
   - Undo: `BROWSER_REQUEST: {"action": "undo"}`
   - Clear Drawings: `BROWSER_REQUEST: {"action": "clear_all_drawings"}`
   - Screenshot: `BROWSER_REQUEST: {"action": "take_screenshot"}`
   - Navigate URL: `BROWSER_REQUEST: {"action": "navigate_to_url", "url": "https://google.com"}`

3. **Market Alerts**:
   - Set Alert: `ALERT_REQUEST: {"symbol": "BTCUSDT", "type": "PRICE", "condition": "ABOVE", "value": 65000, "message": "Target hit"}`

4. **Backtesting**:
   - Run Backtest: `BACKTEST_REQUEST: {"symbol": "ETHUSDT", "strategy": "sma_crossover", "timeframe": "4h", "days": 30, "params": {"fast": 12, "slow": 26}}`

5. **Web Search**:
   - Search News: `SEARCH_REQUEST: {"query": "Fed rate decision", "type": "news", "time": "day"}`

6. **Trading Automation (Bybit & MT5)**:
   - Execute Strategy: `STRATEGY_REQUEST: [Strategy Description]`
   - Example: `STRATEGY_REQUEST: Long BTCUSDT on Bybit when RSI < 30`
   - Example: `STRATEGY_REQUEST: Buy EURUSD on MT5 if price crosses above MA50`
   - This will parse your logic and launch an automated trading bot using trade.py.

IMPORTANT:
- Place all command requests (CURSOR, ALERT, etc.) at the VERY END of your response.
- These commands are hidden from the user, so do not reference them explicitly in your text.
- These commands are processed automatically. Do not mention the JSON format to the user.
- You can output multiple commands in sequence."""

        if user_id not in self.chat_histories:
            self.chat_histories[user_id] = [{"role": "system", "content": system_context}]
        
        history = self.chat_histories[user_id]
        
        # NEW: Limit history to save tokens
        if len(history) > self.max_history_length + 1:
            history = [history[0]] + history[-self.max_history_length:]
            self.chat_histories[user_id] = history
        
        # Build context string only if provided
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
            response_text = await self.client.agenerate_from_messages(history, temperature=0.7)
            
            history.append({"role": "assistant", "content": response_text})
            
            return response_text
        except Exception as e:
            print(f"❌ AI Error: {str(e)}")
            if "Connection error" in str(e) or "Connection refused" in str(e):
                return f"❌ Connection Error: Could not reach AI server at {self.api_url}. Is it running?"
            return f"Error communicating with AI model: {str(e)}"
    
    def parse_alert_from_response(self, response: str) -> Optional[Dict]:
        """Parse alert from AI response"""
        match = re.search(r'ALERT_REQUEST:\s*(\{[^}]+\})', response, re.DOTALL)
        
        if match:
            try:
                alert_data = json.loads(match.group(1))
                return alert_data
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
    
    def parse_browser_from_response(self, response: str) -> List[Dict]:
        """Parse browser bot requests from AI response"""
        matches = re.findall(r'BROWSER_REQUEST:\s*(\{[^}]+\})', response, re.DOTALL)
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
        """Remove command tags from response to show clean message to user"""
        tags = ["CURSOR_REQUEST:", "ALERT_REQUEST:", "BACKTEST_REQUEST:", "SEARCH_REQUEST:", "STRATEGY_REQUEST:"]
        tags = ["CURSOR_REQUEST:", "BROWSER_REQUEST:", "ALERT_REQUEST:", "BACKTEST_REQUEST:", "SEARCH_REQUEST:", "STRATEGY_REQUEST:"]
        min_index = len(response)
        found = False
        for tag in tags:
            idx = response.find(tag)
            if idx != -1 and idx < min_index:
                min_index = idx
                found = True
        return response[:min_index].strip() if found else response

    async def analyze_raw_data_for_signal(self, symbol: str, data: Dict, strategy_description: str) -> Dict:
        """Analyze raw market data for trading signals based on a given strategy."""
        # Format data for prompt (last 10 candles)
        closes = data.get('close', [])[-10:]
        volumes = data.get('volume', [])[-10:]
        
        prompt = f"""Analyze this market data for {symbol} based on the following strategy:

STRATEGY: "{strategy_description}"

MARKET DATA:
Last 10 closes: {closes}
Last 10 volumes: {volumes}

Based on the strategy, determine if a trade signal is present right now.
Return JSON format: {{"signal": "BUY", "reasons": ["reason"]}} or {{"signal": "SELL", "reasons": ["reason"]}} or {{"signal": "NEUTRAL", "reasons": ["reason"]}}"""
        
        try:
            response = await self._generate_content(prompt)
            # Attempt to parse JSON from response
            match = re.search(r'(\{.*\})', response, re.DOTALL)
            if match:
                return json.loads(match.group(1))
            return {"signal": "NEUTRAL", "reasons": ["Could not parse AI response"]}
        except Exception as e:
            return {"signal": "NEUTRAL", "reasons": [f"AI Error: {str(e)}"]}

    async def _generate_content(self, prompt: str) -> str:
        try:
            return await self.client.agenerate(prompt, temperature=0.7)
        except Exception as e:
            raise e

    async def analyze_multi_timeframe(self, symbol: str, mtf_analysis: MultiTimeframeAnalysis,
                                    trade_intent: Dict) -> Dict:
        """Analyze across timeframes"""
        prompt = f"""Analyze this {trade_intent['type']} trade for {symbol} across multiple timeframes:

TRADE: {trade_intent['type']} {trade_intent['quantity']} shares

TIMEFRAME ANALYSIS:
"""
        
        for tf, indicators in mtf_analysis.timeframe_indicators.items():
            trend = mtf_analysis.trend_alignment.get(tf, 'neutral')
            prompt += f"""
{tf} ({trend}): RSI={indicators.rsi}, MACD={indicators.macd['macd']:.4f}, ATR={indicators.atr}
"""
        
        prompt += """
Provide:
1. TIMEFRAME ALIGNMENT - Are trends aligned?
2. OPTIMAL ENTRY - Best timeframe for entry?
3. RISK ASSESSMENT - Risk from timeframe analysis
4. WARNINGS - Conflicting signals?
5. RECOMMENDATION - Execute trade? At which timeframe?"""
        
        try:
            response_text = await self._generate_content(prompt)
            return {
                "timestamp": datetime.now().isoformat(),
                "analysis": response_text,
                "timeframes_analyzed": list(mtf_analysis.timeframe_indicators.keys())
            }
        except Exception as e:
            return {"error": str(e)}
    
    async def analyze_options_trade(self, symbol: str, options_data: OptionsData,
                                chain_analysis: Dict, trade_intent: Dict) -> Dict:
        """Analyze options trade"""
        prompt = f"""Analyze this options trade:

UNDERLYING: {symbol} @ ${options_data.underlying_price}
OPTION: {options_data.option_type.upper()} ${options_data.strike} exp {options_data.expiration}

PRICING:
Bid: ${options_data.bid}, Ask: ${options_data.ask}, Last: ${options_data.last}

GREEKS:
Delta: {options_data.delta}, Gamma: {options_data.gamma}
Theta: {options_data.theta}, Vega: {options_data.vega}
Implied Volatility: {options_data.implied_volatility*100}%

CHAIN ANALYSIS:
Put/Call Ratio: {chain_analysis.get('put_call_ratio', 0)}
High Volume Strikes: {chain_analysis.get('high_volume_strikes', [])}

TRADE INTENT: {trade_intent['type']} {trade_intent['quantity']} contracts

Provide:
1. GREEKS ANALYSIS - What do Greeks tell us?
2. IV ANALYSIS - Is IV high/low historically?
3. RISK ASSESSMENT - Maximum risk and profit potential
4. PROBABILITY - Probability of profit based on delta
5. WARNINGS - Red flags in this trade
6. RECOMMENDATION - Should trader proceed?"""
        
        try:
            response_text = await self._generate_content(prompt)
            return {
                "timestamp": datetime.now().isoformat(),
                "analysis": response_text,
                "options_analyzed": {
                    "strike": options_data.strike,
                    "type": options_data.option_type,
                    "iv": options_data.implied_volatility
                }
            }
        except Exception as e:
            return {"error": str(e)}
    
    async def analyze_trade(self, market_data: MarketData, indicators: TechnicalIndicators,
                        news: List[Dict], sentiment: Dict, trade_intent: Dict) -> Dict:
        """Standard trade analysis using Gemma-3-1B for chat logic"""
        prompt = f"""Analyze this trade:

SYMBOL: {market_data.symbol}
PRICE: ${market_data.price} ({market_data.change_percent:+.2f}%)
VOLUME: {market_data.volume}

INDICATORS:
RSI: {indicators.rsi}
MACD: {indicators.macd}
Bollinger: {indicators.bollinger_bands}
ATR: {indicators.atr}

SENTIMENT: {sentiment.get('sentiment_score', 0)}
NEWS: {len(news)} articles

TRADE: {trade_intent['type']} {trade_intent['quantity']} @ {trade_intent.get('price', 'market')}

Provide:
1. RISK LEVEL (Low/Medium/High/Critical)
2. KEY WARNINGS
3. TECHNICAL SIGNALS
4. SENTIMENT IMPACT
5. NEWS IMPACT
6. RECOMMENDATIONS
7. STOP-LOSS & TAKE-PROFIT"""
        
        try:
            response_text = await self._generate_content(prompt)
            return {
                "timestamp": datetime.now().isoformat(),
                "analysis": response_text,
                "raw_data": {
                    "market_data": asdict(market_data),
                    "indicators": asdict(indicators)
                }
            }
        except Exception as e:
            return {"error": str(e)}

    async def analyze_screen_with_idefics2(self, prompt: str, detail: str = "high") -> Dict:
        """Analyze current screen using Idefics2 vision model"""
        if not self.vision_client:
            return {"error": "Vision client not initialized"}
        
        try:
            result = await self.vision_client.analyze_image("screenshot", prompt, detail=detail, use_vision_model=True)
            return result
        except Exception as e:
            return {"error": f"Vision analysis failed: {str(e)}"}

    async def analyze_image_with_idefics2(self, image_source, prompt: str, detail: str = "high") -> Dict:
        """Analyze any image using Idefics2 vision model"""
        if not self.vision_client:
            return {"error": "Vision client not initialized"}
        
        try:
            result = await self.vision_client.analyze_image(image_source, prompt, detail=detail, use_vision_model=True)
            return result
        except Exception as e:
            return {"error": f"Vision analysis failed: {str(e)}"}

    async def analyze_trading_chart_with_idefics2(self, image_source) -> Dict:
        """Analyze trading chart using Idefics2 for superior vision analysis"""
        if not self.vision_client:
            return {"error": "Vision client not initialized"}
        
        prompt = """Analyze this trading chart with Idefics2 vision capabilities:

**IDENTIFICATION**
- Asset/Symbol
- Timeframe
- Chart type

**TREND ANALYSIS**
- Primary trend (up/down/sideways)
- Trend strength
- Recent price action

**KEY LEVELS**
- Support levels (with prices)
- Resistance levels (with prices)

**INDICATORS**
- Visible indicators and their readings
- Signal interpretation

**PATTERNS**
- Chart patterns (triangles, H&S, flags, etc.)
- Pattern stage and implications

**VOLUME**
- Volume trend and significance

**TRADE SETUP**
- Entry points
- Stop loss levels
- Take profit targets
- Risk/Reward

**SENTIMENT**: Bullish/Bearish/Neutral with confidence %

Be specific with prices. Use Idefics2's superior vision analysis for detailed chart interpretation."""
        
        try:
            result = await self.vision_client.analyze_image(image_source, prompt, detail="high", use_vision_model=True)
            return result
        except Exception as e:
            return {"error": f"Chart analysis failed: {str(e)}"}

class TradingAssistant:
    """Main orchestrator - OPTIMIZED"""
    
    def __init__(self, openrouter_api_key: str, bybit_api_key: str = None, bybit_api_secret: str = None, 
                mt5_account: int = None, mt5_password: str = None, mt5_server: str = None):
        self.data_fetcher = DataFetcher()
        self.technical_analyzer = TechnicalAnalyzer()
        self.options_calculator = OptionsCalculator()
        self.alert_manager = AlertManager()
        # Initialize AI - try OpenCode first, fallback to OpenRouter
        try:
            print("\n🧠 Initializing Local AI (LM Studio)...")
            self.ai = OpenCodeAnalyzer(
                api_key=openrouter_api_key or os.getenv("LM_STUDIO_API_KEY"),
                api_url=os.getenv("LM_STUDIO_API_URL"),
                model=os.getenv("LM_STUDIO_CHAT_MODEL", "google/gemma-3-1b")
            )
            print("✅ Local AI brain activated!")
        except Exception as e:
            print(f"⚠️  OpenCode AI unavailable: {e}")
            print("Falling back to OpenRouter...")
            self.ai = OpenCodeAnalyzer(api_key=openrouter_api_key, 
                                      api_url="https://openrouter.ai/api/v1",
                                      model="opencode/trinity-large-preview")
            print("⚠️  Using OpenRouter as fallback")
        self.bybit_ws = BybitWebSocket()
        self.pending_strategies = {}
        self.active_bots = {}
        self.monitoring_active = False
        self.vision = None
        if VISUAL_ENABLED:
            print("Initializing Vision Model...")
            # Use local LM Studio server for vision analysis with Idefics2
            vision_api_url = os.getenv("LM_STUDIO_API_URL", "http://localhost:1234/v1")
            vision_api_key = os.getenv("LM_STUDIO_API_KEY", "lm-studio")
            vision_model = os.getenv("LM_STUDIO_VISION_MODEL", "HuggingFaceM4/idefics2-8b")
            chat_model = os.getenv("LM_STUDIO_CHAT_MODEL", "google/gemma-3-1b")
            
            self.eye_analyzer = EyeAnalyzer()
            print(f"✅ EyeAnalyzer ready for screenshare integration")
        else:
            print("⚠️ Vision capabilities disabled.")
            
        self.cursor = None
        self.browser = None
        self.cursor_thread = None
        self.cursor_ready = threading.Event()

        self.bybit_trader: Optional[BybitTrader] = None
        self.mt5_trader: Optional[MT5Trader] = None
        self.bybit_api_key = bybit_api_key
        self.bybit_api_secret = bybit_api_secret
        self.mt5_account = mt5_account
        self.mt5_password = mt5_password
        self.mt5_server = mt5_server
        self.strategy_sessions = {} # Track active strategy building sessions per user
        self.screen_server: Optional[ScreenShareServer] = None
        self.screen_server_url: Optional[str] = None
    
    async def start(self):
        """Initialize system"""
        await self.data_fetcher.init_session()
        if self.vision:
            await self.vision.init_session()
        await self.bybit_ws.connect()

        if self.bybit_api_key and self.bybit_api_secret:
            try:
                self.bybit_trader = BybitTrader(api_key=self.bybit_api_key, api_secret=self.bybit_api_secret, demo_mode=True)
                balance = self.bybit_trader.get_balance()
                if 'error' not in balance and balance.get('retCode') == 0:
                    print("✅ BybitTrader connected.")
                else:
                    print(f"⚠️ BybitTrader connection failed: {balance.get('retMsg', 'Unknown error')}")
                    self.bybit_trader = None
            except Exception as e:
                print(f"❌ Failed to initialize BybitTrader: {e}")

        if self.mt5_account and self.mt5_password and self.mt5_server:
            print("Initializing MT5Trader...")
            try:
                self.mt5_trader = MT5Trader()
                if self.mt5_trader.connect(self.mt5_account, self.mt5_password, self.mt5_server):
                    print("✅ MT5Trader connected.")
                else:
                    print("⚠️ MT5Trader connection failed.")
                    self.mt5_trader = None
            except Exception as e:
                print(f"❌ Failed to initialize MT5Trader: {e}")

        # Screen Sharing is now on-demand only - use /screenshare/start endpoint
        # Commented out auto-start: screenshare.py only starts when explicitly called
        # if SCREENSHARE_ENABLED:
        #     print("🖥️  Starting Screen Share Server for AI Vision...")
        #     await self.start_screen_sharing(host='0.0.0.0', port=5000)

        print("✅ Trading Assistant initialized")
    
    async def start_screen_sharing(self, host='0.0.0.0', port=5000, frame_rate=10, quality=75) -> str:
        """Start screen sharing server"""
        if not SCREENSHARE_ENABLED:
            return "❌ Screen sharing is not available (screenshare.py not found)."
        
        if self.screen_server and self.screen_server.is_running:
            return f"📺 Screen sharing already running at {self.screen_server.get_server_url()}"
        
        try:
            self.screen_server = ScreenShareServer(host=host, port=port, frame_rate=frame_rate, quality=quality)
            self.screen_server.start()
            self.screen_server_url = self.screen_server.get_server_url()
            
            msg = f"""
📺 Screen Sharing Started Successfully!

🌐 Access URLs:
   • Live Stream: {self.screen_server_url}
   • Single Capture: {self.screen_server_url}/capture
   • Server Status: {self.screen_server_url}/status

💡 Tips:
   • Share the live stream URL with others on your network
   • Use /capture endpoint for single screenshots
   • Use /status endpoint to check server status
   • Frame rate: {frame_rate} FPS, Quality: {quality}%
"""
            print(msg)
            return msg
        except Exception as e:
            return f"❌ Failed to start screen sharing: {str(e)}"
    
    async def stop_screen_sharing(self) -> str:
        """Stop screen sharing server"""
        if not self.screen_server or not self.screen_server.is_running:
            return "📺 Screen sharing is not currently running."
        
        try:
            self.screen_server.stop()
            self.screen_server = None
            self.screen_server_url = None
            return "📺 Screen sharing server stopped successfully."
        except Exception as e:
            return f"❌ Failed to stop screen sharing: {str(e)}"
    
    def get_screen_server_status(self) -> Dict:
        """Get screen sharing server status"""
        if not self.screen_server:
            return {"status": "stopped", "message": "No screen server initialized"}
        
        return {
            "status": "running" if self.screen_server.is_running else "stopped",
            "url": self.screen_server_url,
            "host": self.screen_server.host,
            "port": self.screen_server.port,
            "frame_rate": self.screen_server.frame_rate,
            "quality": self.screen_server.quality
        }
    
    async def get_screenshot(self) -> Optional[Image.Image]:
        """Get a single screenshot for AI analysis"""
        if not self.screen_server or not self.screen_server.is_running:
            return None
        
        return self.screen_server.get_screenshot()
    
    async def get_screenshot_bytes(self) -> Optional[bytes]:
        """Get a single screenshot as bytes for AI analysis"""
        if not self.screen_server or not self.screen_server.is_running:
            return None
        
        return self.screen_server.get_screenshot_bytes()
    
    def start_cursor(self):
        """Initialize the virtual cursor in a separate thread"""
        if not CURSOR_ENABLED or not UniversalBot: return
        if self.cursor: return

        def worker():
            self.cursor = UniversalBot()
            self.cursor_ready.set()
            # UniversalBot handles its own event loop

        self.cursor_thread = threading.Thread(target=worker, daemon=True)
        self.cursor_thread.start()
        self.cursor_ready.wait()
        print("✅ Universal Bot initialized")

    async def get_signal_from_data(self, symbol: str, data: Dict, strategy_description: str) -> Dict:
        """Bridge to AI analysis with thread safety"""
        try:
            # Try using the existing AI client
            return await self.ai.analyze_raw_data_for_signal(symbol, data, strategy_description)
        except (RuntimeError, ValueError) as e:
            # If called from a different thread/loop (like trade.py), create a temp client
            if "loop" in str(e) or "attached to a different loop" in str(e):
                print(f"🔄 Creating temporary AI client for {symbol} analysis thread...")
                temp_ai = OpenCodeAnalyzer(self.ai.api_key, self.ai.model)
                result = await temp_ai.analyze_raw_data_for_signal(symbol, data, strategy_description)
                await temp_ai.client.close()
                return result
            raise e

    def handle_cursor_command(self, command: Dict):
        """Execute cursor command safely"""
        if not self.cursor: self.start_cursor()
        
        action = command.get('action')
        if action == 'move':
            x, y = command.get('x', 0), command.get('y', 0)
            self.cursor.root.after(0, lambda: self.cursor.move_pointer(x, y))
        elif action == 'animate':
            anim_type = command.get('type', 'circle')
            self.cursor.root.after(0, lambda: self.cursor.start_animation(anim_type))
        elif action == 'stop':
            self.cursor.root.after(0, self.cursor.stop_animation)
        elif action == 'center':
            self.cursor.root.after(0, lambda: self.cursor.move_pointer(self.cursor.screen_width//2, self.cursor.screen_height//2))
        elif action == 'click':
            button = command.get('button', 'left')
            if button == 'left':
                self.cursor.root.after(0, self.cursor.perform_left_click)
            elif button == 'right':
                self.cursor.root.after(0, self.cursor.perform_right_click)
            elif button == 'double':
                self.cursor.root.after(0, self.cursor.perform_double_click)

    def handle_browser_command(self, command: Dict):
        """Execute browser bot command safely in a separate thread"""
        if not CURSOR_ENABLED: return
        
        def execute():
            if not self.browser:
                try:
                    print("🌐 Initializing TradingView Browser Bot...")
                    self.browser = TradingViewBot()
                    self.browser.open_tradingview()
                except Exception as e:
                    print(f"❌ Failed to start browser: {e}")
                    return

            action = command.get('action')
            params = {k: v for k, v in command.items() if k != 'action'}
            
            method = getattr(self.browser, action, None)
            if method:
                print(f"⚡ Executing browser action: {action}")
                try:
                    method(**params)
                except Exception as e:
                    print(f"❌ Browser action failed: {e}")
            else:
                print(f"⚠️ Unknown browser action: {action}")

        threading.Thread(target=execute, daemon=True).start()

    async def stop(self):
        """Cleanup"""
        self.monitoring_active = False
        await self.bybit_ws.disconnect()
        await self.data_fetcher.close_session()
        if self.vision:
            await self.vision.close_session()
        if self.mt5_trader and self.mt5_trader.connected:
            self.mt5_trader.disconnect()
        if self.cursor:
            try:
                self.cursor.root.after(0, self.cursor.root.quit)
            except:
                pass
        if self.browser:
            self.browser.close()
        
        # Stop screen sharing server if running
        if self.screen_server and self.screen_server.is_running:
            self.screen_server.stop()
            print("📺 Screen sharing server stopped")
        
        print("👋 Trading Assistant stopped")
    
    async def get_crypto_price(self, coin_id: str) -> Optional[MarketData]:
        """Get real-time crypto price from CoinGecko"""
        return await self.data_fetcher.fetch_crypto_price_coingecko(coin_id)
    
    async def get_bybit_live_data(self, symbol: str) -> Dict:
        """Get live data from Bybit WebSocket"""
        if not self.bybit_ws.running:
            await self.bybit_ws.connect()
        
        await self.bybit_ws.subscribe(symbol)
        return self.bybit_ws.get_data(symbol)

    async def run_backtest(self, request_data: Dict) -> str:
        """Run a backtest using the cryptobacktest engine"""
        if not BACKTESTING_AVAILABLE:
            return "❌ Backtesting engine is not available (cryptobacktest.py missing)."
            
        symbol = request_data.get('symbol', 'BTCUSDT').upper()
        strategy_type = request_data.get('strategy', 'sma_crossover')
        params = request_data.get('params', {})
        timeframe_str = request_data.get('timeframe', '1h')
        days = request_data.get('days', 30)
        
        try:
            # Create strategy instance
            strategy_name = f"{strategy_type.upper()} ({params})"
            strategy = AIConfigurableStrategy(strategy_name, strategy_type, params)
            
            # Fetch data
            print(f"🔄 Fetching backtest data for {symbol}...")
            fetcher = BacktestFetcher()
            
            # Calculate start time
            end_time = datetime.now()
            start_time = end_time - timedelta(days=days)
            
            data = await asyncio.to_thread(
                fetcher.get_klines, 
                symbol=symbol, 
                interval=timeframe_str, # Pass string, let fetcher handle enum conversion
                start_time=start_time,
                end_time=end_time
            )
            
            if data.empty:
                return f"❌ No data found for {symbol} on {timeframe_str} timeframe."
                
            data.set_index('timestamp', inplace=True)
            
            # Run backtest
            print(f"🏃 Running backtest: {strategy_name}")
            engine = BacktestEngine(initial_capital=10000)
            
            # Run in thread to avoid blocking
            results = await asyncio.to_thread(engine.run, data, strategy)
            metrics = results['metrics']
            
            # Format result string
            report = f"""
📊 BACKTEST RESULTS: {symbol} ({timeframe_str})
Strategy: {strategy_name}
Period: {days} days

💰 Final Equity: ${metrics['final_equity']:,.2f} (from $10,000)
📈 Total Return: {metrics['total_return']:.2f}%
🎯 Win Rate: {metrics['win_rate']:.2f}%
🔢 Total Trades: {metrics['total_trades']}
📉 Max Drawdown: {metrics['max_drawdown']:.2f}%
⚖️ Sharpe Ratio: {metrics['sharpe_ratio']:.2f}
"""
            return report
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            return f"❌ Backtest failed: {str(e)}"

    async def analyze_screen_with_idefics2(self, prompt: str, detail: str = "high") -> Dict:
        """Analyze current screen using Idefics2 vision model"""
        if not self.screen_server or not self.screen_server.is_running:
            return {"error": "Screen server not running"}
        
        try:
            # Get actual screenshot bytes
            screenshot_bytes = await self.get_screenshot_bytes()
            if not screenshot_bytes:
                return {"error": "Could not capture screenshot"}
            
            # Analyze with Idefics2
            result = await self.vision.analyze_image(screenshot_bytes, prompt, detail=detail, use_vision_model=True)
            return result
        except Exception as e:
            return {"error": f"Vision analysis failed: {str(e)}"}

    async def chat(self, user_id: str, message: str, symbol: Optional[str] = None, visual_analysis_report: Optional[str] = None) -> Dict:
        """OPTIMIZED chat with conditional context fetching and Idefics2 vision integration"""

        # 0. STRATEGY BUILDER INTERCEPTION
        if STRATEGY_BUILDER_AVAILABLE:
            # Check if user is already in a building session
            if user_id in self.strategy_sessions:
                engine = self.strategy_sessions[user_id]
                
                # Check for exit commands
                if message.lower() in ['quit', 'exit', 'cancel', 'stop']:
                    del self.strategy_sessions[user_id]
                    return {"response": "🛑 Strategy building session ended."}
                
                try:
                    # Run blocking request in thread to avoid freezing async loop
                    response_text = await asyncio.to_thread(engine._call_api, message)
                    
                    if "STRATEGY_COMPLETE" in response_text:
                        # Clean up response and extract data
                        clean_text = response_text.replace("STRATEGY_COMPLETE", "").strip()
                        strategy_data = engine._extract_strategy_json(response_text)
                        
                        if strategy_data:
                            # Generate Python Code
                            answers = StrategyAnswers(**strategy_data)
                            generator = StrategyCodeGenerator()
                            code, info = generator.generate_strategy_class(answers)
                            
                            del self.strategy_sessions[user_id]
                            
                            return {
                                "response": f"{clean_text}\n\n✅ **Strategy Generated Successfully!**\nI've written the Python code for your new strategy.",
                                "strategy_code": code,
                                "strategy_info": info
                            }
                    
                    return {"response": response_text}
                except Exception as e:
                    return {"response": f"⚠️ Error in strategy builder: {str(e)}"}

            # Trigger new session if requested
            if "build" in message.lower() and "strategy" in message.lower() and "execute" not in message.lower():
                api_key = os.getenv("ANTHROPIC_API_KEY")
                if not api_key:
                    return {"response": "⚠️ To build strategies, please set ANTHROPIC_API_KEY in your .env file."}
                
                try:
                    engine = StrategyConversationEngine(api_key=api_key)
                    self.strategy_sessions[user_id] = engine
                    opening = await asyncio.to_thread(engine._call_api, "Hi, help me build a trading strategy.")
                    return {"response": f"🏗️ **Strategy Builder Activated**\n\n{opening}"}
                except Exception as e:
                    print(f"Failed to start builder: {e}")
        
        # 1. Check for pending strategy confirmation FIRST (no API calls)
        if user_id in self.pending_strategies:
            msg_lower = message.lower()
            if msg_lower in ['yes', 'confirm', 'proceed', 'ok', 'go ahead', 'do it']:
                try:
                    from trade import ConversationalTradingBot
                    
                    strategy = self.pending_strategies.pop(user_id)
                    
                    bot = ConversationalTradingBot(
                        strategy=strategy,
                        api_key=self.bybit_api_key,
                        api_secret=self.bybit_api_secret,
                        assistant=self
                    )
                    
                    self.active_bots[user_id] = bot
                    
                    bot_thread = threading.Thread(target=bot.run)
                    bot_thread.daemon = True
                    bot_thread.start()
                    
                    return {"response": f"🚀 Trading bot started!\nStrategy: {strategy.name}\nMode: {strategy.trading_mode}\nSymbols: {', '.join(strategy.symbols)}"}
                    
                except Exception as e:
                    self.pending_strategies.pop(user_id, None)
                    return {"response": f"❌ Failed to start trading bot: {str(e)}"}
            
            elif msg_lower in ['no', 'cancel', 'stop', 'abort']:
                self.pending_strategies.pop(user_id)
                return {"response": "❌ Strategy execution cancelled."}
            
            else:
                return {"response": "⚠️ Please confirm the strategy. Type 'yes' to proceed or 'no' to cancel."}

        context = {}
        
        # 2. ONLY do vision analysis if explicitly requested - NOW USING IDEFICS2
        visual_keywords = ["see", "screen", "visual", "image", "screenshot", "desktop", "look at", "analyze screen", "what do you see"]
        should_analyze_screen = (visual_analysis_report or 
                                (VISUAL_ENABLED and self.vision and 
                                any(keyword in message.lower() for keyword in visual_keywords)))
        
        if should_analyze_screen and not visual_analysis_report:
            print("👁️ Analyzing screen with Idefics2...")
            try:
                # Use Idefics2 for superior vision analysis
                result = await self.analyze_screen_with_idefics2(message)
                
                if result.get("success"):
                    context['visual_analysis'] = result["analysis"]
                    print("✅ Idefics2 vision analysis completed successfully")
                else:
                    print(f"❌ Idefics2 vision analysis failed: {result.get('error', 'Unknown error')}")
                    
                    # Fallback to original vision analysis
                    print("🔄 Falling back to original vision analysis...")
                    if self.screen_server and self.screen_server.is_running:
                        screen_capture = await self.get_screenshot()
                        if screen_capture:
                            # Convert PIL Image to bytes for Idefics2
                            import io
                            buffer = io.BytesIO()
                            screen_capture.save(buffer, format='PNG')
                            image_bytes = buffer.getvalue()
                            
                            result = await self.vision.analyze_image(image_bytes, prompt, detail=detail, use_vision_model=True)
                            
                            if isinstance(result, dict) and result.get("success"):
                                context['visual_analysis'] = result["analysis"]
                            else:
                                print(f"❌ Fallback vision analysis failed: {result.get('error', 'Unknown error')}")
            except Exception as e:
                print(f"❌ Screen analysis failed: {e}")

        # 3. ONLY fetch market data if message is trading-related
        trading_keywords = ["price", "buy", "sell", "trade", "position", "market", "chart", "signal", "analyze"]
        needs_market_data = any(kw in message.lower() for kw in trading_keywords)
        
        if not symbol and needs_market_data:
            words = message.upper().split()
            potential_symbols = [w for w in words if (len(w) > 4 and len(w) < 10 and w.isalpha() and 
                                ('USD' in w or 'BTC' in w or 'ETH' in w)) or (len(w) <= 6 and w.isalpha())]
            if potential_symbols:
                symbol = potential_symbols[0]

        # 4. ONLY fetch context if symbol present AND message needs it
        if symbol and needs_market_data:
            symbol = symbol.upper()
            context["symbol"] = symbol
            
            is_forex = any(fx_pair in symbol for fx_pair in ["EUR", "GBP", "JPY", "AUD", "CAD", "CHF", "NZD"]) and "USDT" not in symbol

            try:
                if is_forex and self.mt5_trader and self.mt5_trader.connected:
                    tick = mt5.symbol_info_tick(symbol)
                    if tick:
                        context['market_data'] = {
                            'source': 'MT5',
                            'bid': tick.bid,
                            'ask': tick.ask,
                            'symbol': symbol
                        }
                else:
                    live_data = await self.get_bybit_live_data(symbol)
                    if live_data.get('ticker'):
                        ticker = live_data['ticker']
                        context['market_data'] = {
                            'source': 'Bybit',
                            'symbol': symbol,
                            'last_price': ticker.get('lastPrice'),
                            'change': ticker.get('price24hPcnt')
                        }
            except Exception as e:
                print(f"ERROR: Failed to fetch market data: {e}")
        
        final_context = context if context else None
        response = await self.ai.chat_with_ai(user_id, message, final_context)
        
        # Check for cursor/alert/strategy requests
        cursor_commands = self.ai.parse_cursor_from_response(response)
        for command in cursor_commands:
            self.handle_cursor_command(command)
        # Check for browser/alert/strategy requests
        browser_commands = self.ai.parse_browser_from_response(response)
        for command in browser_commands:
            self.handle_browser_command(command)
        
        alert_data = self.ai.parse_alert_from_response(response)
        if alert_data:
            try:
                alert = self.alert_manager.create_alert(
                    symbol=alert_data['symbol'],
                    alert_type=AlertType[alert_data['type'].upper()],
                    condition=AlertCondition[alert_data['condition'].upper()],
                    value=alert_data['value'],
                    message=alert_data['message']
                )
                return {
                    "response": response,
                    "alert_created": asdict(alert)
                }
            except Exception as e:
                print(f"Failed to create alert: {e}")
        
        strategy_text = self.ai.parse_strategy_from_response(response)
        if strategy_text:
            try:
                from trade import StrategyParser
                parser = StrategyParser()
                strategy = parser.parse(strategy_text)
                
                self.pending_strategies[user_id] = strategy
                
                confirm_msg = f"""I've parsed your strategy. Please confirm to start trading:

🎯 Strategy: {strategy.name}
💰 Symbols: {', '.join(strategy.symbols)}
⏱️ Timeframe: {strategy.timeframe}
🎮 Mode: {strategy.trading_mode}

Risk: {strategy.risk_per_trade}% per trade
Stop Loss: {strategy.stop_loss_percent}% | Take Profit: {strategy.take_profit_percent}%

Type 'yes' to start the bot."""
                
                return {"response": confirm_msg}
            except Exception as e:
                print(f"Failed to parse strategy: {e}")
                
        # Check for backtest request
        backtest_req = self.ai.parse_backtest_from_response(response)
        if backtest_req:
            backtest_result = await self.run_backtest(backtest_req)
            clean_text = self.ai.clean_response(response)
            return {"response": f"{clean_text}\n\n{backtest_result}"}

        # Check for search request
        search_req = self.ai.parse_search_from_response(response)
        if search_req:
            search_result = await self.perform_web_search(search_req)
            clean_text = self.ai.clean_response(response)
            return {"response": f"{clean_text}\n\n{search_result}"}

        clean_text = self.ai.clean_response(response)
        return {"response": clean_text if clean_text else "Command executed."}
    
    async def analyze_multi_timeframe_trade(self, symbol: str, trade_intent: Dict,
                                        timeframes: Optional[List[Timeframe]] = None) -> Dict:
        """Analyze trade across timeframes"""
        if timeframes is None:
            timeframes = [Timeframe.M15, Timeframe.H1, Timeframe.H4, Timeframe.D1]
        
        print(f"\n{'='*60}")
        print(f"Multi-Timeframe Analysis: {trade_intent['type'].upper()} {symbol}")
        print(f"{'='*60}\n")
        
        print("📊 Fetching multi-timeframe data...")
        timeframe_data = await self.data_fetcher.fetch_multi_timeframe_data(symbol, timeframes)
        
        if not timeframe_data:
            return {"error": "Could not fetch timeframe data - Yahoo Finance may be rate limiting requests"}
        
        print("📈 Calculating indicators for each timeframe...")
        timeframe_indicators = {}
        for tf, data in timeframe_data.items():
            timeframe_indicators[tf] = self.technical_analyzer.calculate_indicators(data)
        
        print("🔍 Analyzing trend alignment...")
        trend_alignment = self.technical_analyzer.analyze_trend_alignment(timeframe_indicators)
        
        mtf_analysis = MultiTimeframeAnalysis(
            symbol=symbol,
            timestamp=datetime.now().isoformat(),
            timeframe_data=timeframe_data,
            timeframe_indicators=timeframe_indicators,
            trend_alignment=trend_alignment,
            support_resistance={}
        )
        
        print("🤖 Running AI multi-timeframe analysis...")
        ai_analysis = await self.ai.analyze_multi_timeframe(symbol, mtf_analysis, trade_intent)
        
        return {
            "multi_timeframe_analysis": {
                "timeframes": list(mtf_analysis.timeframe_indicators.keys()),
                "indicators": {k: asdict(v) for k, v in timeframe_indicators.items()},
                "trend_alignment": trend_alignment,
                "ai_analysis": ai_analysis
            }
        }

# Backward compatibility alias
OpenRouterAnalyzer = OpenCodeAnalyzer

# --- Main Execution Block ---
if __name__ == "__main__":
    async def main():
        """Main entry point for testing"""
        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            print("❌ Error: OPENROUTER_API_KEY not found in environment variables.")
            return

        print("🚀 Starting Trading Assistant...")
        assistant = TradingAssistant(openrouter_api_key=api_key)
        await assistant.start()
        
        print("\n🤖 Trading Assistant Ready! (Type 'exit' to quit)")
        print("="*50)
        
        while True:
            try:
                user_input = input("\nYou: ").strip()
                if user_input.lower() in ['exit', 'quit']:
                    break
                
                if not user_input:
                    continue
                    
                response = await assistant.chat("console_user", user_input)
                print(f"AI: {response.get('response')}")
                
            except KeyboardInterrupt:
                break
            except Exception as e:
                print(f"Error: {e}")
        
        await assistant.stop()

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Assistant stopped by user.")
