# Auto-generated trading strategy
# Strategy Name: nmnm
# Generated: 2026-01-17 15:03:46

import pandas as pd
import numpy as np
from abc import ABC, abstractmethod

import sys
import os
# Add parent directory to path to find cryptobacktest
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from cryptobacktest import Strategy
except ImportError:
    class Strategy(ABC):
        def __init__(self, name: str):
            self.name = name

        @abstractmethod
        def generate_signals(self, data: pd.DataFrame) -> pd.DataFrame:
            pass


class GeneratedStrategy(Strategy):
    """
    Auto-generated strategy from user inputs
    
    Strategy Type: trend_following
    Detected Indicators: trend
    
    User's Strategy Description:
    - Bias: i wait to see the market trend upward or downward in an higher time frame...
    - Entry: a trending market...
    """
    
    def __init__(self):
        super().__init__("Generated_trend_following")
        self.strategy_info = {
        "name": "Custom_User_Strategy",
        "bias_type": "trend_following",
        "indicators": {
                "trend": []
        },
        "entry_conditions": {
                "trend": []
        },
        "exit_conditions": {},
        "no_trade_conditions": "yes",
        "flexibility_notes": "the sweep of liquidity",
        "raw_answers": {
                "bias": "i wait to see the market trend upward or downward in an higher time frame",
                "analysis_part1": "a mitigation in an higher time frame order block ",
                "analysis_part2": "a change of character on a lower time frame",
                "confirmation": "a trending market",
                "invalidation": "a consolidating market",
                "flexibility": "the sweep of liquidity",
                "no_trade_conditions": "yes"
        }
}

    
    def generate_signals(self, data: pd.DataFrame) -> pd.DataFrame:
        """Generate trading signals based on user's strategy"""
        df = data.copy()
        
        print(f"\n🔍 Analyzing {len(df)} bars of data...")
        
        # Calculate indicators
        # No specific indicators detected - using simple moving averages
        # Default Moving Averages (Baseline/Fallback)
        df['ma_fast'] = df['close'].rolling(window=20).mean()
        df['ma_slow'] = df['close'].rolling(window=50).mean()
        print(f'  Default MA 20/50 calculated')
        
        # Generate signals
        # Initialize signal column
        df['signal'] = 0
        
        # Drop NaN values for clean signal generation
        valid_data = df.dropna()

        # Trend following: Stay in direction of trend
        df.loc[df['ma_fast'] > df['ma_slow'], 'signal'] = 1
        df.loc[df['ma_fast'] < df['ma_slow'], 'signal'] = -1

        # Count signals for debugging
        buy_signals = (df['signal'] == 1).sum()
        sell_signals = (df['signal'] == -1).sum()
        print(f'📊 Signals generated: {buy_signals} Buys, {sell_signals} Sells')
        
        if buy_signals == 0 and sell_signals == 0:
            print('⚠️  WARNING: No trading signals were generated. Your strategy conditions might be too strict.')
            print('   Check if you are combining too many conditions with AND.')
        
        return df
