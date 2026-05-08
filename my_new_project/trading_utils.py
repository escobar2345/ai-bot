"""
Shared utilities for cryptobacktest ↔ toolkit integration
Common types, config validation, signal generation helpers
"""

import os
from typing import Dict, Any, Optional, List
from enum import Enum
from dataclasses import dataclass
from datetime import datetime

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

class Signal(Enum):
    """Unified trading signals"""
    BUY = 1
    SELL = -1
    HOLD = 0

@dataclass
class UnifiedPosition:
    """Common position format (Bybit + MT5)"""
    symbol: str
    side: str  # 'long'/'short'
    size: float
    entry_price: float
    unrealized_pnl: float
    mark_price: float
    platform: str  # 'bybit'/'mt5'
    ticket: Optional[str] = None

@dataclass
class TradingConfig:
    """Unified config from toolkit.Config"""
    trading_mode: str  # 'DEMO'/'LIVE'
    bybit_api_key: Optional[str] = None
    bybit_api_secret: Optional[str] = None
    mt5_account: Optional[int] = None
    mt5_password: Optional[str] = None
    mt5_server: Optional[str] = None

    @classmethod
    def from_env(cls) -> 'TradingConfig':
        """Load from .env via toolkit style"""
        return cls(
            trading_mode=os.getenv("TRADING_MODE", "DEMO"),
            bybit_api_key=os.getenv("BYBIT_DEMO_API_KEY") or os.getenv("BYBIT_LIVE_API_KEY"),
            bybit_api_secret=os.getenv("BYBIT_DEMO_API_SECRET") or os.getenv("BYBIT_LIVE_API_SECRET"),
            mt5_account=int(os.getenv("MT5_DEMO_ACCOUNT") or os.getenv("MT5_LIVE_ACCOUNT") or 0),
            mt5_password=os.getenv("MT5_DEMO_PASSWORD") or os.getenv("MT5_LIVE_PASSWORD"),
            mt5_server=os.getenv("MT5_DEMO_SERVER") or os.getenv("MT5_LIVE_SERVER")
        )

def validate_config(config: TradingConfig) -> Dict[str, bool]:
    """Check if config is ready for live trading"""
    issues = []
    if not config.bybit_api_key or not config.bybit_api_secret:
        issues.append("Bybit API keys missing")
    if config.mt5_account and not config.mt5_password:
        issues.append("MT5 password missing")
    return {
        "valid": len(issues) == 0,
        "mode": config.trading_mode,
        "issues": issues
    }

def format_metrics(metrics: Dict[str, Any]) -> str:
    """Pretty-print backtest metrics"""
    return f"""
💰 Return: {metrics.get('total_return_pct', 0):+.1f}%
🎯 Win Rate: {metrics.get('win_rate', 0):.1f}%
📉 Max DD: {metrics.get('max_drawdown_pct', 0):.1f}%
⚖️ Sharpe: {metrics.get('sharpe_ratio', 0):.2f}
📊 Trades: {metrics.get('total_trades', 0)}
    """

def risk_adjusted_size(initial_capital: float, risk_pct: float, atr: float, 
                      stop_distance_pct: float = 0.02) -> float:
    """Calculate position size from backtest risk params"""
    risk_amount = initial_capital * (risk_pct / 100)
    size = risk_amount / (atr * 2)  # 2x ATR stop typical
    return round(size, 3)
