# Auto-generated trading strategy
# Strategy Name: ddd
# Generated: 2026-01-15 18:19:04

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

