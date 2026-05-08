
# Example: How to run backtest with your generated strategy
import sys
import os
from datetime import datetime, timedelta

# Add current and parent directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Step 1: Import required modules
from strategy_code import GeneratedStrategy
from cryptobacktest import BacktestEngine, BybitDataFetcher

# Step 2: Fetch data from Bybit
fetcher = BybitDataFetcher()
print("📊 Fetching 1 year of BTCUSDT data...")
data = fetcher.get_klines(
    symbol="BTCUSDT",
    interval="D",
    start_time=datetime.now() - timedelta(days=365),
    end_time=datetime.now()
)
data.set_index('timestamp', inplace=True)

# Step 3: Run backtest
print("🏃 Running backtest...")
engine = BacktestEngine(
    initial_capital=10000,
    commission=0.001,
    slippage=0.0005,
    position_size=0.95
)

strategy = GeneratedStrategy()
results = engine.run(data, strategy)

# Step 4: View results
print("\n📈 Results:")
engine.print_summary(results['metrics'])
engine.plot_results(results)

# Step 5: Save results
import json
with open('backtest_results.json', 'w') as f:
    json.dump(results['metrics'], f, indent=2)
