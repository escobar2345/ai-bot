# 📊 Strategy Generation + Backtesting Integration

## Overview

You now have a **fully integrated system** that connects your strategy generator (`cryptobq.py`) with the backtester (`cryptobacktest.py`). 

### ✨ What This Means:
- **Before**: You create a strategy, then manually run backtests
- **Now**: Create a strategy → **Automatically backtest it** → View results instantly

---

## 🚀 Quick Start

### Option 1: One-Click Integration (Recommended)

```bash
python strategy_integration.py
```

This launches a unified interface where you can:
1. **Create a new strategy** (chat with AI analyst)
2. **Automatically backtest it** (no extra steps!)
3. **View comprehensive results**

### Option 2: In cryptobq.py (Inline)

```bash
python cryptobq.py
```

Now you'll see a prompt after strategy creation:
```
✨ Would you like to automatically backtest this strategy?
   Backtest now? (y/n): 
```

Answer **`y`** to backtest immediately!

---

## 📋 Workflow Guide

### Workflow 1: Generate & Backtest (Full Pipeline)

```
┌─────────────────────────────────────┐
│  python strategy_integration.py      │
└────────────┬────────────────────────┘
             │
             ▼
    Choose: "1. Create new strategy"
             │
             ▼
    Chat with AI (describe your strategy)
             │
             ▼
    AI generates Python code
             │
             ▼
    Name your strategy (e.g., "MA Cross V1")
             │
             ▼
    Strategy saved to folder
             │
             ▼
    Choose backtest parameters:
    - Symbol: BTCUSDT (or other)
    - Timeframe: D1, H4, H1, W1
    - Bars: 500 (or more)
    - Initial Capital: $10,000
             │
             ▼
    🚀 BACKTESTING RUNS AUTOMATICALLY
             │
             ▼
    📊 View results + metrics saved
```

**Time to complete**: 5-10 minutes

---

### Workflow 2: Backtest Existing Strategy

If you already have a saved strategy:

```
python strategy_integration.py
↓
Choose: "2. Backtest existing strategy"
↓
Enter path: ./strategy_excel_20250115_090736/
↓
Configure backtest (symbol, timeframe, capital)
↓
🚀 BACKTESTING RUNS
↓
📊 Results saved to backtest_results.json
```

---

## 🔧 Configuration Options

### Backtest Parameters

When prompted, you can customize:

```
Symbol: BTCUSDT, ETHUSDT, XRPUSDT, etc.

Timeframe: 
  - H1 (Hourly) - best for scalpers
  - H4 (4-Hour) - swing trading
  - D1 (Daily) - position trading
  - W1 (Weekly) - long-term trends

Bars: 
  - 500 (default) - 500 days of data
  - 1000+ for longer backtests
  - More bars = more statistical significance

Initial Capital:
  - $10,000 (default)
  - Adjust to your actual capital
```

### Advanced Backtest Config (in `strategy_integration.py`)

Edit the `BacktestConfig` dataclass:

```python
@dataclass
class BacktestConfig:
    symbol: str = "BTCUSDT"
    timeframe: Timeframe = Timeframe.D1
    num_bars: int = 500
    initial_capital: float = 10_000.0
    commission: float = 0.001          # Bybit fee
    slippage: float = 0.0005           # Execution slippage
    position_size: float = 0.95        # Use 95% of capital
    use_stop_loss: bool = True
    stop_loss_pct: float = 0.02        # 2% SL
    use_take_profit: bool = True
    take_profit_pct: float = 0.04      # 4% TP
```

---

## 📊 Output Files

After backtesting, your strategy folder will contain:

```
strategy_excel_20250115_090736/
├── strategy_code.py           # Generated executable strategy
├── answers.json               # Your AI conversation responses
├── strategy_info.json         # Parsed strategy parameters
├── README.md                  # Strategy documentation
└── backtest_results.json      # 🆕 BACKTEST METRICS
```

### Backtest Results (`backtest_results.json`)

```json
{
  "timestamp": "2025-01-15T14:32:00",
  "backtest_config": {
    "symbol": "BTCUSDT",
    "timeframe": "1 Day",
    "initial_capital": 10000.0,
    "commission": 0.001,
    "slippage": 0.0005
  },
  "metrics": {
    "final_equity": 12500.42,
    "total_return": 25.00,
    "sharpe_ratio": 1.23,
    "max_drawdown": -8.5,
    "total_trades": 42,
    "winning_trades": 28,
    "losing_trades": 14,
    "win_rate": 66.67,
    "profit_factor": 2.14,
    "avg_bars_held": 5.3
  },
  "status": "completed"
}
```

---

## 📈 Key Metrics Explained

| Metric | What It Means | Good Range |
|--------|---------------|-----------|
| **Total Return** | % profit/loss | >0% |
| **Sharpe Ratio** | Risk-adjusted returns | >1.0 |
| **Max Drawdown** | Worst losing streak | <-20% |
| **Win Rate** | % of profitable trades | >50% |
| **Profit Factor** | Total wins / Total losses | >1.5 |
| **Avg Bars Held** | Average trade duration | Strategy dependent |

---

## 🎯 Example Scenarios

### Scenario 1: Moving Average Crossover

```
User: "I want to trade when fast MA crosses slow MA"
↓
AI generates: 20/50 MA crossover code
↓
Auto-backtest on: BTCUSDT, Daily
↓
Result: 25% return, 65% win rate
↓
Decide: Keep strategy or tweak parameters
```

### Scenario 2: RSI Mean Reversion

```
User: "Buy when RSI oversold, sell when overbought"
↓
AI generates: RSI 14, oversold <30, overbought >70
↓
Auto-backtest on: ETHUSDT, 4H
↓
Result: 12% return, 55% win rate
↓
Decide: Add filters or wait for confirmation
```

### Scenario 3: Breakout Strategy

```
User: "Trade breakouts above 20-day high"
↓
AI generates: Volatility breakout code
↓
Auto-backtest on: XRPUSDT, Hourly
↓
Result: 8% return, 48% win rate
↓
Decide: Filter for volume confirmation
```

---

## 🛠️ Troubleshooting

### Problem: "No data fetched from Bybit"
**Solution**: 
- Check internet connection
- Verify symbol exists (e.g., BTCUSDT, not BTC)
- Try a shorter timeframe (H1 instead of W1)

### Problem: "Strategy class not found in generated code"
**Solution**:
- Your AI-generated code might not have a Strategy subclass
- Try regenerating with clearer strategy description
- Check the generated `strategy_code.py` file

### Problem: "ModuleNotFoundError: MetaTrader5"
**Solution**:
```bash
pip install MetaTrader5
# Note: Only works on Windows for Forex data
```

### Problem: "ANTHROPIC_API_KEY not set"
**Solution**:
```bash
# Linux/Mac/WSL:
export ANTHROPIC_API_KEY="your_key_here"

# Windows PowerShell:
$env:ANTHROPIC_API_KEY="your_key_here"

# Or provide interactively when prompted
```

---

## 💡 Pro Tips

### Tip 1: Test Multiple Timeframes
Generate one strategy, backtest it on different timeframes:
```
Daily backtest → 25% return
4H backtest → 18% return  
Hourly backtest → 8% return
```

### Tip 2: Compare Symbols
Same strategy on different cryptos:
```
BTCUSDT → 25% return
ETHUSDT → 18% return
XRPUSDT → 12% return
```

### Tip 3: Iterate & Improve
```
Generate strategy → Backtest → Analyze results
                         ↓
    "Too many losses? Add filter for confirmation"
                         ↓
    "Wins too small? Adjust take-profit level"
```

### Tip 4: Save Backtest Results
Always keep JSON results for comparison:
```bash
cp strategy_excel_20250115_090736/backtest_results.json results/v1.json
cp strategy_new_20250116_150000/backtest_results.json results/v2.json
# Compare v1 vs v2 metrics over time
```

---

## 🔍 File Structure

### Where Files Are Created

```
c:\Users\Admin\fucking\my_new_project\
├── cryptobq.py                          ← Strategy Generator
├── cryptobacktest.py                    ← Backtester
├── strategy_integration.py               ← 🆕 Integration Hub
│
├── strategy_outputs/                    ← Generated strategies
│   ├── strategy_MA_Cross_V1/
│   │   ├── strategy_code.py
│   │   ├── answers.json
│   │   ├── strategy_info.json
│   │   ├── README.md
│   │   └── backtest_results.json        ← 🆕 Backtest metrics
│   │
│   ├── strategy_RSI_Mean_Reversion/
│   │   └── ...
│   │
│   └── strategy_Breakout_V2/
│       └── ...
```

---

## 🚀 Advanced Usage

### Programmatic Backtest (No UI)

Instead of the interactive menu, you can backtest programmatically:

```python
from strategy_integration import StrategyLoader, StrategyBacktester, BacktestConfig
from pathlib import Path

# Load strategy
strategy, info, answers = StrategyLoader.load_strategy_from_folder(
    Path("./strategy_outputs/strategy_MA_Cross_V1")
)

# Configure backtest
config = BacktestConfig(
    symbol="ETHUSDT",
    num_bars=1000,
    initial_capital=5000.0
)

# Run backtest
backtester = StrategyBacktester(config)
data = backtester.fetch_data()
metrics = backtester.run_backtest(strategy, data)

# Results are printed + saved automatically
print(f"Return: {metrics['total_return']:.2f}%")
print(f"Win Rate: {metrics['win_rate']:.2f}%")
```

---

## 📞 Support

If you encounter issues:

1. **Check logs**: Look at console output for detailed error messages
2. **Verify API keys**: ANTHROPIC_API_KEY set? GEMINI_API_KEY set?
3. **Check symbol**: Is BTCUSDT a valid symbol? (Use BTCUSDT, not BTC)
4. **Network**: Is internet connection stable?
5. **Dependencies**: `pip install -r requirements.txt`

---

## 🎓 Learning Resources

- **Backtest Metrics**: Study the JSON output to understand strategy performance
- **Strategy Code**: Check `strategy_code.py` to learn how AI generates trading logic
- **Conversation History**: Review your chat in the strategy folder
- **Iterate**: Generate multiple strategies and compare backtest results

---

## ✅ Summary

You now have:
✅ **Strategy Generator** (`cryptobq.py`) - Create strategies via AI conversation
✅ **Backtester** (`cryptobacktest.py`) - Simulate trading on historical data  
✅ **Integration Tool** (`strategy_integration.py`) - Connect both seamlessly
✅ **Automated Workflow** - Generate → Backtest → Analyze in one go

**Get started**: `python strategy_integration.py`

Happy trading! 🚀📈
