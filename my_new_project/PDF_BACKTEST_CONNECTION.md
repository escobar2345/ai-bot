# 🔗 PDF + BACKTEST Integration Guide

## Your Complete Setup

You now have **3 interconnected systems** working together:

### 1. **cryptobq.py** (Strategy Generator)
- Uses **LM Studio** (google/gemma-3-1b) locally
- Chat-based strategy creation
- **No API keys needed** ✅

### 2. **cryptobacktest.py** (Backtester)
- Simulates trading with market data
- Calculates performance metrics
- Works with any strategy

### 3. **pdf.py** (PDF Report Generator)
- Creates professional backtesting reports
- Dark-themed, publication-ready
- Charts, metrics, trade logs

---

## 🚀 Usage Scenarios

### **Scenario 1: Full Workflow (Recommended)**
```bash
python strategy_integration.py
# 1. Create strategy with AI chat (LM Studio)
# 2. Auto-backtest on crypto data
# 3. Auto-generate PDF report
```

**What happens:**
```
🤖 Chat with AI analyst → Strategy code generated
📊 Backtest runs automatically → Metrics calculated
📄 PDF report created automatically → Saved with results
```

**Outputs:**
- `strategy_outputs/strategy_YourName_TIMESTAMP/`
  - `strategy_code.py` (Generated strategy)
  - `backtest_results.json` (Metrics)
  - `backtest_PDF_...pdf` (Report) ✅ NEW!

---

### **Scenario 2: Backtest + PDF Only**
```bash
python backtest_with_pdf.py
```

**What it does:**
- Fetch crypto data from Bybit
- Run backtest with example strategy
- Generate PDF report
- Save JSON results

**Perfect for:**
- Testing strategies without AI
- Batch backtesting
- Generating reports on demand

---

### **Scenario 3: Original Workflow**
```bash
python cryptobq.py
# Then choose "y" to backtest
```

Now includes **optional PDF generation** after backtest!

---

## 📊 Complete Data Flow

```
┌─────────────────────────────────────────┐
│  User Runs strategy_integration.py      │
└────────────┬────────────────────────────┘
             │
       ┌─────▼──────┐
       │ Choice:    │
       │ 1. Create  │
       │ 2. Backtest│
       └──┬──────┬──┘
          │      │
    ┌─────▼─┐  ┌─┴──────────────┐
    │ NEW   │  │ EXISTING        │
    │CREATE │  │ STRATEGY        │
    └──┬────┘  └─────┬──────────┘
       │             │
   ┌───▼─────────────┴──────────────┐
   │ CONVERSATIONAL AI (LM Studio)   │
   │ google/gemma-3-1b              │
   │ http://localhost:1234/v1       │
   └────────┬──────────────────────┘
            │
    ┌───────▼────────────┐
    │ Strategy Generated │
    │ strategy_code.py   │
    └────────┬───────────┘
             │
    ┌────────▼──────────────────┐
    │ BACKTEST ENGINE            │
    │ Fetch data → Run signals   │
    │ Simulate trades            │
    │ Calculate metrics          │
    └────────┬──────────────────┘
             │
    ┌────────▼──────────────────┐
    │ RESULTS GENERATED          │
    │ Metrics dict               │
    │ Equity curve              │
    │ Trade list                │
    └────────┬──────────────────┘
             │
    ┌────────▼──────────────────┐
    │ PDF REPORT GENERATOR       │
    │ (pdf.py)                   │
    │ Create charts              │
    │ Format metrics             │
    │ Dark theme styling         │
    └────────┬──────────────────┘
             │
    ┌────────▼──────────────────┐
    │ ✅ OUTPUTS SAVED           │
    │ • Results JSON             │
    │ • PDF Report               │
    │ • Strategy Code            │
    └────────────────────────────┘
```

---

## 📁 File Structure After Running

```
my_new_project/
├── strategy_integration.py       ← Main orchestrator
├── cryptobq.py                   ← AI Strategy generator
├── cryptobacktest.py            ← Backtesting engine
├── pdf.py                        ← PDF report generator
├── backtest_with_pdf.py          ← Direct integration example
│
└── strategy_outputs/
    └── strategy_MA_Cross_20260318_143200/
        ├── strategy_code.py      ← Your strategy
        ├── answers.json          ← AI conversation data
        ├── strategy_info.json    ← Parsed parameters
        ├── README.md             ← Strategy documentation
        ├── backtest_results.json ← Performance metrics
        └── backtest_PDF_Strategy_BTCUSDT_20260318_143215.pdf  ✅ NEW!
```

---

## 🎯 Key Features

### **LM Studio Integration** (cryptobq.py)
- ✅ No API keys required (uses local model)
- ✅ google/gemma-3-1b local LM Studio
- ✅ Offline capable
- ✅ Fast conversational AI

### **Automatic Backtesting** (strategy_integration.py)
- ✅ Auto-generates strategy code
- ✅ Auto-fetches market data
- ✅ Auto-runs backtest
- ✅ Auto-generates PDF report
- ✅ All in one command: `python strategy_integration.py`

### **Professional PDF Reports** (pdf.py)
- ✅ Dark theme (trading-style dashboard)
- ✅ Equity curve chart
- ✅ Drawdown analysis
- ✅ Win/loss statistics
- ✅ P&L distribution
- ✅ Monthly returns
- ✅ Trade-by-trade log

---

## ⚙️ Configuration

### LM Studio Settings (cryptobq.py)
```python
LM_STUDIO_API_URL = "http://localhost:1234/v1"  # Default
LM_STUDIO_MODEL   = "google/gemma-3-1b"        # Your loaded model
LM_STUDIO_API_KEY = "lm-studio"                # Default
```

Can be overridden with environment variables:
```bash
export LM_STUDIO_API_URL="http://localhost:1234/v1"
export LM_STUDIO_MODEL="google/gemma-3-1b"
export LM_STUDIO_API_KEY="lm-studio"
```

### Backtest Settings (strategy_integration.py)
```python
@dataclass
class BacktestConfig:
    symbol = "BTCUSDT"
    timeframe = Timeframe.D1
    num_bars = 500
    initial_capital = 10_000.0
    commission = 0.001  # 0.1% (Bybit fee)
    slippage = 0.0005   # 0.05%
    stop_loss_pct = 0.02  # 2%
    take_profit_pct = 0.04  # 4%
```

---

## ✅ Verification Checklist

Before running, make sure:

- [ ] **LM Studio running**
  ```bash
  # Should see: "Server running at http://localhost:1234"
  # And model "google/gemma-3-1b" loaded
  ```

- [ ] **Python packages installed**
  ```bash
  pip install pandas numpy matplotlib reportlab requests openai
  ```

- [ ] **Files present**
  - ✅ cryptobq.py
  - ✅ cryptobacktest.py
  - ✅ pdf.py
  - ✅ strategy_integration.py
  - ✅ backtest_with_pdf.py

---

## 🚀 Quick Start

### **Option 1: Integrated (Recommended)**
```bash
cd c:\Users\Admin\fucking\my_new_project
python strategy_integration.py
```

### **Option 2: Direct Backtest + PDF**
```bash
python backtest_with_pdf.py
```

### **Option 3: Original Tool**
```bash
python cryptobq.py
# Then choose "y" for backtest (now with PDF!)
```

---

## 📊 Example Output

When you run `strategy_integration.py`:

```
======================================================================
  🚀  INTEGRATED STRATEGY GENERATOR + BACKTESTER
======================================================================

What would you like to do?

1. Create new strategy (chat with AI analyst)
2. Backtest existing strategy (from saved folder)

Choice (1/2): 1

🔗 Checking LM Studio at http://localhost:1234/v1...
✅ LM Studio connected!

======================================================================
  🤖  AI STRATEGY ANALYST — CONVERSATIONAL MODE
======================================================================
Chat naturally about your trading strategy.
Type 'quit' at any time to exit.
======================================================================

🤖 Analyst (Gemma): Hello! I'd love to hear about your trading strategy...

👤 You: I want to trade moving average crossovers
🤖 Analyst (Gemma): Great! Tell me about the timeframes...

[... conversation continues ...]

💬 I now have everything I need.Creating your strategy file...

= STRATEGY SUMMARY ===================================================
Type: TREND_FOLLOWING
Indicators: Moving Average, RSI
No-Trade: During low volume periods...
======================================================================

Strategy package saved → strategy_outputs/strategy_MA_Cross_20260318_143200/
✨ Would you like to automatically backtest this strategy?
Backtest now? (y/n): y

======================================================================
  STRATEGY 1: CONFIGURE BACKTEST
======================================================================

Current Backtest Configuration:
  Symbol: BTCUSDT
  Timeframe: D1
  Bars: 500
  Initial Capital: $10,000.00

Modify settings? (y/n): n

======================================================================
  STEP 3: RUNNING BACKTEST
======================================================================

📊 Fetching 500 bars of BTCUSDT @ 1 Day...
✅ Fetched 500 candles
    From: 2025-08-18 00:00:00
    To:   2026-03-18 00:00:00

🚀 Running backtest with MA_Crossover...
   Initial Capital: $10,000.00
   Commission: 0.100%
   Slippage: 0.050%

============================================================
BACKTEST SUMMARY
============================================================
Timeframe:            1 Day
Initial Capital:      $10,000.00
Final Equity:         $12,500.42
Total Return:         25.00%
Sharpe Ratio:         1.23
Max Drawdown:         -8.50%

Total Trades:         42
Winning Trades:       28
Losing Trades:        14
Win Rate:             66.67%
Average Win:          $125.50
Average Loss:         -$58.75
Profit Factor:        2.14
============================================================

💾 Backtest results saved to: strategy_outputs/strategy_MA_Cross_20260318_143200/backtest_results.json

📄 Generating PDF report...
✅ PDF report generated: strategy_outputs/strategy_MA_Cross_20260318_143200/backtest_PDF_Strategy_BTCUSDT_20260318_143215.pdf

======================================================================
  ✅ BACKTESTING COMPLETE!
======================================================================
  Results saved to: strategy_outputs/strategy_MA_Cross_20260318_143200/backtest_results.json
  📄 PDF Report: strategy_outputs/strategy_MA_Cross_20260318_143200/backtest_PDF_...pdf
======================================================================
```

---

## 💡 Tips & Tricks

### Generate Multiple PDFs
```python
# Test same strategy on different symbols
for symbol in ["BTCUSDT", "ETHUSDT", "SOLUSDT"]:
    # Run backtest
    # PDF generated automatically
```

### Batch Process
```bash
# Create 5 different strategies, auto-backtest, auto-PDF all
for i in {1..5}; do
    python backtest_with_pdf.py
done
```

### Compare Reports
```
backtest_reports/
├── backtest_MA_Cross_BTCUSDT_20260318.pdf      (Return: 25%)
├── backtest_RSI_Mean_Reversion_BTCUSDT.pdf     (Return: 18%)
└── backtest_Breakout_BTCUSDT_20260318.pdf      (Return: 12%)

# PDF names include symbol and return metrics for easy comparison
```

---

## 🔧 Troubleshooting

### "LM Studio not responding"
**Solution:**
- Make sure LM Studio is running
- Model google/gemma-3-1b is loaded
- Check: http://localhost:1234/v1/models

### "No data fetched from Bybit"
**Solution:**
- Check internet connection
- Try different symbol: ETHUSDT, SOLUSDT
- Use smaller timeframe: H1, H4

### "PDF generation failed"
**Solution:**
- Install: `pip install reportlab`
- Check disk space in `backtest_reports/`
- Try reducing chart size

---

## 📚 Documentation

- [LM Studio Setup Guide](LM_STUDIO_SETUP.md) (if exists)
- [Backtest Guide](STRATEGY_INTEGRATION_GUIDE.md)
- [PDF Options](pdf.py) - Check BacktestReportGenerator class

---

## ✨ Summary

You now have a **complete automated trading strategy pipeline**:

1. **Design** strategies via natural AI conversation ✅
2. **Generate** executable Python code automatically ✅
3. **Backtest** on real market data in seconds ✅  
4. **Report** results in professional PDF format ✅
5. **Compare** strategies side-by-side ✅

All running **locally** with no API keys needed! 🚀

---

**Start:**
```bash
python strategy_integration.py
```

Happy trading! 📈
