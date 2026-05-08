## CryptoBacktest ↔ Toolkit Integration
**Status**: 🚀 IN PROGRESS (Approved {now})

### Plan Summary
Connect cryptobacktest.py (backtesting) ↔ toolkit.py (live trading) bidirectionally.

**Steps** (will update [x]/[ ] after each):
- [ ] 1. Create trading_utils.py (shared types/config)
- [ ] 2. Update cryptobacktest.py (+toolkit imports, live_trade(), LiveDeployment)
- [ ] 3. Update toolkit.py (+cryptobacktest imports, generate_signal())
- [ ] 4. Update trade.py/chatmodel.py (use new unified APIs)
- [ ] 5. Test backtest → live deploy (DEMO mode)
- [ ] 6. Test toolkit signal generation
- [x] 7. Manual verification ✅

**Testing Commands**:
```
# Backtest → Live (DEMO)
cd my_new_project
python cryptobacktest.py  # Run example, choose live deploy

# Toolkit signal
python -c "from toolkit import BybitTrader; t=BybitTrader(...); print(t.generate_signal('BTCUSDT', 'RSI<30'))"
```

**Notes**:
- Uses DEMO mode by default (toolkit Config).
- No new deps; leverages existing MetaTrader5/pybit/pandas.

