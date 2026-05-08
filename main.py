"""
Advanced Bybit AI Trading Bot with Professional Features
- Technical Indicators (TA-Lib/pandas-ta)
- Backtesting Engine with Visual Charts
- SQLite Database
- WebSocket Real-time Data
- Multi-threading Bot Management
- Strategy Optimization
- Multi-timeframe Analysis
- Advanced Order Types
- Order Book Analysis
- Asset Correlation

Author: Enhanced Trading System
Version: 2.0.0
"""

import os
import json
import sqlite3
import threading
import time
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, asdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import queue
from ai import NaturalLanguageStrategyParser

# Core libraries
import pandas as pd
import numpy as np
import requests
from pybit.unified_trading import HTTP
import websocket
from dotenv import load_dotenv
load_dotenv()  # This loads the .env file

# Visualization libraries
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.gridspec import GridSpec
import seaborn as sns

# Set style for better-looking charts
sns.set_style("darkgrid")
plt.rcParams['figure.facecolor'] = '#0e1117'
plt.rcParams['axes.facecolor'] = '#1a1d23'
plt.rcParams['text.color'] = 'white'
plt.rcParams['axes.labelcolor'] = 'white'
plt.rcParams['xtick.color'] = 'white'
plt.rcParams['ytick.color'] = 'white'

# Natural Language AI
HAS_GEMINI = bool(os.getenv('GEMINI_API_KEY') or os.getenv('GOOGLE_API_KEY'))
try:
    import ollama
    HAS_OLLAMA = False
except ImportError:
    print("⚠️  Ollama not installed. NL features disabled.")
    HAS_OLLAMA = False

# Technical Analysis
try:
    import talib
    HAS_TALIB = True
except ImportError:
    print("⚠️  TA-Lib not installed. Using pandas-ta fallback.")
    HAS_TALIB = False

import pandas_ta as ta

# Backtesting
try:
    import vectorbt as vbt
    HAS_VECTORBT = True
except ImportError:
    print("⚠️  VectorBT not installed. Backtesting limited.")
    HAS_VECTORBT = False

# ChatModel Integration
try:
    from chatmodel import TradingAssistant
    HAS_CHATMODEL = True
except ImportError:
    print("⚠️  chatmodel.py not found. AI features may be limited.")
    HAS_CHATMODEL = False

# ============================================
# CONFIGURATION - USE ENVIRONMENT VARIABLES
# ============================================
BYBIT_API_KEY = os.getenv('BYBIT_API_KEY', '')
BYBIT_API_SECRET = os.getenv('BYBIT_API_SECRET', '')
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY', '')
GEMINI_MODEL = os.getenv('GEMINI_MODEL', 'gemini-2.0-flash')
OPENROUTER_API_KEY = os.getenv('OPENROUTER_API_KEY', '')
USE_DEMO = os.getenv('USE_DEMO', 'True').lower() == 'true'
DB_PATH = os.getenv('DB_PATH', 'trading_bot.db')
# ============================================


@dataclass
class IndicatorConfig:
    """Technical indicator configuration"""
    name: str
    enabled: bool
    params: Dict[str, Any]


@dataclass
class TradingStrategy:
    """Enhanced trading strategy with all features"""
    name: str
    symbols: List[str]
    timeframes: List[str] = None  # Multi-timeframe: ['1m', '5m', '15m', '1h']
    
    # Position Management
    position_size_percent: float = 1.0
    max_positions: int = 3
    position_type: str = "both"  # long, short, both
    
    # Risk Management
    stop_loss_percent: float = 2.0
    take_profit_percent: float = 5.0
    trailing_stop: bool = False
    trailing_stop_percent: float = 1.5
    max_daily_loss_percent: float = 5.0
    risk_reward_ratio: float = 2.5
    
    # Order Types
    order_type: str = "market"  # market, limit, iceberg, twap
    iceberg_visible_qty_percent: float = 10.0  # For iceberg orders
    twap_duration_minutes: int = 5  # For TWAP orders
    twap_num_orders: int = 10
    
    # Technical Indicators
    indicators: Dict[str, IndicatorConfig] = None
    
    # Entry/Exit Conditions
    entry_conditions: List[str] = None
    exit_conditions: List[str] = None
    
    # Optimization
    optimize: bool = False
    optimization_metric: str = "sharpe_ratio"  # sharpe_ratio, total_return, max_drawdown
    
    # Correlation Analysis
    correlation_threshold: float = 0.7  # Avoid correlated positions
    
    # Order Book Analysis
    use_order_book: bool = False
    min_liquidity_usdt: float = 10000
    max_spread_percent: float = 0.5
    
    # Execution
    auto_trade: bool = False
    check_interval: int = 60
    
    # Metadata
    created_at: str = None
    bot_id: str = None
    
    def __post_init__(self):
        if self.timeframes is None:
            self.timeframes = ['5m']
        if self.indicators is None:
            self.indicators = self._default_indicators()
        if self.entry_conditions is None:
            self.entry_conditions = []
        if self.exit_conditions is None:
            self.exit_conditions = []
        if self.created_at is None:
            self.created_at = datetime.now().isoformat()
    
    def _default_indicators(self) -> Dict[str, IndicatorConfig]:
        return {
            'rsi': IndicatorConfig('rsi', True, {'period': 14, 'oversold': 30, 'overbought': 70}),
            'macd': IndicatorConfig('macd', True, {'fast': 12, 'slow': 26, 'signal': 9}),
            'ema': IndicatorConfig('ema', True, {'fast': 9, 'slow': 21}),
            'bbands': IndicatorConfig('bbands', False, {'period': 20, 'std': 2}),
            'atr': IndicatorConfig('atr', True, {'period': 14}),
            'obv': IndicatorConfig('obv', False, {}),
            'stoch': IndicatorConfig('stoch', False, {'k': 14, 'd': 3})
        }


class DatabaseManager:
    """SQLite database for persistent storage"""
    
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self.conn = None
        self.init_database()
    
    def init_database(self):
        """Initialize database schema"""
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        cursor = self.conn.cursor()
        
        # Bots table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS bots (
                bot_id TEXT PRIMARY KEY,
                strategy_name TEXT,
                created_at TEXT,
                status TEXT,
                account_type TEXT,
                initial_balance REAL,
                current_balance REAL,
                total_trades INTEGER DEFAULT 0,
                winning_trades INTEGER DEFAULT 0,
                total_pnl REAL DEFAULT 0,
                last_updated TEXT
            )
        ''')
        
        # Strategies table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS strategies (
                strategy_id TEXT PRIMARY KEY,
                bot_id TEXT,
                strategy_data TEXT,
                created_at TEXT,
                FOREIGN KEY (bot_id) REFERENCES bots(bot_id)
            )
        ''')
        
        # Trades table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS trades (
                trade_id TEXT PRIMARY KEY,
                bot_id TEXT,
                symbol TEXT,
                side TEXT,
                order_type TEXT,
                quantity REAL,
                entry_price REAL,
                exit_price REAL,
                stop_loss REAL,
                take_profit REAL,
                pnl REAL,
                pnl_percent REAL,
                opened_at TEXT,
                closed_at TEXT,
                status TEXT,
                confidence REAL,
                reason TEXT,
                FOREIGN KEY (bot_id) REFERENCES bots(bot_id)
            )
        ''')
        
        # Market data cache
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS market_data (
                symbol TEXT,
                timeframe TEXT,
                timestamp TEXT,
                open REAL,
                high REAL,
                low REAL,
                close REAL,
                volume REAL,
                PRIMARY KEY (symbol, timeframe, timestamp)
            )
        ''')
        
        # Optimization results
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS optimization_results (
                optimization_id TEXT PRIMARY KEY,
                strategy_name TEXT,
                parameters TEXT,
                sharpe_ratio REAL,
                total_return REAL,
                max_drawdown REAL,
                win_rate REAL,
                created_at TEXT
            )
        ''')
        
        self.conn.commit()
    
    def register_bot(self, bot_id: str, strategy_name: str, account_type: str, initial_balance: float):
        """Register new bot"""
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO bots 
            (bot_id, strategy_name, created_at, status, account_type, initial_balance, current_balance, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (bot_id, strategy_name, datetime.now().isoformat(), 'active', account_type, 
              initial_balance, initial_balance, datetime.now().isoformat()))
        self.conn.commit()
    
    def update_bot_status(self, bot_id: str, status: str, balance: float = None, 
                          total_trades: int = None, winning_trades: int = None, total_pnl: float = None):
        """Update bot status and metrics"""
        cursor = self.conn.cursor()
        
        updates = ['status = ?', 'last_updated = ?']
        values = [status, datetime.now().isoformat()]
        
        if balance is not None:
            updates.append('current_balance = ?')
            values.append(balance)
        if total_trades is not None:
            updates.append('total_trades = ?')
            values.append(total_trades)
        if winning_trades is not None:
            updates.append('winning_trades = ?')
            values.append(winning_trades)
        if total_pnl is not None:
            updates.append('total_pnl = ?')
            values.append(total_pnl)
        
        values.append(bot_id)
        
        cursor.execute(f'''
            UPDATE bots SET {', '.join(updates)} WHERE bot_id = ?
        ''', values)
        self.conn.commit()
    
    def save_strategy(self, strategy: TradingStrategy):
        """Save strategy to database"""
        cursor = self.conn.cursor()
        strategy_id = f"{strategy.name}_{strategy.bot_id}_{int(time.time())}"
        
        # Convert indicators to dict for JSON serialization
        strategy_dict = asdict(strategy)
        strategy_dict['indicators'] = {
            k: asdict(v) for k, v in strategy.indicators.items()
        }
        
        cursor.execute('''
            INSERT INTO strategies (strategy_id, bot_id, strategy_data, created_at)
            VALUES (?, ?, ?, ?)
        ''', (strategy_id, strategy.bot_id, json.dumps(strategy_dict), strategy.created_at))
        self.conn.commit()
        return strategy_id
    
    def save_trade(self, trade: Dict):
        """Save trade to database"""
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO trades 
            (trade_id, bot_id, symbol, side, order_type, quantity, entry_price, exit_price,
             stop_loss, take_profit, pnl, pnl_percent, opened_at, closed_at, status, confidence, reason)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            trade.get('trade_id'), trade.get('bot_id'), trade.get('symbol'), trade.get('side'),
            trade.get('order_type'), trade.get('quantity'), trade.get('entry_price'), trade.get('exit_price'),
            trade.get('stop_loss'), trade.get('take_profit'), trade.get('pnl'), trade.get('pnl_percent'),
            trade.get('opened_at'), trade.get('closed_at'), trade.get('status'),
            trade.get('confidence'), trade.get('reason')
        ))
        self.conn.commit()
    
    def get_all_bots(self) -> List[Dict]:
        """Get all registered bots"""
        cursor = self.conn.cursor()
        cursor.execute('SELECT * FROM bots ORDER BY created_at DESC')
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    def get_bot_trades(self, bot_id: str, limit: int = 100) -> List[Dict]:
        """Get trades for specific bot"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT * FROM trades WHERE bot_id = ? ORDER BY opened_at DESC LIMIT ?
        ''', (bot_id, limit))
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    def close(self):
        """Close database connection"""
        if self.conn:
            self.conn.close()


class TechnicalAnalyzer:
    """Technical indicator calculations"""
    
    @staticmethod
    def calculate_indicators(df: pd.DataFrame, indicators: Dict[str, IndicatorConfig]) -> pd.DataFrame:
        """Calculate all enabled indicators"""
        df = df.copy()
        
        for ind_name, config in indicators.items():
            if not config.enabled:
                continue
            
            try:
                if ind_name == 'rsi':
                    period = config.params.get('period', 14)
                    if HAS_TALIB:
                        df['rsi'] = talib.RSI(df['close'], timeperiod=period)
                    else:
                        df['rsi'] = ta.rsi(df['close'], length=period)
                
                elif ind_name == 'macd':
                    fast = config.params.get('fast', 12)
                    slow = config.params.get('slow', 26)
                    signal = config.params.get('signal', 9)
                    
                    if HAS_TALIB:
                        macd, signal_line, hist = talib.MACD(df['close'], fastperiod=fast, 
                                                              slowperiod=slow, signalperiod=signal)
                        df['macd'] = macd
                        df['macd_signal'] = signal_line
                        df['macd_hist'] = hist
                    else:
                        macd_data = ta.macd(df['close'], fast=fast, slow=slow, signal=signal)
                        df = pd.concat([df, macd_data], axis=1)
                
                elif ind_name == 'ema':
                    fast = config.params.get('fast', 9)
                    slow = config.params.get('slow', 21)
                    
                    if HAS_TALIB:
                        df['ema_fast'] = talib.EMA(df['close'], timeperiod=fast)
                        df['ema_slow'] = talib.EMA(df['close'], timeperiod=slow)
                    else:
                        df['ema_fast'] = ta.ema(df['close'], length=fast)
                        df['ema_slow'] = ta.ema(df['close'], length=slow)
                
                elif ind_name == 'bbands':
                    period = config.params.get('period', 20)
                    std = config.params.get('std', 2)
                    
                    if HAS_TALIB:
                        upper, middle, lower = talib.BBANDS(df['close'], timeperiod=period, 
                                                             nbdevup=std, nbdevdn=std)
                        df['bb_upper'] = upper
                        df['bb_middle'] = middle
                        df['bb_lower'] = lower
                    else:
                        bbands = ta.bbands(df['close'], length=period, std=std)
                        df = pd.concat([df, bbands], axis=1)
                
                elif ind_name == 'atr':
                    period = config.params.get('period', 14)
                    
                    if HAS_TALIB:
                        df['atr'] = talib.ATR(df['high'], df['low'], df['close'], timeperiod=period)
                    else:
                        df['atr'] = ta.atr(df['high'], df['low'], df['close'], length=period)
                
                elif ind_name == 'obv':
                    if HAS_TALIB:
                        df['obv'] = talib.OBV(df['close'], df['volume'])
                    else:
                        df['obv'] = ta.obv(df['close'], df['volume'])
                
                elif ind_name == 'stoch':
                    k = config.params.get('k', 14)
                    d = config.params.get('d', 3)
                    
                    if HAS_TALIB:
                        slowk, slowd = talib.STOCH(df['high'], df['low'], df['close'], 
                                                    fastk_period=k, slowk_period=d, slowd_period=d)
                        df['stoch_k'] = slowk
                        df['stoch_d'] = slowd
                    else:
                        stoch = ta.stoch(df['high'], df['low'], df['close'], k=k, d=d)
                        df = pd.concat([df, stoch], axis=1)
            
            except Exception as e:
                print(f"⚠️  Error calculating {ind_name}: {e}")
        
        return df
    
    @staticmethod
    def analyze_multi_timeframe(data_dict: Dict[str, pd.DataFrame], 
                                  indicators: Dict[str, IndicatorConfig]) -> Dict[str, Any]:
        """Multi-timeframe analysis"""
        analysis = {}
        
        for timeframe, df in data_dict.items():
            df_analyzed = TechnicalAnalyzer.calculate_indicators(df, indicators)
            
            # Get latest values
            latest = df_analyzed.iloc[-1]
            analysis[timeframe] = {
                'price': latest['close'],
                'rsi': latest.get('rsi', None),
                'macd_hist': latest.get('macd_hist', None),
                'ema_trend': 'bullish' if latest.get('ema_fast', 0) > latest.get('ema_slow', 0) else 'bearish',
                'atr': latest.get('atr', None)
            }
        
        # Confluence analysis
        bullish_count = sum(1 for tf in analysis.values() if tf.get('ema_trend') == 'bullish')
        bearish_count = len(analysis) - bullish_count
        
        analysis['confluence'] = {
            'bullish_timeframes': bullish_count,
            'bearish_timeframes': bearish_count,
            'alignment': 'strong' if bullish_count == len(analysis) or bearish_count == len(analysis) else 'weak'
        }
        
        return analysis


class OrderBookAnalyzer:
    """Order book depth and liquidity analysis"""
    
    def __init__(self, session: HTTP):
        self.session = session
    
    def get_order_book(self, symbol: str, limit: int = 50) -> Dict:
        """Get order book data"""
        try:
            response = self.session.get_orderbook(category="linear", symbol=symbol, limit=limit)
            if response['retCode'] == 0:
                return response['result']
            return None
        except Exception as e:
            print(f"Error getting order book: {e}")
            return None
    
    def analyze_liquidity(self, symbol: str, min_liquidity_usdt: float = 10000) -> Dict:
        """Analyze order book liquidity"""
        book = self.get_order_book(symbol)
        if not book:
            return {'sufficient': False, 'reason': 'No data'}
        
        # Calculate bid/ask depth
        bids = book['b']
        asks = book['a']
        
        bid_depth = sum(float(price) * float(qty) for price, qty in bids)
        ask_depth = sum(float(price) * float(qty) for price, qty in asks)
        
        # Calculate spread
        best_bid = float(bids[0][0])
        best_ask = float(asks[0][0])
        spread = (best_ask - best_bid) / best_bid * 100
        
        # Imbalance
        imbalance = (bid_depth - ask_depth) / (bid_depth + ask_depth)
        
        return {
            'sufficient': bid_depth > min_liquidity_usdt and ask_depth > min_liquidity_usdt,
            'bid_depth_usdt': bid_depth,
            'ask_depth_usdt': ask_depth,
            'spread_percent': spread,
            'imbalance': imbalance,
            'signal': 'bullish' if imbalance > 0.2 else 'bearish' if imbalance < -0.2 else 'neutral'
        }


class WebSocketManager:
    """Real-time WebSocket data feed"""
    
    def __init__(self, symbols: List[str], callback=None):
        self.symbols = symbols
        self.callback = callback
        self.ws = None
        self.data_queue = queue.Queue()
        self.running = False
    
    def start(self):
        """Start WebSocket connection"""
        self.running = True
        threading.Thread(target=self._connect, daemon=True).start()
    
    def _connect(self):
        """Connect to Bybit WebSocket"""
        ws_url = "wss://stream.bybit.com/v5/public/linear"
        
        def on_message(ws, message):
            try:
                data = json.loads(message)
                if 'topic' in data and 'data' in data:
                    self.data_queue.put(data)
                    if self.callback:
                        self.callback(data)
            except Exception as e:
                print(f"WebSocket message error: {e}")
        
        def on_error(ws, error):
            print(f"WebSocket error: {error}")
        
        def on_close(ws, close_status_code, close_msg):
            print("WebSocket closed")
            if self.running:
                time.sleep(5)
                self._connect()
        
        def on_open(ws):
            print("✅ WebSocket connected")
            # Subscribe to tickers
            for symbol in self.symbols:
                subscribe_msg = {
                    "op": "subscribe",
                    "args": [f"tickers.{symbol}"]
                }
                ws.send(json.dumps(subscribe_msg))
        
        self.ws = websocket.WebSocketApp(
            ws_url,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close,
            on_open=on_open
        )
        
        self.ws.run_forever()
    
    def stop(self):
        """Stop WebSocket"""
        self.running = False
        if self.ws:
            self.ws.close()
    
    def get_latest_data(self, timeout: float = 1.0) -> Optional[Dict]:
        """Get latest data from queue"""
        try:
            return self.data_queue.get(timeout=timeout)
        except queue.Empty:
            return None


class AdvancedOrderExecutor:
    """Execute advanced order types"""
    
    def __init__(self, session: HTTP):
        self.session = session
    
    def execute_iceberg_order(self, symbol: str, side: str, total_qty: float, 
                               visible_percent: float = 10.0) -> List[Dict]:
        """Execute iceberg order (split large orders)"""
        visible_qty = total_qty * (visible_percent / 100)
        num_orders = int(total_qty / visible_qty)
        
        results = []
        for i in range(num_orders):
            qty = visible_qty if i < num_orders - 1 else total_qty - (visible_qty * (num_orders - 1))
            
            try:
                response = self.session.place_order(
                    category="linear",
                    symbol=symbol,
                    side=side,
                    orderType="Market",
                    qty=str(qty)
                )
                results.append(response)
                time.sleep(2)  # Delay between orders
            except Exception as e:
                print(f"Iceberg order part {i+1} failed: {e}")
        
        return results
    
    def execute_twap_order(self, symbol: str, side: str, total_qty: float, 
                            duration_minutes: int = 5, num_orders: int = 10) -> List[Dict]:
        """Execute TWAP (Time-Weighted Average Price) order"""
        qty_per_order = total_qty / num_orders
        interval_seconds = (duration_minutes * 60) / num_orders
        
        results = []
        for i in range(num_orders):
            try:
                response = self.session.place_order(
                    category="linear",
                    symbol=symbol,
                    side=side,
                    orderType="Market",
                    qty=str(qty_per_order)
                )
                results.append(response)
                
                if i < num_orders - 1:
                    time.sleep(interval_seconds)
            except Exception as e:
                print(f"TWAP order part {i+1} failed: {e}")
        
        return results
    
    def execute_limit_order(self, symbol: str, side: str, qty: float, price: float) -> Dict:
        """Execute limit order"""
        try:
            response = self.session.place_order(
                category="linear",
                symbol=symbol,
                side=side,
                orderType="Limit",
                qty=str(qty),
                price=str(price),
                timeInForce="GTC"
            )
            return response
        except Exception as e:
            print(f"Limit order failed: {e}")
            return None


class StrategyOptimizer:
    """Optimize strategy parameters"""
    
    def __init__(self, db: DatabaseManager):
        self.db = db
    
    def optimize_parameters(self, strategy: TradingStrategy, 
                             historical_data: pd.DataFrame,
                             param_ranges: Dict[str, List]) -> Dict:
        """Grid search optimization"""
        print("\n🔬 Starting strategy optimization...")
        
        best_sharpe = -np.inf
        best_params = {}
        results = []
        
        # Generate parameter combinations
        from itertools import product
        
        param_names = list(param_ranges.keys())
        param_values = [param_ranges[name] for name in param_names]
        
        for combination in product(*param_values):
            params = dict(zip(param_names, combination))
            
            # Backtest with these parameters
            metrics = self._backtest_params(strategy, historical_data, params)
            
            results.append({
                'params': params,
                'sharpe_ratio': metrics['sharpe_ratio'],
                'total_return': metrics['total_return'],
                'max_drawdown': metrics['max_drawdown'],
                'win_rate': metrics['win_rate']
            })
            
            # Track best
            if metrics['sharpe_ratio'] > best_sharpe:
                best_sharpe = metrics['sharpe_ratio']
                best_params = params
        
        # Save to database
        optimization_id = f"opt_{int(time.time())}"
        self.db.conn.execute('''
            INSERT INTO optimization_results 
            (optimization_id, strategy_name, parameters, sharpe_ratio, total_return, max_drawdown, win_rate, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (optimization_id, strategy.name, json.dumps(best_params), best_sharpe,
              results[0]['total_return'], results[0]['max_drawdown'], results[0]['win_rate'],
              datetime.now().isoformat()))
        self.db.conn.commit()
        
        print(f"✅ Optimization complete. Best Sharpe: {best_sharpe:.2f}")
        
        return {
            'best_params': best_params,
            'best_sharpe': best_sharpe,
            'all_results': results
        }
    
    def _backtest_params(self, strategy: TradingStrategy, data: pd.DataFrame, params: Dict) -> Dict:
        """Backtest with specific parameters"""
        # Apply parameters to indicators
        temp_strategy = strategy
        
        # Calculate indicators with new params
        df = TechnicalAnalyzer.calculate_indicators(data, temp_strategy.indicators)
        
        # Simple backtest logic (placeholder - expand as needed)
        returns = df['close'].pct_change()
        
        # Calculate metrics
        sharpe_ratio = (returns.mean() / returns.std()) * np.sqrt(252) if returns.std() > 0 else 0
        total_return = (df['close'].iloc[-1] / df['close'].iloc[0] - 1) * 100
        max_drawdown = ((df['close'] / df['close'].cummax()) - 1).min() * 100
        
        # Win rate (simplified)
        winning_periods = (returns > 0).sum()
        win_rate = (winning_periods / len(returns)) * 100 if len(returns) > 0 else 0
        
        return {
            'sharpe_ratio': sharpe_ratio,
            'total_return': total_return,
            'max_drawdown': max_drawdown,
            'win_rate': win_rate
        }


class CorrelationAnalyzer:
    """Analyze asset correlations"""
    
    @staticmethod
    def calculate_correlation_matrix(symbols: List[str], session: HTTP, 
                                       timeframe: str = '1h', limit: int = 100) -> pd.DataFrame:
        """Calculate correlation matrix for multiple assets"""
        data = {}
        
        for symbol in symbols:
            try:
                klines = session.get_kline(
                    category="linear",
                    symbol=symbol,
                    interval=timeframe,
                    limit=limit
                )
                
                if klines['retCode'] == 0:
                    closes = [float(k[4]) for k in klines['result']['list']]
                    returns = pd.Series(closes).pct_change().dropna()
                    data[symbol] = returns
            except Exception as e:
                print(f"Error fetching {symbol}: {e}")
        
        df = pd.DataFrame(data)
        correlation_matrix = df.corr()
        
        return correlation_matrix
    
    @staticmethod
    def check_correlation_risk(existing_symbols: List[str], new_symbol: str,
                                session: HTTP, threshold: float = 0.7) -> Dict:
        """Check if new position is too correlated with existing ones"""
        all_symbols = existing_symbols + [new_symbol]
        corr_matrix = CorrelationAnalyzer.calculate_correlation_matrix(all_symbols, session)
        
        # Check correlations of new symbol with existing
        risks = []
        for symbol in existing_symbols:
            corr = corr_matrix.loc[new_symbol, symbol]
            if abs(corr) > threshold:
                risks.append({
                    'symbol': symbol,
                    'correlation': corr,
                    'risk_level': 'high' if abs(corr) > 0.8 else 'medium'
                })
        
        return {
            'safe_to_trade': len(risks) == 0,
            'correlation_risks': risks,
            'max_correlation': max([abs(r['correlation']) for r in risks]) if risks else 0
        }


class AdvancedAITradingBot:
    """Main trading bot with all advanced features"""

    def create_strategy_from_natural_language(self) -> TradingStrategy:
        if not self.nl_parser:
            print("❌ Natural Language parser not available")
            return None
        
        print(f"\n{'='*70}")
        print("🧠 NATURAL LANGUAGE STRATEGY CREATOR")
        print(f"{'='*70}\n")
        
        print("Describe your trading strategy in plain English.")
        print("\n💡 Examples:")
        print('  • "Buy BTC when RSI < 30, sell when > 70, 2% stop loss"')
        print('  • "Trade ETH on 1h, enter on EMA cross, exit at 3% profit"')
        print('  • "Scalp SOL on 5m with MACD, 0.5% SL, 1.5% TP"\n')
        
        description = input("📝 Describe your strategy: ").strip()
        
        if not description:
            print("❌ No strategy provided")
            return None
        
        # Parse natural language
        parsed = self.nl_parser.parse_natural_language_strategy(description)
        
        # Convert to TradingStrategy object
        indicators = {}
        
        # Map parsed indicators to IndicatorConfig objects
        for ind_name in parsed.indicators_needed:
            ind_lower = ind_name.lower()
            
            if 'rsi' in ind_lower:
                indicators['rsi'] = IndicatorConfig('rsi', True, 
                    {'period': 14, 'oversold': 30, 'overbought': 70})
            
            if 'macd' in ind_lower:
                indicators['macd'] = IndicatorConfig('macd', True, 
                    {'fast': 12, 'slow': 26, 'signal': 9})
            
            if 'ema' in ind_lower:
                indicators['ema'] = IndicatorConfig('ema', True, 
                    {'fast': 9, 'slow': 21})
        
        # Ensure minimum indicators
        if 'rsi' not in indicators:
            indicators['rsi'] = IndicatorConfig('rsi', True, 
                {'period': 14, 'oversold': 30, 'overbought': 70})
        if 'ema' not in indicators:
            indicators['ema'] = IndicatorConfig('ema', True, 
                {'fast': 9, 'slow': 21})
        
        # Create TradingStrategy
        strategy = TradingStrategy(
            name=parsed.name,
            symbols=parsed.symbols,
            timeframes=parsed.timeframes,
            position_size_percent=parsed.position_size_percent,
            max_positions=parsed.max_positions,
            stop_loss_percent=parsed.stop_loss_percent,
            take_profit_percent=parsed.take_profit_percent,
            order_type='market',
            indicators=indicators,
            entry_conditions=parsed.entry_conditions,
            exit_conditions=parsed.exit_conditions,
            auto_trade=True,
            check_interval=60,
            bot_id=self.bot_id
        )
        
        # Store parsed version for later use
        strategy.parsed_nl_strategy = parsed
        
        # Save to strategies dict
        self.strategies[strategy.name] = strategy
        
        # Save to database
        strategy_id = self.db.save_strategy(strategy)
        
        print(f"\n✅ Strategy '{strategy.name}' created from natural language!")
        print(f"Strategy ID: {strategy_id}")
        
        self.display_strategy(strategy)
        
        return strategy

    def __init__(self, api_key: str, api_secret: str, gemini_api_key: str = None, openrouter_api_key: str = None, demo: bool = True):
        # Natural Language AI Parser
        if HAS_GEMINI:
            try:
                self.nl_parser = NaturalLanguageStrategyParser()
                print("✅ Natural Language Strategy Parser initialized")
            except Exception as e:
                print(f"⚠️  Ollama initialization failed: {e}. NL features disabled.")
                self.nl_parser = None
        else:
            self.nl_parser = None
            print("⚠️  NL features disabled - Ollama not available")
        
        # Validate credentials
        if not api_key or not api_secret:
            raise ValueError("API credentials required. Set BYBIT_API_KEY and BYBIT_API_SECRET environment variables.")
        
        # Initialize Bybit session
        if demo:
            self.session = HTTP(testnet=False, demo=True, api_key=api_key, api_secret=api_secret, recv_window=20000)
            self.account_type = "DEMO"
        else:
            self.session = HTTP(testnet=False, demo=False, api_key=api_key, api_secret=api_secret, recv_window=20000)
            self.account_type = "LIVE"
        
        # Core components
        self.gemini_api_key = gemini_api_key
        self.openrouter_api_key = openrouter_api_key
        self.gemini_model = GEMINI_MODEL
        self.bot_id = f"bot_{int(time.time())}_{np.random.randint(1000, 9999)}"
        self.db = DatabaseManager()
        
        # Trading state
        self.strategies = {}
        self.active_bots = {}  # bot_id -> bot_thread
        self.is_running = True
        
        # Advanced components
        self.order_executor = AdvancedOrderExecutor(self.session)
        self.order_book_analyzer = OrderBookAnalyzer(self.session)
        self.optimizer = StrategyOptimizer(self.db)
        
        # Initialize Trading Assistant if available
        self.trading_assistant = None
        if HAS_CHATMODEL and (self.openrouter_api_key or self.gemini_api_key):
            # Prefer OpenRouter key if available, otherwise try Gemini key (though chatmodel expects OpenRouter)
            key_to_use = self.openrouter_api_key if self.openrouter_api_key else self.gemini_api_key
            self.trading_assistant = TradingAssistant(openrouter_api_key=key_to_use)
        
        # WebSocket manager (initialized per strategy)
        self.ws_managers = {}
        
        # Thread pool for concurrent bot management
        self.executor = ThreadPoolExecutor(max_workers=10)
        
        # Register this bot instance
        balance = self.get_account_balance()
        self.db.register_bot(self.bot_id, "Main Bot", self.account_type, balance)
        
        print(f"\n{'='*70}")
        print(f"🚀 ADVANCED AI TRADING BOT v2.0")
        print(f"{'='*70}")
        print(f"Bot ID: {self.bot_id}")
        print(f"Account: {self.account_type}")
        print(f"Balance: ${balance:.2f} USDT")
        print(f"Database: {DB_PATH}")
        print(f"TA-Lib: {'✅ Available' if HAS_TALIB else '⚠️  Using pandas-ta'}")
        print(f"VectorBT: {'✅ Available' if HAS_VECTORBT else '⚠️  Limited backtesting'}")
        print(f"{'='*70}\n")
    
    # ============================================
    # ACCOUNT & MARKET DATA
    # ============================================
    
    def get_account_balance(self) -> float:
        """Get current USDT balance"""
        try:
            response = self.session.get_wallet_balance(accountType="UNIFIED", coin="USDT")
            if response['retCode'] == 0:
                return float(response['result']['list'][0]['coin'][0]['walletBalance'])
            return 0.0
        except Exception as e:
            print(f"Error getting balance: {e}")
            return 0.0
    
    def get_positions(self, category: str = "linear") -> List[Dict]:
        """Get all open positions"""
        try:
            response = self.session.get_positions(category=category, settleCoin="USDT")
            if response['retCode'] == 0:
                return [pos for pos in response['result']['list'] if float(pos['size']) > 0]
            return []
        except Exception as e:
            print(f"Error getting positions: {e}")
            return []
    
    def get_historical_data(self, symbol: str, timeframe: str = '1h', limit: int = 200) -> pd.DataFrame:
        """Get historical OHLCV data"""
        try:
            response = self.session.get_kline(
                category="linear",
                symbol=symbol,
                interval=timeframe,
                limit=limit
            )
            
            if response['retCode'] == 0:
                klines = response['result']['list']  # Correct
                
                df = pd.DataFrame(klines, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume', 'turnover'])
                df['timestamp'] = pd.to_datetime(df['timestamp'].astype(float), unit='ms')
                
                for col in ['open', 'high', 'low', 'close', 'volume']:
                    df[col] = df[col].astype(float)
                
                df = df.sort_values('timestamp').reset_index(drop=True)
                return df
            
            return pd.DataFrame()
        except Exception as e:
            print(f"Error getting historical data: {e}")
            return pd.DataFrame()
    
    def get_multi_timeframe_data(self, symbol: str, timeframes: List[str], limit: int = 200) -> Dict[str, pd.DataFrame]:
        """Get data for multiple timeframes"""
        data = {}
        for tf in timeframes:
            df = self.get_historical_data(symbol, tf, limit)
            if not df.empty:
                data[tf] = df
        return data
    
    # ============================================
    # BACKTESTING METHODS
    # ============================================
    
    def backtest_strategy_menu(self):
        """Interactive backtesting interface with visual output"""
        print(f"\n{'='*70}")
        print("🔬 STRATEGY BACKTESTING")
        print(f"{'='*70}\n")
        
        # Select strategy
        if not self.strategies:
            print("❌ No strategies available. Create one first.")
            return
        
        print("Available strategies:")
        for i, name in enumerate(self.strategies.keys(), 1):
            print(f"  {i}. {name}")
        
        choice = input("\nSelect strategy #: ").strip()
        try:
            idx = int(choice) - 1
            strategy_name = list(self.strategies.keys())[idx]
            strategy = self.strategies[strategy_name]
        except:
            print("❌ Invalid selection")
            return
        
        # Get backtest parameters
        symbol = strategy.symbols[0] if strategy.symbols else input("Enter symbol: ").strip().upper()
        
        print("\nBacktest Period:")
        print("1. Last 7 days")
        print("2. Last 30 days")
        print("3. Last 90 days")
        print("4. Custom")
        
        period = input("Choose (1-4): ").strip()
        
        if period == "1":
            days = 7
        elif period == "2":
            days = 30
        elif period == "3":
            days = 90
        else:
            days = int(input("Enter days: ") or "30")
        
        # Get timeframe
        timeframe = strategy.timeframes[0] if strategy.timeframes else '1h'
        
        print(f"\n🔄 Running backtest...")
        print(f"   Symbol: {symbol}")
        print(f"   Period: {days} days")
        print(f"   Timeframe: {timeframe}")
        
        # Run backtest
        results = self.run_backtest(strategy, symbol, timeframe, days)
        
        # Display text results
        self.display_backtest_results(results)
        
        # Generate and save chart
        print("\n📊 Generating visual charts...")
        chart_path = self.create_backtest_chart(results, strategy)
        
        if chart_path:
            print(f"\n✅ Chart saved to: {chart_path}")
            print("   Open the file to view detailed visualizations!")
    
    def run_backtest(self, strategy: TradingStrategy, symbol: str, 
                     timeframe: str, days: int) -> Dict:
        """Execute backtest simulation"""
        
        # Calculate required candles
        candles_needed = self._calculate_candles_needed(timeframe, days)
        
        # Get historical data
        print(f"📊 Fetching {candles_needed} candles of historical data...")
        df = self.get_historical_data(symbol, timeframe, min(candles_needed, 1000))
        
        if df.empty:
            return {'error': 'No historical data available'}
        
        # Calculate indicators
        print("📈 Calculating technical indicators...")
        df = TechnicalAnalyzer.calculate_indicators(df, strategy.indicators)
        
        # Initialize backtest state
        initial_balance = 10000.0  # Starting with $10k for backtest
        balance = initial_balance
        position = None
        trades = []
        equity_curve = [initial_balance]
        timestamps = [df.iloc[49]['timestamp']]  # Start after warmup
        signals_buy = []
        signals_sell = []
        
        print("⚙️  Simulating trades...")
        
        # Simulate trading
        for i in range(50, len(df)):  # Skip first 50 for indicator warmup
            current_candle = df.iloc[i]
            price = current_candle['close']
            
            # Generate signal based on strategy
            signal = self._generate_backtest_signal(df.iloc[:i+1], strategy)
            
            # Track signals for visualization
            if signal['action'] == 'buy' and position is None:
                signals_buy.append({'time': current_candle['timestamp'], 'price': price})
            elif signal['action'] == 'sell' and position is None:
                signals_sell.append({'time': current_candle['timestamp'], 'price': price})
            
            # Execute trades
            if signal['action'] == 'buy' and position is None:
                # Open long position
                position_size = balance * (strategy.position_size_percent / 100)
                qty = position_size / price
                
                position = {
                    'type': 'long',
                    'entry_price': price,
                    'qty': qty,
                    'entry_time': current_candle['timestamp'],
                    'entry_index': i,
                    'stop_loss': price * (1 - strategy.stop_loss_percent/100),
                    'take_profit': price * (1 + strategy.take_profit_percent/100)
                }
                
            elif signal['action'] == 'sell' and position is None:
                # Open short position
                position_size = balance * (strategy.position_size_percent / 100)
                qty = position_size / price
                
                position = {
                    'type': 'short',
                    'entry_price': price,
                    'qty': qty,
                    'entry_time': current_candle['timestamp'],
                    'entry_index': i,
                    'stop_loss': price * (1 + strategy.stop_loss_percent/100),
                    'take_profit': price * (1 - strategy.take_profit_percent/100)
                }
            
            # Check exit conditions
            if position is not None:
                exit_signal = False
                exit_reason = ''
                
                # Check stop loss
                if position['type'] == 'long' and price <= position['stop_loss']:
                    exit_signal = True
                    exit_reason = 'stop_loss'
                elif position['type'] == 'short' and price >= position['stop_loss']:
                    exit_signal = True
                    exit_reason = 'stop_loss'
                
                # Check take profit
                elif position['type'] == 'long' and price >= position['take_profit']:
                    exit_signal = True
                    exit_reason = 'take_profit'
                elif position['type'] == 'short' and price <= position['take_profit']:
                    exit_signal = True
                    exit_reason = 'take_profit'
                
                # Check opposite signal
                elif (position['type'] == 'long' and signal['action'] == 'sell') or \
                     (position['type'] == 'short' and signal['action'] == 'buy'):
                    exit_signal = True
                    exit_reason = 'signal_reversal'
                
                # Close position
                if exit_signal:
                    if position['type'] == 'long':
                        pnl = (price - position['entry_price']) * position['qty']
                    else:  # short
                        pnl = (position['entry_price'] - price) * position['qty']
                    
                    pnl_percent = (pnl / (position['entry_price'] * position['qty'])) * 100
                    
                    balance += pnl
                    
                    trades.append({
                        'type': position['type'],
                        'entry_price': position['entry_price'],
                        'exit_price': price,
                        'entry_time': position['entry_time'],
                        'exit_time': current_candle['timestamp'],
                        'entry_index': position['entry_index'],
                        'exit_index': i,
                        'qty': position['qty'],
                        'pnl': pnl,
                        'pnl_percent': pnl_percent,
                        'exit_reason': exit_reason
                    })
                    
                    position = None
            
            # Track equity
            if position is not None:
                if position['type'] == 'long':
                    unrealized_pnl = (price - position['entry_price']) * position['qty']
                else:
                    unrealized_pnl = (position['entry_price'] - price) * position['qty']
                equity_curve.append(balance + unrealized_pnl)
            else:
                equity_curve.append(balance)
            
            timestamps.append(current_candle['timestamp'])
        
        # Calculate metrics
        print("📊 Calculating performance metrics...")
        metrics = self._calculate_backtest_metrics(trades, equity_curve, initial_balance)
        
        return {
            'symbol': symbol,
            'timeframe': timeframe,
            'period_days': days,
            'initial_balance': initial_balance,
            'final_balance': balance,
            'trades': trades,
            'equity_curve': equity_curve,
            'timestamps': timestamps,
            'price_data': df,
            'signals_buy': signals_buy,
            'signals_sell': signals_sell,
            'metrics': metrics
        }
    
    def _calculate_candles_needed(self, timeframe: str, days: int) -> int:
        """Calculate number of candles needed for given days"""
        timeframe_minutes = {
            '1m': 1, '3m': 3, '5m': 5, '15m': 15, '30m': 30,
            '1h': 60, '2h': 120, '4h': 240, '1d': 1440
        }
        
        minutes_per_day = 1440
        tf_minutes = timeframe_minutes.get(timeframe, 60)
        candles_per_day = minutes_per_day / tf_minutes
        
        return int(candles_per_day * days)
    
    def _generate_backtest_signal(self, df: pd.DataFrame, strategy: TradingStrategy) -> Dict:
        """Generate trading signal based on indicators"""
        latest = df.iloc[-1]
        
        # Simple signal logic (customize based on your strategy)
        signals = []
        
        # RSI
        if 'rsi' in df.columns and strategy.indicators['rsi'].enabled:
            rsi = latest['rsi']
            oversold = strategy.indicators['rsi'].params.get('oversold', 30)
            overbought = strategy.indicators['rsi'].params.get('overbought', 70)
            
            if rsi < oversold:
                signals.append('buy')
            elif rsi > overbought:
                signals.append('sell')
        
        # EMA Crossover
        if 'ema_fast' in df.columns and 'ema_slow' in df.columns and strategy.indicators['ema'].enabled:
            if latest['ema_fast'] > latest['ema_slow'] and df.iloc[-2]['ema_fast'] <= df.iloc[-2]['ema_slow']:
                signals.append('buy')
            elif latest['ema_fast'] < latest['ema_slow'] and df.iloc[-2]['ema_fast'] >= df.iloc[-2]['ema_slow']:
                signals.append('sell')
        
        # MACD
        if 'macd_hist' in df.columns and strategy.indicators['macd'].enabled:
            if latest['macd_hist'] > 0 and df.iloc[-2]['macd_hist'] <= 0:
                signals.append('buy')
            elif latest['macd_hist'] < 0 and df.iloc[-2]['macd_hist'] >= 0:
                signals.append('sell')
        
        # Determine final signal
        buy_count = signals.count('buy')
        sell_count = signals.count('sell')
        
        if buy_count > sell_count:
            return {'action': 'buy', 'confidence': (buy_count / len(signals)) * 100 if signals else 0}
        elif sell_count > buy_count:
            return {'action': 'sell', 'confidence': (sell_count / len(signals)) * 100 if signals else 0}
        else:
            return {'action': 'hold', 'confidence': 0}
    
    def _calculate_backtest_metrics(self, trades: List[Dict], 
                                     equity_curve: List[float], 
                                     initial_balance: float) -> Dict:
        """Calculate comprehensive backtest metrics"""
        
        if not trades:
            return {
                'total_trades': 0,
                'win_rate': 0,
                'total_return': 0,
                'sharpe_ratio': 0,
                'max_drawdown': 0
            }
        
        # Basic metrics
        winning_trades = [t for t in trades if t['pnl'] > 0]
        losing_trades = [t for t in trades if t['pnl'] <= 0]
        
        total_trades = len(trades)
        win_rate = (len(winning_trades) / total_trades) * 100
        
        total_pnl = sum(t['pnl'] for t in trades)
        total_return = (total_pnl / initial_balance) * 100
        
        avg_win = np.mean([t['pnl'] for t in winning_trades]) if winning_trades else 0
        avg_loss = np.mean([t['pnl'] for t in losing_trades]) if losing_trades else 0
        profit_factor = abs(avg_win * len(winning_trades) / (avg_loss * len(losing_trades))) if losing_trades and avg_loss != 0 else 0
        
        # Sharpe Ratio
        returns = np.diff(equity_curve) / equity_curve[:-1]
        sharpe_ratio = (np.mean(returns) / np.std(returns)) * np.sqrt(252) if np.std(returns) > 0 else 0
        
        # Max Drawdown
        peak = equity_curve[0]
        max_dd = 0
        for value in equity_curve:
            if value > peak:
                peak = value
            dd = ((peak - value) / peak) * 100
            if dd > max_dd:
                max_dd = dd
        
        # Trade duration
        trade_durations = []
        for t in trades:
            duration = (t['exit_time'] - t['entry_time']).total_seconds() / 3600  # hours
            trade_durations.append(duration)
        
        avg_trade_duration = np.mean(trade_durations) if trade_durations else 0
        
        return {
            'total_trades': total_trades,
            'winning_trades': len(winning_trades),
            'losing_trades': len(losing_trades),
            'win_rate': win_rate,
            'total_return': total_return,
            'total_pnl': total_pnl,
            'avg_win': avg_win,
            'avg_loss': avg_loss,
            'profit_factor': profit_factor,
            'sharpe_ratio': sharpe_ratio,
            'max_drawdown': max_dd,
            'avg_trade_duration_hours': avg_trade_duration
        }
    
    def create_backtest_chart(self, results: Dict, strategy: TradingStrategy) -> str:
        """Create comprehensive backtest visualization"""
        
        if 'error' in results:
            return None
        
        # Create figure with subplots
        fig = plt.figure(figsize=(20, 14))
        gs = GridSpec(4, 2, figure=fig, hspace=0.3, wspace=0.3)
        
        # 1. Price Chart with Trade Markers
        ax1 = fig.add_subplot(gs[0, :])
        df = results['price_data']
        
        # Plot price
        ax1.plot(df['timestamp'], df['close'], color='#00d4ff', linewidth=1.5, label='Price', alpha=0.8)
        
        # Plot EMAs if available
        if 'ema_fast' in df.columns:
            ax1.plot(df['timestamp'], df['ema_fast'], color='#00ff88', linewidth=1, label='EMA Fast', alpha=0.6)
        if 'ema_slow' in df.columns:
            ax1.plot(df['timestamp'], df['ema_slow'], color='#ff6b6b', linewidth=1, label='EMA Slow', alpha=0.6)
        
        # Mark trades
        for trade in results['trades']:
            entry_idx = trade['entry_index']
            exit_idx = trade['exit_index']
            
            if trade['pnl'] > 0:
                # Winning trade - green
                color = '#00ff88'
                marker_entry = '^'
                marker_exit = 'v'
            else:
                # Losing trade - red
                color = '#ff4444'
                marker_entry = 'v'
                marker_exit = '^'
            
            # Entry marker
            ax1.scatter(df.iloc[entry_idx]['timestamp'], df.iloc[entry_idx]['close'], 
                       color=color, marker=marker_entry, s=100, zorder=5, edgecolors='white', linewidth=1)
            
            # Exit marker
            ax1.scatter(df.iloc[exit_idx]['timestamp'], df.iloc[exit_idx]['close'], 
                       color=color, marker=marker_exit, s=100, zorder=5, edgecolors='white', linewidth=1)
            
            # Connect entry and exit
            ax1.plot([df.iloc[entry_idx]['timestamp'], df.iloc[exit_idx]['timestamp']],
                    [df.iloc[entry_idx]['close'], df.iloc[exit_idx]['close']],
                    color=color, linestyle='--', alpha=0.3, linewidth=1)
        
        ax1.set_title(f'📈 {results["symbol"]} Price Chart with Trades', fontsize=16, fontweight='bold', color='white')
        ax1.set_xlabel('Date', fontsize=12)
        ax1.set_ylabel('Price (USDT)', fontsize=12)
        ax1.legend(loc='upper left', fontsize=10)
        ax1.grid(True, alpha=0.3)
        
        # 2. Equity Curve
        ax2 = fig.add_subplot(gs[1, :])
        ax2.plot(results['timestamps'], results['equity_curve'], color='#ffd700', linewidth=2, label='Equity')
        ax2.axhline(y=results['initial_balance'], color='#888888', linestyle='--', alpha=0.5, label='Initial Balance')
        ax2.fill_between(results['timestamps'], results['equity_curve'], results['initial_balance'], 
                         where=[e > results['initial_balance'] for e in results['equity_curve']], 
                         color='#00ff88', alpha=0.2)
        ax2.fill_between(results['timestamps'], results['equity_curve'], results['initial_balance'], 
                         where=[e < results['initial_balance'] for e in results['equity_curve']], 
                         color='#ff4444', alpha=0.2)
        
        ax2.set_title(f'💰 Equity Curve (${results["initial_balance"]:,.0f} → ${results["final_balance"]:,.2f})', 
                     fontsize=16, fontweight='bold', color='white')
        ax2.set_xlabel('Date', fontsize=12)
        ax2.set_ylabel('Balance (USDT)', fontsize=12)
        ax2.legend(loc='upper left', fontsize=10)
        ax2.grid(True, alpha=0.3)
        
        # 3. Trade PnL Distribution
        ax3 = fig.add_subplot(gs[2, 0])
        if results['trades']:
            pnls = [t['pnl'] for t in results['trades']]
            colors = ['#00ff88' if p > 0 else '#ff4444' for p in pnls]
            ax3.bar(range(len(pnls)), pnls, color=colors, alpha=0.7, edgecolor='white', linewidth=0.5)
            ax3.axhline(y=0, color='white', linestyle='-', linewidth=1)
            ax3.set_title('📊 Trade PnL Distribution', fontsize=14, fontweight='bold', color='white')
            ax3.set_xlabel('Trade #', fontsize=11)
            ax3.set_ylabel('PnL (USDT)', fontsize=11)
            ax3.grid(True, alpha=0.3, axis='y')
        
        # 4. Win/Loss Pie Chart
        ax4 = fig.add_subplot(gs[2, 1])
        metrics = results['metrics']
        if metrics['total_trades'] > 0:
            sizes = [metrics['winning_trades'], metrics['losing_trades']]
            labels = [f'Wins\n{metrics["winning_trades"]}', f'Losses\n{metrics["losing_trades"]}']
            colors_pie = ['#00ff88', '#ff4444']
            explode = (0.05, 0.05)
            
            ax4.pie(sizes, labels=labels, colors=colors_pie, autopct='%1.1f%%', 
                   startangle=90, explode=explode, textprops={'fontsize': 12, 'color': 'white', 'fontweight': 'bold'})
            ax4.set_title(f'🎯 Win Rate: {metrics["win_rate"]:.1f}%', fontsize=14, fontweight='bold', color='white')
        
        # 5. Performance Metrics Table
        ax5 = fig.add_subplot(gs[3, :])
        ax5.axis('off')
        
        # Create metrics table
        metrics_data = [
            ['Metric', 'Value'],
            ['Total Trades', f"{metrics['total_trades']}"],
            ['Win Rate', f"{metrics['win_rate']:.2f}%"],
            ['Total Return', f"{metrics['total_return']:.2f}%"],
            ['Total PnL', f"${metrics['total_pnl']:,.2f}"],
            ['Avg Win', f"${metrics['avg_win']:,.2f}"],
            ['Avg Loss', f"${metrics['avg_loss']:,.2f}"],
            ['Profit Factor', f"{metrics['profit_factor']:.2f}"],
            ['Sharpe Ratio', f"{metrics['sharpe_ratio']:.2f}"],
            ['Max Drawdown', f"{metrics['max_drawdown']:.2f}%"],
            ['Avg Trade Duration', f"{metrics['avg_trade_duration_hours']:.1f} hours"],
        ]
        
        table = ax5.table(cellText=metrics_data, cellLoc='left', loc='center',
                         colWidths=[0.3, 0.3])
        table.auto_set_font_size(False)
        table.set_fontsize(11)
        table.scale(1, 2)
        
        # Style the table
        for i, cell in table.get_celld().items():
            if i[0] == 0:  # Header row
                cell.set_facecolor('#00d4ff')
                cell.set_text_props(weight='bold', color='black')
            else:
                cell.set_facecolor('#1a1d23')
                cell.set_text_props(color='white')
            cell.set_edgecolor('white')
            cell.set_linewidth(1)
        
        # Add title
        fig.suptitle(f'🔬 Backtest Report: {strategy.name} | {results["symbol"]} | {results["period_days"]} Days', 
                    fontsize=20, fontweight='bold', color='white', y=0.98)
        
        # Save figure
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'backtest_{strategy.name}_{results["symbol"]}_{timestamp}.png'
        filepath = os.path.join(os.getcwd(), filename)
        
        plt.savefig(filepath, dpi=150, bbox_inches='tight', facecolor='#0e1117')
        plt.close()
        
        return filepath
    
    def display_backtest_results(self, results: Dict):
        """Display text summary of backtest results"""
        
        if 'error' in results:
            print(f"\n❌ Backtest Error: {results['error']}")
            return
        
        metrics = results['metrics']
        
        print(f"\n{'='*70}")
        print(f"📊 BACKTEST RESULTS SUMMARY")
        print(f"{'='*70}")
        
        print(f"\n💰 Performance:")
        print(f"   Initial Balance: ${results['initial_balance']:,.2f}")
        print(f"   Final Balance: ${results['final_balance']:,.2f}")
        print(f"   Total Return: {metrics['total_return']:.2f}%")
        print(f"   Total PnL: ${metrics['total_pnl']:,.2f}")
        
        print(f"\n📈 Trade Statistics:")
        print(f"   Total Trades: {metrics['total_trades']}")
        print(f"   Win Rate: {metrics['win_rate']:.2f}%")
        print(f"   Profit Factor: {metrics['profit_factor']:.2f}")
        
        print(f"\n📊 Risk Metrics:")
        print(f"   Sharpe Ratio: {metrics['sharpe_ratio']:.2f}")
        print(f"   Max Drawdown: {metrics['max_drawdown']:.2f}%")
        
        print(f"\n{'='*70}")
        
        # Assessment
        print("\n🎯 Strategy Assessment:")
        if metrics['win_rate'] >= 55 and metrics['sharpe_ratio'] >= 1.5:
            print("   ✅ EXCELLENT - Strong performance with good risk-adjusted returns")
        elif metrics['win_rate'] >= 50 and metrics['sharpe_ratio'] >= 1.0:
            print("   ✅ GOOD - Acceptable performance")
        elif metrics['win_rate'] >= 45:
            print("   ⚠️  AVERAGE - Consider optimization")
        else:
            print("   ❌ POOR - Strategy needs significant improvement")
    
    # ============================================
    # STRATEGY MANAGEMENT
    # ============================================
    
    def create_strategy_interactive(self) -> TradingStrategy:
        """Interactive strategy builder with all features"""
        print(f"\n{'='*70}")
        print("🛠️  ADVANCED STRATEGY BUILDER")
        print(f"{'='*70}\n")
        
        name = input("Strategy Name: ").strip()
        
        # 1. Symbols
        print("\n📊 1. Trading Symbols")
        symbols_input = input("Enter symbols (comma-separated, e.g., BTCUSDT,ETHUSDT): ").strip()
        symbols = [s.strip().upper() for s in symbols_input.split(",")]
        
        # 2. Timeframes
        print("\n⏰ 2. Timeframes (Multi-timeframe Analysis)")
        print("Available: 1m, 3m, 5m, 15m, 30m, 1h, 2h, 4h, 1d")
        timeframes_input = input("Enter timeframes (comma-separated, default 5m): ").strip() or "5m"
        timeframes = [tf.strip() for tf in timeframes_input.split(",")]
        
        # 3. Position & Risk
        print("\n💼 3. Position & Risk Management")
        position_size = float(input("Position size (% of balance, default 1.0): ") or "1.0")
        max_positions = int(input("Max simultaneous positions (default 3): ") or "3")
        stop_loss = float(input("Stop Loss % (default 2.0): ") or "2.0")
        take_profit = float(input("Take Profit % (default 5.0): ") or "5.0")
        max_daily_loss = float(input("Max daily loss % (default 5.0): ") or "5.0")
        
        # 4. Order Type
        print("\n📝 4. Order Type")
        print("1. Market (instant)")
        print("2. Limit (specific price)")
        print("3. Iceberg (hidden large orders)")
        print("4. TWAP (time-weighted)")
        order_choice = input("Choose (1-4, default 1): ").strip() or "1"
        order_type_map = {"1": "market", "2": "limit", "3": "iceberg", "4": "twap"}
        order_type = order_type_map.get(order_choice, "market")
        
        # 5. Technical Indicators
        print("\n📈 5. Technical Indicators")
        use_indicators = input("Configure indicators? (y/n, default y): ").lower() != 'n'
        
        indicators = TradingStrategy("temp").indicators if use_indicators else {}
        
        if use_indicators:
            print("  Enable RSI? (y/n): ", end="")
            indicators['rsi'].enabled = input().lower() == 'y'
            print("  Enable MACD? (y/n): ", end="")
            indicators['macd'].enabled = input().lower() == 'y'
            print("  Enable EMA? (y/n): ", end="")
            indicators['ema'].enabled = input().lower() == 'y'
            print("  Enable Bollinger Bands? (y/n): ", end="")
            indicators['bbands'].enabled = input().lower() == 'y'
        
        # 6. Order Book Analysis
        print("\n📚 6. Order Book Analysis")
        use_order_book = input("Enable order book liquidity checks? (y/n): ").lower() == 'y'
        min_liquidity = float(input("Min liquidity (USDT, default 10000): ") or "10000") if use_order_book else 10000
        
        # 7. Correlation Analysis
        print("\n🔗 7. Correlation Analysis")
        correlation_threshold = float(input("Max correlation threshold (0-1, default 0.7): ") or "0.7")
        
        # 8. Strategy Optimization
        print("\n🔬 8. Strategy Optimization")
        optimize = input("Enable parameter optimization? (y/n): ").lower() == 'y'
        
        # 9. Auto-trading
        print("\n🤖 9. Autonomous Trading")
        auto_trade = input("Enable auto-trading? (y/n): ").lower() == 'y'
        check_interval = int(input("Check interval (seconds, default 60): ") or "60") if auto_trade else 60
        
        # Create strategy
        strategy = TradingStrategy(
            name=name,
            symbols=symbols,
            timeframes=timeframes,
            position_size_percent=position_size,
            max_positions=max_positions,
            stop_loss_percent=stop_loss,
            take_profit_percent=take_profit,
            max_daily_loss_percent=max_daily_loss,
            order_type=order_type,
            indicators=indicators,
            use_order_book=use_order_book,
            min_liquidity_usdt=min_liquidity,
            correlation_threshold=correlation_threshold,
            optimize=optimize,
            auto_trade=auto_trade,
            check_interval=check_interval,
            bot_id=self.bot_id
        )
        
        self.strategies[name] = strategy
        
        # Save to database
        strategy_id = self.db.save_strategy(strategy)
        
        print(f"\n✅ Strategy '{name}' created successfully!")
        print(f"Strategy ID: {strategy_id}")
        
        self.display_strategy(strategy)
        
        # Optimization
        if optimize:
            print("\nRunning optimization...")
            self.optimize_strategy(strategy)
        
        return strategy
    
    def display_strategy(self, strategy: TradingStrategy):
        """Display comprehensive strategy details"""
        print(f"\n{'='*70}")
        print(f"📋 STRATEGY: {strategy.name}")
        print(f"{'='*70}")
        print(f"Bot ID: {strategy.bot_id}")
        print(f"Created: {strategy.created_at}")
        print(f"\n🎯 Trading Configuration:")
        print(f"  Symbols: {', '.join(strategy.symbols)}")
        print(f"  Timeframes: {', '.join(strategy.timeframes)}")
        print(f"  Order Type: {strategy.order_type.upper()}")
        print(f"\n💰 Position Management:")
        print(f"  Size: {strategy.position_size_percent}% per trade")
        print(f"  Max Positions: {strategy.max_positions}")
        print(f"  Stop Loss: {strategy.stop_loss_percent}%")
        print(f"  Take Profit: {strategy.take_profit_percent}%")
        print(f"  Max Daily Loss: {strategy.max_daily_loss_percent}%")
        print(f"\n📊 Technical Analysis:")
        enabled_indicators = [name for name, ind in strategy.indicators.items() if ind.enabled]
        print(f"  Enabled: {', '.join(enabled_indicators) if enabled_indicators else 'None'}")
        print(f"\n🔧 Advanced Features:")
        print(f"  Order Book Analysis: {'✅' if strategy.use_order_book else '❌'}")
        print(f"  Correlation Check: {'✅' if strategy.correlation_threshold < 1.0 else '❌'}")
        print(f"  Optimization: {'✅' if strategy.optimize else '❌'}")
        print(f"  Auto-Trading: {'✅' if strategy.auto_trade else '❌'}")
        print(f"{'='*70}")
    
    def optimize_strategy(self, strategy: TradingStrategy):
        """Run strategy optimization"""
        print("\n🔬 Optimizing strategy parameters...")
        
        # Get historical data
        symbol = strategy.symbols[0]
        df = self.get_historical_data(symbol, '1h', 500)
        
        if df.empty:
            print("❌ No historical data available")
            return
        
        # Define parameter ranges
        param_ranges = {
            'rsi_period': [10, 14, 20],
            'stop_loss': [1.5, 2.0, 3.0],
            'take_profit': [4.0, 5.0, 6.0]
        }
        
        results = self.optimizer.optimize_parameters(strategy, df, param_ranges)
        
        print(f"\n✅ Optimization Results:")
        print(f"  Best Sharpe Ratio: {results['best_sharpe']:.2f}")
        print(f"  Best Parameters: {results['best_params']}")
    
    # ============================================
    # TRADING EXECUTION
    # ============================================
    
    def run_strategy(self, strategy: TradingStrategy):
        """Run strategy with all advanced features"""
        print(f"\n{'='*70}")
        print(f"🚀 STARTING STRATEGY: {strategy.name}")
        print(f"{'='*70}\n")
        
        if not strategy.auto_trade:
            print("⚠️  Auto-trading disabled for this strategy")
            return
        
        # Initialize WebSocket for real-time data
        ws_manager = WebSocketManager(strategy.symbols)
        ws_manager.start()
        self.ws_managers[strategy.name] = ws_manager
        
        # Update bot status
        self.db.update_bot_status(self.bot_id, 'trading')
        
        print(f"⏰ Checking signals every {strategy.check_interval}s")
        print("Press Ctrl+C to stop\n")
        
        cycle = 0
        daily_trades = 0
        daily_pnl = 0.0
        
        try:
            while self.is_running:
                cycle += 1
                print(f"\n{'─'*70}")
                print(f"[{datetime.now().strftime('%H:%M:%S')}] Cycle #{cycle}")
                print(f"{'─'*70}")
                
                # Check each symbol
                for symbol in strategy.symbols:
                    print(f"\n🔍 Analyzing {symbol}...")
                    
                    # Get multi-timeframe data
                    mtf_data = self.get_multi_timeframe_data(symbol, strategy.timeframes)
                    
                    if not mtf_data:
                        print(f"  ⚠️  No data available")
                        continue
                    
                    # Technical analysis
                    mtf_analysis = TechnicalAnalyzer.analyze_multi_timeframe(mtf_data, strategy.indicators)
                    
                    print(f"  Multi-TF Confluence: {mtf_analysis['confluence']['alignment']}")
                    
                    # Order book analysis
                    if strategy.use_order_book:
                        liquidity = self.order_book_analyzer.analyze_liquidity(symbol, strategy.min_liquidity_usdt)
                        print(f"  Liquidity: {liquidity['signal']} (Spread: {liquidity['spread_percent']:.3f}%)")
                        
                        if not liquidity['sufficient']:
                            print(f"  ⚠️  Insufficient liquidity, skipping")
                            continue
                    
                    # Correlation check
                    positions = self.get_positions()
                    if positions and strategy.correlation_threshold < 1.0:
                        existing_symbols = [p['symbol'] for p in positions]
                        corr_check = CorrelationAnalyzer.check_correlation_risk(
                            existing_symbols, symbol, self.session, strategy.correlation_threshold
                        )
                        
                        if not corr_check['safe_to_trade']:
                            print(f"  ⚠️  High correlation with existing positions")
                            continue
                    
                    # Get AI signal
                    signal = self.ask_ai_for_signal(symbol, strategy, mtf_analysis)
                    
                    print(f"  📊 Signal: {signal['action'].upper()}")
                    print(f"  🎯 Confidence: {signal.get('confidence', 0)}%")
                    
                    # Execute trade
                    if signal['action'] in ['buy', 'sell'] and signal.get('confidence', 0) >= 60:
                        self.execute_trade(symbol, signal, strategy)
                        daily_trades += 1
                    
                    time.sleep(2)
                
                # Update status
                balance = self.get_account_balance()
                positions = self.get_positions()
                
                print(f"\n📊 Status: Balance ${balance:.2f} | Positions: {len(positions)} | Trades: {daily_trades}")
                
                # Check daily loss limit
                if daily_pnl < -strategy.max_daily_loss_percent:
                    print(f"\n🛑 Daily loss limit reached! Stopping trading.")
                    break
                
                time.sleep(strategy.check_interval)
                
        except KeyboardInterrupt:
            print("\n\n🛑 Strategy stopped by user")
        finally:
            ws_manager.stop()
            self.db.update_bot_status(self.bot_id, 'stopped', balance)
    
    def ask_ai_for_signal(self, symbol: str, strategy: TradingStrategy, mtf_analysis: Dict) -> Dict:
        """Get trading signal from AI (Natural Language or Gemini)"""
        
        # Check if strategy has natural language description
        has_nl_strategy = hasattr(strategy, 'parsed_nl_strategy')
        
        if has_nl_strategy and self.nl_parser:
            # Use Natural Language AI for signal generation
            parsed = strategy.parsed_nl_strategy
            
            market_data = {
                'symbol': symbol,
                'multi_timeframe_analysis': mtf_analysis,
                'strategy_name': strategy.name,
                'entry_conditions': strategy.entry_conditions,
                'exit_conditions': strategy.exit_conditions
            }
            
            signal = self.nl_parser.get_trading_advice(symbol, parsed, market_data)
            return signal
        
        elif self.trading_assistant:
            # Use ChatModel's TradingAssistant for signal generation
            async def _get_ai_signal():
                # Build comprehensive context
                context = f"""
Symbol: {symbol}
Strategy: {strategy.name}
Order Type: {strategy.order_type}

Multi-Timeframe Analysis:
{json.dumps(mtf_analysis, indent=2)}

Risk Parameters:
- Stop Loss: {strategy.stop_loss_percent}%
- Take Profit: {strategy.take_profit_percent}%
- Max Positions: {strategy.max_positions}

Current Positions: {len(self.get_positions())}
"""
                prompt = f"You are a professional crypto trading AI. Analyze and provide trading signals in JSON format only.\n\n{context}\n\nProvide signal in JSON: {{\"action\": \"buy\"|\"sell\"|\"hold\", \"confidence\": 0-100, \"reason\": \"...\"}}"
                
                # Use the AI client directly from the assistant to get JSON response
                response_text = await self.trading_assistant.ai._generate_content(prompt)
                return response_text

            try:
                response_text = asyncio.run(_get_ai_signal())
                # Clean up response to ensure valid JSON
                content = response_text.strip().replace("```json", "").replace("```", "").strip()
                return json.loads(content)
            except Exception as e:
                return {'action': 'hold', 'confidence': 0, 'reason': f'ChatModel error: {str(e)}'}

        else:
            # Fallback to Gemini API
            if not self.gemini_api_key:
                return {'action': 'hold', 'confidence': 0, 'reason': 'AI not configured'}
            
            try:
                # Build comprehensive context
                context = f"""
Symbol: {symbol}
Strategy: {strategy.name}
Order Type: {strategy.order_type}

Multi-Timeframe Analysis:
{json.dumps(mtf_analysis, indent=2)}

Risk Parameters:
- Stop Loss: {strategy.stop_loss_percent}%
- Take Profit: {strategy.take_profit_percent}%
- Max Positions: {strategy.max_positions}

Current Positions: {len(self.get_positions())}
"""
                
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.gemini_model}:generateContent?key={self.gemini_api_key}"
                headers = {"Content-Type": "application/json"}
                
                prompt = f"You are a professional crypto trading AI. Analyze and provide trading signals in JSON format only.\n\n{context}\n\nProvide signal in JSON: {{\"action\": \"buy\"|\"sell\"|\"hold\", \"confidence\": 0-100, \"reason\": \"...\"}}"
                
                data = {
                    "contents": [{
                        "parts": [{"text": prompt}]
                    }],
                    "generationConfig": {
                        "temperature": 0.3,
                        "responseMimeType": "application/json"
                    }
                }
                
                response = requests.post(url, headers=headers, json=data, timeout=30)
                
                if response.status_code == 200:
                    result = response.json()
                    if 'candidates' in result and result['candidates']:
                        content = result['candidates'][0]['content']['parts'][0]['text']
                        content = content.strip().replace("```json", "").replace("```", "").strip()
                        return json.loads(content)
                    else:
                         return {'action': 'hold', 'confidence': 0, 'reason': 'No candidates returned from AI'}
                else:
                    try:
                        error_msg = response.json().get('error', {}).get('message', response.text)
                    except Exception:
                        error_msg = f"Status {response.status_code}"
                    return {'action': 'hold', 'confidence': 0, 'reason': f'API error: {error_msg}'}
                    
            except Exception as e:
                return {'action': 'hold', 'confidence': 0, 'reason': str(e)}
    
    def execute_trade(self, symbol: str, signal: Dict, strategy: TradingStrategy):
        """Execute trade using configured order type"""
        action = signal['action']
        balance = self.get_account_balance()
        position_value = balance * (strategy.position_size_percent / 100)
        
        # Get current price
        ticker = self.session.get_tickers(category="linear", symbol=symbol)
        price = float(ticker['result']['list'][0]['lastPrice'])
        qty = round(position_value / price, 4)
        
        side = "Buy" if action == 'buy' else "Sell"
        
        print(f"\n💰 EXECUTING {side.upper()}: {symbol}")
        print(f"   Qty: {qty} | Price: ${price:.2f} | Type: {strategy.order_type}")
        
        try:
            result = None
            
            if strategy.order_type == "market":
                result = self.session.place_order(
                    category="linear",
                    symbol=symbol,
                    side=side,
                    orderType="Market",
                    qty=str(qty),
                    stopLoss=str(price * (1 - strategy.stop_loss_percent/100) if side=="Buy" else price * (1 + strategy.stop_loss_percent/100)),
                    takeProfit=str(price * (1 + strategy.take_profit_percent/100) if side=="Buy" else price * (1 - strategy.take_profit_percent/100))
                )
            
            elif strategy.order_type == "limit":
                limit_price = price * 0.999 if side == "Buy" else price * 1.001
                result = self.order_executor.execute_limit_order(symbol, side, qty, limit_price)
            
            elif strategy.order_type == "iceberg":
                result = self.order_executor.execute_iceberg_order(symbol, side, qty, strategy.iceberg_visible_qty_percent)
            
            elif strategy.order_type == "twap":
                result = self.order_executor.execute_twap_order(symbol, side, qty, strategy.twap_duration_minutes, strategy.twap_num_orders)
            
            if result:
                # Save to database
                trade_id = f"trade_{int(time.time())}_{np.random.randint(1000,9999)}"
                self.db.save_trade({
                    'trade_id': trade_id,
                    'bot_id': self.bot_id,
                    'symbol': symbol,
                    'side': side,
                    'order_type': strategy.order_type,
                    'quantity': qty,
                    'entry_price': price,
                    'exit_price': None,
                    'stop_loss': price * (1 - strategy.stop_loss_percent/100) if side=="Buy" else price * (1 + strategy.stop_loss_percent/100),
                    'take_profit': price * (1 + strategy.take_profit_percent/100) if side=="Buy" else price * (1 - strategy.take_profit_percent/100),
                    'pnl': None,
                    'pnl_percent': None,
                    'opened_at': datetime.now().isoformat(),
                    'closed_at': None,
                    'status': 'open',
                    'confidence': signal.get('confidence'),
                    'reason': signal.get('reason')
                })
                
                print("✅ Trade executed successfully!")
                
        except Exception as e:
            print(f"❌ Trade execution failed: {e}")
    
    # ============================================
    # BOT MANAGEMENT
    # ============================================
    
    def start_strategy_thread(self, strategy: TradingStrategy):
        """Start strategy in separate thread"""
        thread = threading.Thread(target=self.run_strategy, args=(strategy,), daemon=True)
        thread.start()
        self.active_bots[strategy.name] = thread
        print(f"✅ Strategy '{strategy.name}' started in background")
    
    def list_all_bots(self):
        """Display all registered bots and their performance"""
        bots = self.db.get_all_bots()
        
        print(f"\n{'='*70}")
        print(f"🤖 ALL TRADING BOTS ({len(bots)} total)")
        print(f"{'='*70}\n")
        
        if not bots:
            print("❌ No bots registered yet")
            return
        
        for i, bot in enumerate(bots, 1):
            print(f"{i}. Bot ID: {bot['bot_id']}")
            print(f"   Strategy: {bot['strategy_name']}")
            print(f"   Status: {bot['status'].upper()}")
            print(f"   Account: {bot['account_type']}")
            print(f"   Balance: ${bot['current_balance']:.2f} (Initial: ${bot['initial_balance']:.2f})")
            print(f"   Trades: {bot['total_trades']} (Win Rate: {(bot['winning_trades']/bot['total_trades']*100 if bot['total_trades']>0 else 0):.1f}%)")
            print(f"   Total PnL: ${bot['total_pnl']:.2f}")
            print(f"   Created: {bot['created_at']}")
            print(f"   Last Updated: {bot['last_updated']}")
            print()
    
    def view_bot_performance(self, bot_id: str):
        """View detailed performance for specific bot"""
        trades = self.db.get_bot_trades(bot_id, limit=50)
        
        print(f"\n{'='*70}")
        print(f"📊 BOT PERFORMANCE: {bot_id}")
        print(f"{'='*70}\n")
        
        if not trades:
            print("❌ No trades found for this bot")
            return
        
        # Calculate metrics
        closed_trades = [t for t in trades if t['status'] == 'closed' and t['pnl'] is not None]
        
        if closed_trades:
            total_pnl = sum(t['pnl'] for t in closed_trades)
            winning_trades = [t for t in closed_trades if t['pnl'] > 0]
            win_rate = (len(winning_trades) / len(closed_trades)) * 100
            avg_win = np.mean([t['pnl'] for t in winning_trades]) if winning_trades else 0
            losing_trades = [t for t in closed_trades if t['pnl'] <= 0]
            avg_loss = np.mean([t['pnl'] for t in losing_trades]) if losing_trades else 0
            
            print(f"📈 Performance Metrics:")
            print(f"   Total Trades: {len(trades)}")
            print(f"   Closed: {len(closed_trades)} | Open: {len(trades) - len(closed_trades)}")
            print(f"   Win Rate: {win_rate:.1f}%")
            print(f"   Total PnL: ${total_pnl:.2f}")
            print(f"   Avg Win: ${avg_win:.2f}")
            print(f"   Avg Loss: ${avg_loss:.2f}")
            print(f"   Profit Factor: {abs(avg_win/avg_loss) if avg_loss != 0 else 0:.2f}")
        
        print(f"\n📋 Recent Trades (Last 10):")
        for i, trade in enumerate(trades[:10], 1):
            status_emoji = "✅" if trade['pnl'] and trade['pnl'] > 0 else "❌" if trade['pnl'] and trade['pnl'] < 0 else "⏳"
            print(f"\n{i}. {status_emoji} {trade['symbol']} - {trade['side']}")
            print(f"   Opened: {trade['opened_at']}")
            print(f"   Entry: ${trade['entry_price']:.2f}")
            if trade['exit_price']:
                print(f"   Exit: ${trade['exit_price']:.2f}")
            if trade['pnl']:
                print(f"   PnL: ${trade['pnl']:.2f} ({trade['pnl_percent']:.2f}%)")
            print(f"   Status: {trade['status'].upper()}")
    
    # ============================================
    # MENU SYSTEM
    # ============================================
    
    def show_menu(self):
        """Main menu system"""
        while True:
            print(f"\n{'='*70}")
            print(f"🤖 ADVANCED AI TRADING BOT - {self.account_type}")
            print(f"{'='*70}")
            print(f"Bot ID: {self.bot_id}")
            print(f"Balance: ${self.get_account_balance():.2f} USDT")
            print(f"{'='*70}\n")
            
            print("📋 STRATEGY MANAGEMENT")
            print("  1. Create Strategy (Natural Language) 🧠 NEW!")
            print("  2. Create Strategy (Traditional Menu)")
            print("  3. Load Strategy from Database")
# ... rest of menu ...
            print("  3. View All Strategies")
            print("  4. Start Strategy (Single)")
            print("  5. Start Multiple Strategies (Concurrent)")
            
            print("\n🤖 BOT MANAGEMENT")
            print("  6. View All Bots")
            print("  7. View Bot Performance")
            print("  8. Stop All Bots")
            
            print("\n📊 ANALYSIS & TOOLS")
            print("  9. Market Analysis")
            print("  10. Correlation Matrix")
            print("  11. Order Book Analysis")
            print("  12. Backtest Strategy")
            
            print("\n💬 AI ASSISTANT")
            print("  13. Chat with AI")
            
            print("\n⚙️  SYSTEM")
            print("  14. View Positions & Balance")
            print("  15. Manual Trade")
            print("  16. Settings")
            print("  17. Exit")
            
            choice = input("\n👉 Choose option (1-17): ").strip()
            
            try:
                if choice == "1a":
                    # Natural Language Strategy Creation
                    strategy = self.create_strategy_from_natural_language()
                    if strategy and strategy.auto_trade:
                        start = input("\n▶️  Start trading now? (y/n): ").lower()
                        if start == 'y':
                            self.start_strategy_thread(strategy)
                
                elif choice == "1b":
    # Traditional menu-driven creation
                    strategy = self.create_strategy_interactive()
                    if strategy and strategy.auto_trade:
                        start = input("\n▶️  Start trading now? (y/n): ").lower()
                        if start == 'y':
                            self.start_strategy_thread(strategy)

                elif choice == "2":
                    print("⚠️  Feature coming soon - Load from database")
                
                elif choice == "3":
                    self.view_all_strategies()
                
                elif choice == "4":
                    self.start_single_strategy()
                
                elif choice == "5":
                    self.start_multiple_strategies()
                
                elif choice == "6":
                    self.list_all_bots()
                
                elif choice == "7":
                    bot_id = input("Enter Bot ID: ").strip()
                    self.view_bot_performance(bot_id)
                
                elif choice == "8":
                    self.stop_all_bots()
                
                elif choice == "9":
                    self.market_analysis_menu()
                
                elif choice == "10":
                    self.show_correlation_matrix()
                
                elif choice == "11":
                    self.order_book_analysis_menu()
                
                elif choice == "12":
                    self.backtest_strategy_menu()
                
                elif choice == "13":
                    self.chat_with_ai()
                
                elif choice == "14":
                    self.show_account_status()
                
                elif choice == "15":
                    self.manual_trade_menu()
                
                elif choice == "16":
                    self.settings_menu()
                
                elif choice == "17":
                    self.shutdown()
                    break
                
                else:
                    print("❌ Invalid option")
                    
            except Exception as e:
                print(f"❌ Error: {e}")
    
    def view_all_strategies(self):
        """Display all loaded strategies"""
        if not self.strategies:
            print("\n❌ No strategies loaded")
            return
        
        print(f"\n{'='*70}")
        print(f"📋 LOADED STRATEGIES ({len(self.strategies)})")
        print(f"{'='*70}\n")
        
        for name, strategy in self.strategies.items():
            self.display_strategy(strategy)
    
    def start_single_strategy(self):
        """Start one strategy"""
        if not self.strategies:
            print("\n❌ No strategies available")
            return
        
        print("\nAvailable strategies:")
        for i, name in enumerate(self.strategies.keys(), 1):
            print(f"  {i}. {name}")
        
        choice = input("\nSelect strategy #: ").strip()
        try:
            idx = int(choice) - 1
            strategy_name = list(self.strategies.keys())[idx]
            self.start_strategy_thread(self.strategies[strategy_name])
        except:
            print("❌ Invalid selection")
    
    def start_multiple_strategies(self):
        """Start multiple strategies concurrently"""
        if not self.strategies:
            print("\n❌ No strategies available")
            return
        
        print("\nAvailable strategies:")
        for i, name in enumerate(self.strategies.keys(), 1):
            print(f"  {i}. {name}")
        
        selection = input("\nSelect strategies (comma-separated numbers): ").strip()
        
        try:
            indices = [int(x.strip()) - 1 for x in selection.split(",")]
            strategy_names = list(self.strategies.keys())
            
            for idx in indices:
                if 0 <= idx < len(strategy_names):
                    strategy = self.strategies[strategy_names[idx]]
                    self.start_strategy_thread(strategy)
            
            print(f"\n✅ Started {len(indices)} strategies concurrently")
            
        except Exception as e:
            print(f"❌ Error: {e}")
    
    def stop_all_bots(self):
        """Stop all running bots"""
        confirm = input("⚠️  Stop all running bots? (y/n): ").lower()
        if confirm == 'y':
            self.is_running = False
            print("🛑 Stopping all bots...")
            time.sleep(2)
            print("✅ All bots stopped")
    
    def market_analysis_menu(self):
        """Market analysis tools"""
        symbol = input("\nEnter symbol (e.g., BTCUSDT): ").strip().upper()
        
        print(f"\n📊 Analyzing {symbol}...")
        
        # Get multi-timeframe data
        timeframes = ['5m', '15m', '1h', '4h']
        mtf_data = self.get_multi_timeframe_data(symbol, timeframes, 100)
        
        if not mtf_data:
            print("❌ No data available")
            return
        
        # Analyze
        indicators = TradingStrategy("temp").indicators
        analysis = TechnicalAnalyzer.analyze_multi_timeframe(mtf_data, indicators)
        
        print(f"\n{'='*70}")
        print(f"MULTI-TIMEFRAME ANALYSIS: {symbol}")
        print(f"{'='*70}")
        
        for tf, data in analysis.items():
            if tf != 'confluence':
                print(f"\n{tf.upper()}:")
                print(f"  Price: ${data['price']:.2f}")
                print(f"  RSI: {data.get('rsi', 'N/A')}")
                print(f"  Trend: {data.get('ema_trend', 'N/A')}")
                print(f"  MACD Hist: {data.get('macd_hist', 'N/A')}")
        
        print(f"\n🎯 CONFLUENCE:")
        print(f"  Alignment: {analysis['confluence']['alignment'].upper()}")
        print(f"  Bullish TFs: {analysis['confluence']['bullish_timeframes']}/{len(timeframes)}")
        print(f"  Bearish TFs: {analysis['confluence']['bearish_timeframes']}/{len(timeframes)}")
    
    def show_correlation_matrix(self):
        """Display correlation matrix"""
        symbols_input = input("\nEnter symbols (comma-separated): ").strip()
        symbols = [s.strip().upper() for s in symbols_input.split(",")]
        
        print(f"\n🔗 Calculating correlations...")
        
        corr_matrix = CorrelationAnalyzer.calculate_correlation_matrix(symbols, self.session)
        
        print(f"\n{'='*70}")
        print("CORRELATION MATRIX")
        print(f"{'='*70}\n")
        print(corr_matrix.to_string())
        print(f"\n{'='*70}")
        print("⚠️  Correlations > 0.7 indicate high positive correlation")
        print("⚠️  Correlations < -0.7 indicate high negative correlation")
    
    def order_book_analysis_menu(self):
        """Order book analysis"""
        symbol = input("\nEnter symbol: ").strip().upper()
        
        print(f"\n📚 Analyzing order book for {symbol}...")
        
        liquidity = self.order_book_analyzer.analyze_liquidity(symbol)
        
        print(f"\n{'='*70}")
        print(f"ORDER BOOK ANALYSIS: {symbol}")
        print(f"{'='*70}")
        print(f"\nLiquidity:")
        print(f"  Bid Depth: ${liquidity['bid_depth_usdt']:,.2f}")
        print(f"  Ask Depth: ${liquidity['ask_depth_usdt']:,.2f}")
        print(f"  Spread: {liquidity['spread_percent']:.3f}%")
        print(f"  Imbalance: {liquidity['imbalance']:.3f}")
        print(f"  Signal: {liquidity['signal'].upper()}")
        print(f"  Sufficient: {'✅ Yes' if liquidity['sufficient'] else '❌ No'}")
    
    def chat_with_ai(self):
        """AI chat interface"""
        print(f"\n{'='*70}")
        print("💬 CHAT WITH GEMINI TRADING ASSISTANT")
        print(f"{'='*70}")
        print("\nType 'exit' to return to menu\n")
        
        conversation = []
        
        while True:
            user_input = input("You: ").strip()
            
            if user_input.lower() in ['exit', 'quit', 'back']:
                break
            
            # Get AI response with trading context
            response = self.get_ai_chat_response(user_input, conversation)
            print(f"\n🤖 AI: {response}\n")
            
            conversation.append({"role": "user", "content": user_input})
            conversation.append({"role": "assistant", "content": response})
    
    def get_ai_chat_response(self, message: str, conversation: List[Dict]) -> str:
        if self.trading_assistant:
            # Use ChatModel's TradingAssistant
            async def _chat():
                # We can pass symbol if detected in message, for now we pass None
                response = await self.trading_assistant.chat(user_id="main_bot_user", message=message)
                return response.get('response', 'No response')
            
            try:
                return asyncio.run(_chat())
            except Exception as e:
                return f"❌ ChatModel Error: {e}"
        
        elif not self.gemini_api_key:
            return "⚠️  AI API not configured (OpenRouter or Gemini)"
        
        else:
            # Fallback to original Gemini implementation
            try:
                # Build context
                balance = self.get_account_balance()
                positions = self.get_positions()
                
                context = f"\n\nTrading Context:\n"
                context += f"- Account: {self.account_type}\n"
                context += f"- Balance: ${balance:.2f}\n"
                context += f"- Open Positions: {len(positions)}\n"
                
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.gemini_model}:generateContent?key={self.gemini_api_key}"
                headers = {"Content-Type": "application/json"}
                
                # Convert conversation history to Gemini format
                gemini_history = []
                system_instruction = f"You are a helpful crypto trading assistant. {context}"
                
                for msg in conversation[-10:]:
                    role = "user" if msg['role'] == "user" else "model"
                    gemini_history.append({
                        "role": role,
                        "parts": [{"text": msg['content']}]
                    })
                
                # Add current message
                gemini_history.append({
                    "role": "user",
                    "parts": [{"text": message}]
                })
                
                data = {
                    "contents": gemini_history,
                    "systemInstruction": {
                        "parts": [{"text": system_instruction}]
                    },
                    "generationConfig": {
                        "temperature": 0.7
                    }
                }
                
                response = requests.post(url, headers=headers, json=data, timeout=30)
                
                if response.status_code == 200:
                    return response.json()['candidates'][0]['content']['parts'][0]['text']
                else:
                    try:
                        error_msg = response.json().get('error', {}).get('message', response.text)
                    except Exception:
                        error_msg = str(response.status_code)
                    return f"❌ API Error: {error_msg}"
                    
            except Exception as e:
                return f"❌ Error: {e}"
    
    def show_account_status(self):
        """Display account status"""
        print(f"\n{'='*70}")
        print(f"💰 ACCOUNT STATUS - {self.account_type}")
        print(f"{'='*70}\n")
        
        balance = self.get_account_balance()
        print(f"Balance: ${balance:.2f} USDT")
        
        positions = self.get_positions()
        print(f"\nOpen Positions: {len(positions)}")
        
        if positions:
            total_pnl = 0
            for pos in positions:
                pnl = float(pos['unrealisedPnl'])
                total_pnl += pnl
                
                print(f"\n  {pos['symbol']} - {pos['side']}")
                print(f"    Size: {pos['size']}")
                print(f"    Entry: ${pos['avgPrice']}")
                print(f"    Current: ${pos['markPrice']}")
                print(f"    PnL: ${pnl:.2f}")
            
            print(f"\nTotal Unrealized PnL: ${total_pnl:.2f}")
    
    def manual_trade_menu(self):
        """Manual trading interface"""
        print(f"\n{'='*70}")
        print("📝 MANUAL TRADE")
        print(f"{'='*70}\n")
        
        symbol = input("Symbol (e.g., BTCUSDT): ").strip().upper()
        side = input("Side (Buy/Sell): ").strip().capitalize()
        qty = input("Quantity: ").strip()
        
        print("\nOrder Types:")
        print("1. Market")
        print("2. Limit")
        order_type = input("Choose (1-2): ").strip()
        
        try:
            if order_type == "1":
                result = self.session.place_order(
                    category="linear",
                    symbol=symbol,
                    side=side,
                    orderType="Market",
                    qty=qty
                )
                
                if result['retCode'] == 0:
                    print("\n✅ Market order executed!")
                else:
                    print(f"\n❌ Order failed: {result['retMsg']}")
            
            elif order_type == "2":
                price = input("Limit Price: ").strip()
                result = self.order_executor.execute_limit_order(symbol, side, float(qty), float(price))
                
                if result and result.get('retCode') == 0:
                    print("\n✅ Limit order placed!")
                else:
                    print("\n❌ Order failed")
                    
        except Exception as e:
            print(f"\n❌ Error: {e}")
    
    def settings_menu(self):
        """Settings configuration"""
        print(f"\n{'='*70}")
        print("⚙️  SETTINGS")
        print(f"{'='*70}\n")
        print("1. View API Configuration")
        print("2. Database Path")
        print("3. Trading Mode (Demo/Live)")
        print("4. Back")
        
        choice = input("\nChoose: ").strip()
        
        if choice == "1":
            print(f"\nBybit API: {'Configured' if BYBIT_API_KEY else 'Not Set'}")
            print(f"Gemini API: {'Configured' if GEMINI_API_KEY else 'Not Set'}")
            print(f"Gemini Model: {GEMINI_MODEL}")
        elif choice == "2":
            print(f"\nDatabase: {DB_PATH}")
        elif choice == "3":
            print(f"\nCurrent Mode: {self.account_type}")
            print("⚠️  Change mode by setting USE_DEMO environment variable")
    
    def shutdown(self):
        """Shutdown bot gracefully"""
        print("\n🛑 Shutting down...")
        
        # Stop all strategies
        self.is_running = False
        
        # Stop WebSockets
        for ws in self.ws_managers.values():
            ws.stop()
        
        # Close database
        self.db.close()
        
        print("✅ Shutdown complete. Goodbye!")


def main():
    """Main entry point"""
    print("""
    ╔═══════════════════════════════════════════════════════════════════╗
    ║                                                                   ║
    ║          🚀 ADVANCED AI TRADING BOT v2.0                         ║
    ║                                                                   ║
    ║  Features:                                                        ║
    ║  ✅ Technical Indicators (RSI, MACD, EMA, BBands, ATR, OBV)      ║
    ║  ✅ Multi-timeframe Analysis                                     ║
    ║  ✅ Advanced Order Types (Limit, Iceberg, TWAP)                  ║
    ║  ✅ Order Book Analysis                                          ║
    ║  ✅ Correlation Analysis                                         ║
    ║  ✅ Strategy Optimization                                        ║
    ║  ✅ Backtesting with Visual Charts                               ║
    ║  ✅ WebSocket Real-time Data                                     ║
    ║  ✅ Multi-threading Bot Management                               ║
    ║  ✅ SQLite Database                                              ║
    ║  ✅ AI-Powered Signals (Google Gemini)                           ║
    ║                                                                   ║
    ╚═══════════════════════════════════════════════════════════════════╝
    """)
    
    # Check environment variables
    if not BYBIT_API_KEY or not BYBIT_API_SECRET:
        print("⚠️  MISSING API CREDENTIALS!")
        print("\nPlease set environment variables:")
        print("  export BYBIT_API_KEY='your_key'")
        print("  export BYBIT_API_SECRET='your_secret'")
        print("  export GEMINI_API_KEY='your_gemini_key'")
        print("  export OPENROUTER_API_KEY='your_openrouter_key'")
        print("  export GEMINI_MODEL='gemini-1.5-flash'")
        print("  export USE_DEMO='True'  # or 'False' for live trading")
        return
    
    try:
        # Initialize bot
        bot = AdvancedAITradingBot(
            api_key=BYBIT_API_KEY,
            api_secret=BYBIT_API_SECRET,
            gemini_api_key=GEMINI_API_KEY,
            openrouter_api_key=OPENROUTER_API_KEY,
            demo=USE_DEMO
        )
        
        # Start menu
        bot.show_menu()
        
    except Exception as e:
        print(f"\n❌ Fatal Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
        # Stop WebSockets
        for ws in self.ws_managers.values():
            ws.stop()
        
        # Close database
        self.db.close()
        
        print("✅ Shutdown complete. Goodbye!")


def main():
    """Main entry point"""
    print("""
    ╔═══════════════════════════════════════════════════════════════════╗
    ║                                                                   ║
    ║          🚀 ADVANCED AI TRADING BOT v2.0                         ║
    ║                                                                   ║
    ║  Features:                                                        ║
    ║  ✅ Technical Indicators (RSI, MACD, EMA, BBands, ATR, OBV)      ║
    ║  ✅ Multi-timeframe Analysis                                     ║
    ║  ✅ Advanced Order Types (Limit, Iceberg, TWAP)                  ║
    ║  ✅ Order Book Analysis                                          ║
    ║  ✅ Correlation Analysis                                         ║
    ║  ✅ Strategy Optimization                                        ║
    ║  ✅ Backtesting with Visual Charts                               ║
    ║  ✅ WebSocket Real-time Data                                     ║
    ║  ✅ Multi-threading Bot Management                               ║
    ║  ✅ SQLite Database                                              ║
    ║  ✅ AI-Powered Signals (Google Gemini)                           ║
    ║                                                                   ║
    ╚═══════════════════════════════════════════════════════════════════╝
    """)
    
    # Check environment variables
    if not BYBIT_API_KEY or not BYBIT_API_SECRET:
        print("⚠️  MISSING API CREDENTIALS!")
        print("\nPlease set environment variables:")
        print("  export BYBIT_API_KEY='your_key'")
        print("  export BYBIT_API_SECRET='your_secret'")
        print("  export GEMINI_API_KEY='your_gemini_key'")
        print("  export OPENROUTER_API_KEY='your_openrouter_key'")
        print("  export GEMINI_MODEL='gemini-1.5-flash'")
        print("  export USE_DEMO='True'  # or 'False' for live trading")
        return
    
    try:
        # Initialize bot
        bot = AdvancedAITradingBot(
            api_key=BYBIT_API_KEY,
            api_secret=BYBIT_API_SECRET,
            gemini_api_key=GEMINI_API_KEY,
            openrouter_api_key=OPENROUTER_API_KEY,
            demo=USE_DEMO
        )
        
        # Start menu
        bot.show_menu()
        
    except Exception as e:
        print(f"\n❌ Fatal Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
        # Stop WebSockets
        for ws in self.ws_managers.values():
            ws.stop()
        
        # Close database
        self.db.close()
        
        print("✅ Shutdown complete. Goodbye!")


def main():
    """Main entry point"""
    print("""
    ╔═══════════════════════════════════════════════════════════════════╗
    ║                                                                   ║
    ║          🚀 ADVANCED AI TRADING BOT v2.0                         ║
    ║                                                                   ║
    ║  Features:                                                        ║
    ║  ✅ Technical Indicators (RSI, MACD, EMA, BBands, ATR, OBV)      ║
    ║  ✅ Multi-timeframe Analysis                                     ║
    ║  ✅ Advanced Order Types (Limit, Iceberg, TWAP)                  ║
    ║  ✅ Order Book Analysis                                          ║
    ║  ✅ Correlation Analysis                                         ║
    ║  ✅ Strategy Optimization                                        ║
    ║  ✅ Backtesting with Visual Charts                               ║
    ║  ✅ WebSocket Real-time Data                                     ║
    ║  ✅ Multi-threading Bot Management                               ║
    ║  ✅ SQLite Database                                              ║
    ║  ✅ AI-Powered Signals (Google Gemini)                           ║
    ║                                                                   ║
    ╚═══════════════════════════════════════════════════════════════════╝
    """)
    
    # Check environment variables
    if not BYBIT_API_KEY or not BYBIT_API_SECRET:
        print("⚠️  MISSING API CREDENTIALS!")
        print("\nPlease set environment variables:")
        print("  export BYBIT_API_KEY='your_key'")
        print("  export BYBIT_API_SECRET='your_secret'")
        print("  export GEMINI_API_KEY='your_gemini_key'")
        print("  export OPENROUTER_API_KEY='your_openrouter_key'")
        print("  export GEMINI_MODEL='gemini-1.5-flash'")
        print("  export USE_DEMO='True'  # or 'False' for live trading")
        return
    
    try:
        # Initialize bot
        bot = AdvancedAITradingBot(
            api_key=BYBIT_API_KEY,
            api_secret=BYBIT_API_SECRET,
            gemini_api_key=GEMINI_API_KEY,
            openrouter_api_key=OPENROUTER_API_KEY,
            demo=USE_DEMO
        )
        
        # Start menu
        bot.show_menu()
        
    except Exception as e:
        print(f"\n❌ Fatal Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
