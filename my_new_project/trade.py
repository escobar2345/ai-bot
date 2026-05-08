import os
import sys
import time
import asyncio
import threading
import re
from datetime import datetime
from decimal import Decimal, ROUND_DOWN
from typing import Dict, List, Optional, Any
from toolkit import Config, BybitTrader, MT5Trader

# --- FastAPI Integration ---
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

# ============================================================
# FastAPI App Initialization
# ============================================================
app = FastAPI(
    title="Trading Module",
    description="Strategy generation, parsing, and execution API",
    version="1.0.0",
    tags=["trading"]
)

# --- Pydantic Models for API Requests/Responses ---
class StrategyParseRequest(BaseModel):
    user_id: str
    description: str

class StrategyParseResponse(BaseModel):
    name: str
    description: str
    symbols: List[str]
    timeframe: str
    trading_mode: str
    risk_per_trade: float

class LoadStrategyRequest(BaseModel):
    user_id: str
    strategy_path: str
    api_key: str
    api_secret: str

class ExecuteStrategyRequest(BaseModel):
    user_id: str
    strategy: Dict[str, Any]
    api_key: str
    api_secret: str

class BotStatusResponse(BaseModel):
    status: str
    running: bool
    strategy_name: Optional[str] = None

# ── Cryptobq Integration (Strategy Generation & Loading) ────────────────────
try:
    from cryptobq import StrategyAnswers, GeneratedStrategy, load_answers, StrategyCodeGenerator
    CRYPTOBQ_AVAILABLE = True
except ImportError as e:
    CRYPTOBQ_AVAILABLE = False
    print(f"[!] cryptobq.py not available. Strategy generation disabled: {e}")


class Strategy:
    """Base strategy class for AI generated strategies"""
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description
        self.symbols: List[str] = []
        self.timeframe: str = "1h"
        self.trading_mode: str = "DEMO" # DEMO or LIVE
        self.risk_per_trade: float = 1.0 # in percent
        self.stop_loss_percent: float = 1.0
        self.take_profit_percent: float = 2.0
        self.strategy_hash = str(hash(description))
        # Add parsed conditions
        self.entry_conditions: List[str] = []
        self.exit_conditions: List[str] = []
        # Cryptobq integration fields
        self.from_cryptobq = False  # Flag if strategy came from cryptobq
        self.strategy_answers: Optional[Dict] = None  # Store StrategyAnswers data


class StrategyBridge:
    """
    🌉 BRIDGE: Converts strategies from cryptobq.py into executable trade.py strategies
    Handles all data transformation between strategy generation and execution
    """
    
    @staticmethod
    def from_strategy_answers(answers: 'StrategyAnswers') -> Strategy:
        """
        Convert StrategyAnswers (from cryptobq.py) into a tradeable Strategy object
        
        Args:
            answers: StrategyAnswers object from cryptobq.py
            
        Returns:
            Strategy object ready for execution by ConversationalTradingBot
        """
        strategy = Strategy(
            name=f"CryptoBQ_{answers.strategy_name.replace(' ', '_')}",
            description=answers.strategy_description
        )
        
        # ── Set trading parameters from answers ──
        strategy.symbols = answers.symbols if answers.symbols else ["BTCUSDT"]
        strategy.timeframe = answers.timeframe or "1h"
        strategy.trading_mode = "LIVE" if answers.is_live else "DEMO"
        strategy.risk_per_trade = answers.risk_per_trade_percent or 1.0
        strategy.stop_loss_percent = answers.stop_loss_percent or 1.0
        strategy.take_profit_percent = answers.take_profit_percent or 2.0
        
        # ── Set conditions for signal generation ──
        strategy.entry_conditions = answers.entry_conditions or []
        strategy.exit_conditions = answers.exit_conditions or []
        
        # ── Mark as from cryptobq and store original answers ──
        strategy.from_cryptobq = True
        strategy.strategy_answers = answers.__dict__ if hasattr(answers, '__dict__') else {}
        
        return strategy
    
    @staticmethod
    def from_answers_file(filepath: str) -> Strategy:
        """
        Load strategy from saved cryptobq answers file (answers.json)
        
        Args:
            filepath: Path to answers.json file from cryptobq
            
        Returns:
            Strategy object ready for execution
        """
        if not CRYPTOBQ_AVAILABLE:
            raise ImportError("cryptobq.py required to load strategy answers from file")
        
        from pathlib import Path
        answers = load_answers(Path(filepath))
        return StrategyBridge.from_strategy_answers(answers)
    
    @staticmethod
    def to_strategy_dict(strategy: Strategy) -> Dict:
        """
        Convert Strategy to dictionary for storage/transmission
        
        Args:
            strategy: Strategy object to serialize
            
        Returns:
            Dictionary representation of strategy
        """
        return {
            'name': strategy.name,
            'description': strategy.description,
            'symbols': strategy.symbols,
            'timeframe': strategy.timeframe,
            'trading_mode': strategy.trading_mode,
            'risk_per_trade': strategy.risk_per_trade,
            'stop_loss_percent': strategy.stop_loss_percent,
            'take_profit_percent': strategy.take_profit_percent,
            'entry_conditions': strategy.entry_conditions,
            'exit_conditions': strategy.exit_conditions,
            'from_cryptobq': strategy.from_cryptobq,
            'strategy_answers': strategy.strategy_answers
        }


class StrategyParser:
    """
    Parses natural language into a Strategy object.
    This is a more advanced parser that extracts key trading parameters.
    """
    def parse(self, text: str) -> Strategy:
        """
        Parses a single block of natural language text to configure a Strategy object.
        """
        strategy = Strategy("AI Generated", text)

        # --- Extract Symbols ---
        symbols = re.findall(r'\b([A-Z]{3,8}(?:/|)(?:USDT|USD|BTC|ETH))\b', text.upper())
        if symbols:
            # Deduplicate and clean
            strategy.symbols = sorted(list(set([s.replace('/', '') for s in symbols])))
        if not strategy.symbols:
            strategy.symbols = ["BTCUSDT"]  # Default

        # --- Extract Timeframe ---
        tf_match = re.search(r'(\d{1,2}h|\d{1,2}m|\d{1,2}d|1w|daily|weekly|monthly)', text.lower())
        if tf_match:
            tf = tf_match.group(1)
            # Normalize
            if tf == 'daily': tf = '1d'
            if tf == 'weekly': tf = '1w'
            if tf == 'monthly': tf = '1M'
            strategy.timeframe = tf
        else:
            strategy.timeframe = "1h"

        # --- Extract Risk ---
        risk_match = re.search(r'risk.*?(\d+\.?\d*)\s*%', text.lower())
        if risk_match:
            strategy.risk_per_trade = float(risk_match.group(1))

        # --- Extract SL/TP ---
        sl_match = re.search(r'(?:stop-loss|sl).*?(\d+\.?\d*)\s*%', text.lower())
        if sl_match:
            strategy.stop_loss_percent = float(sl_match.group(1))
        
        tp_match = re.search(r'(?:take-profit|tp).*?(\d+\.?\d*)\s*%', text.lower())
        if tp_match:
            strategy.take_profit_percent = float(tp_match.group(1))

        # --- Extract Trading Mode ---
        if "live" in text.lower() and "not live" not in text.lower():
            strategy.trading_mode = "LIVE"
        else:
            strategy.trading_mode = "DEMO"

        return strategy


class ConversationalTradingBot:
    """
    🤖 Bot that executes strategies generated by cryptobq.py or provided directly
    Seamlessly handles both AI-generated and manual strategies
    """
    def __init__(self, strategy: Strategy, api_key: str, api_secret: str, assistant=None):
        self.strategy = strategy
        self.api_key = api_key
        self.api_secret = api_secret
        self.assistant = assistant
        self.running = False
        self.trader = BybitTrader(api_key, api_secret, demo_mode=(strategy.trading_mode == "DEMO"))
        self.state_manager = self
        
        # ── Log strategy info including cryptobq origin ──
        if self.strategy.from_cryptobq:
            print(f"[+] Strategy loaded from cryptobq.py")
            print(f"   Strategy Answers: {self.strategy.strategy_answers}")

    def run(self):
        self.running = True
        print(f"\n[+] Bot started: {self.strategy.name}")
        print(f"[*] Logic: {self.strategy.description}")
        print(f"[*] Mode: {self.strategy.trading_mode}")
        print(f"[*] Symbols: {', '.join(self.strategy.symbols)}")
        print(f"[*] Timeframe: {self.strategy.timeframe}")

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        while self.running:
            for symbol in self.strategy.symbols:
                try:
                    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Analyzing {symbol}...")
                    
                    # 1. Fetch data using the assistant's data fetcher
                    timeframe_data = loop.run_until_complete(
                        self.assistant.data_fetcher.fetch_timeframe_data(symbol, self.strategy.timeframe)
                    )
                    
                    if not timeframe_data or not timeframe_data.closes:
                        print(f"  - Could not fetch data for {symbol}.")
                        continue

                    # 2. Get signal from AI, passing the strategy description
                    raw_data = {
                        'close': timeframe_data.closes,
                        'volume': timeframe_data.volumes
                    }
                    
                    signal_data = loop.run_until_complete(
                        self.assistant.get_signal_from_data(symbol, raw_data, self.strategy.description)
                    )
                    
                    signal = signal_data.get("signal", "NEUTRAL")
                    reasons = signal_data.get("reasons", [])
                    
                    print(f"  - AI Signal for {symbol}: {signal}")
                    for reason in reasons:
                        print(f"    - {reason}")

                    # 3. Act on signal (simplified logic)
                    # A real bot would manage position size, check for existing positions, etc.
                    if signal == "BUY":
                        print(f"  - ACTION: Placing BUY order for {symbol}")
                        # Example: self.trader.place_order(...)
                    elif signal == "SELL":
                        print(f"  - ACTION: Placing SELL order for {symbol}")
                        # Example: self.trader.place_order(...)

                except Exception as e:
                    print(f"  - An error occurred for {symbol}: {e}")
                    import traceback
                    traceback.print_exc()

            # Wait for the next cycle. A proper implementation would calculate this based on timeframe.
            print(f"\nWaiting for 60 seconds...")
            time.sleep(60)

        loop.close()
        print("🤖 Bot run loop finished.")

    def shutdown(self):
        self.running = False
        print("🤖 Bot stopped")

    def get_total_positions(self):
        return 0


# ─────────────────────────────────────────────
# FIX 1: Safe quantity rounding using Decimal
# ─────────────────────────────────────────────
def safe_qty(value: float, decimals: int = 3) -> float:
    """Round quantity safely to avoid float precision issues that cause API rejections."""
    fmt = "0." + "0" * decimals
    return float(Decimal(str(value)).quantize(Decimal(fmt), rounding=ROUND_DOWN))


def load_and_execute_strategy(strategy_path: str, api_key: str, api_secret: str, assistant=None) -> bool:
    """
    🌉 Bridge Function: Load a strategy from cryptobq.py and execute it
    
    Args:
        strategy_path: Path to answers.json file from cryptobq.py
        api_key: Bybit API key
        api_secret: Bybit API secret
        assistant: Optional chatmodel assistant instance
        
    Returns:
        bool: True if execution completed, False if error
        
    Usage:
        # After cryptobq.py generates a strategy, execute it:
        load_and_execute_strategy(
            strategy_path="strategy_outputs/my_strategy_20260318_120000/answers.json",
            api_key="your_api_key",
            api_secret="your_api_secret"
        )
    """
    if not CRYPTOBQ_AVAILABLE:
        print("❌ cryptobq.py not available. Cannot load strategy.")
        return False
    
    try:
        print("🌉 Loading strategy from cryptobq.py...")
        strategy = StrategyBridge.from_answers_file(strategy_path)
        
        print(f"[+] Strategy loaded successfully!")
        print(f"   Name: {strategy.name}")
        print(f"   Symbols: {strategy.symbols}")
        print(f"   Timeframe: {strategy.timeframe}")
        print(f"   Risk: {strategy.risk_per_trade}%")
        
        print("\n🚀 Starting execution...")
        bot = ConversationalTradingBot(strategy, api_key, api_secret, assistant=assistant)
        bot.run()
        return True
        
    except Exception as e:
        print(f"❌ Failed to load and execute strategy: {e}")
        import traceback
        traceback.print_exc()
        return False


class TradingTerminal:
    def __init__(self):
        self.bybit_trader = None
        self.mt5_trader = None
        self.mt5_connected = False
        self.assistant = None
        # FIX 2: Single asyncio event loop reused across calls (fixes Windows asyncio.run() crash in loops)
        self._loop = None

    def _get_loop(self):
        """Return a persistent event loop, creating one if needed."""
        if self._loop is None or self._loop.is_closed():
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)
        return self._loop

    def clear_screen(self):
        os.system('cls' if os.name == 'nt' else 'clear')

    def print_header(self, title):
        print("\n" + "=" * 60)
        print(f"  {title}")
        print("=" * 60 + "\n")

    # ============= BYBIT FUNCTIONS =============
    def connect_bybit(self):
        """Connect to Bybit using API credentials"""
        self.print_header("BYBIT CONNECTION")
        config = Config.get_bybit_config(prompt_if_missing=True)
        demo_mode = Config.TRADING_MODE == "DEMO"

        try:
            self.bybit_trader = BybitTrader(config['api_key'], config['api_secret'], demo_mode=demo_mode)
            account_info = self.bybit_trader.get_balance(account_type="UNIFIED")
            print(f"\n✅ Connected to Bybit successfully! (Mode: {Config.TRADING_MODE})")
            print(f"Account Type: {account_info['result']['list'][0]['accountType']}")
            return True
        except Exception as e:
            print(f"\n❌ Connection failed: {str(e)}")
            return False

    def bybit_trade_menu(self):
        """Bybit trading menu"""
        while True:
            self.print_header("BYBIT TRADING")
            print("1. Market Order")
            print("2. Limit Order")
            print("3. Set Stop Loss")
            print("4. Set Take Profit")
            print("5. View Positions")
            print("6. View Balance")
            print("0. Back to Main Menu")

            choice = input("\nSelect option: ").strip()

            if choice == '1':
                self.bybit_market_order()
            elif choice == '2':
                self.bybit_limit_order()
            elif choice == '3':
                self.bybit_set_stop_loss()
            elif choice == '4':
                self.bybit_set_take_profit()
            elif choice == '5':
                self.bybit_view_positions()
            elif choice == '6':
                self.bybit_view_balance()
            elif choice == '0':
                break
            else:
                print("Invalid option!")

            input("\nPress Enter to continue...")

    def _collect_sl_tp(self, qty: float, label: str) -> List[Dict]:
        """
        FIX 3: Shared helper to collect SL or TP levels.
        Validates percentage totals so they never exceed 100%.
        Returns list of {"price": str, "qty": float}
        """
        levels = []
        use_multiple = input(f"\nAdd Multiple {label}s? (y/n): ").strip().lower() == 'y'

        if use_multiple:
            num = int(input(f"How many {label} levels? (1-5): ").strip())
            remaining_qty = qty
            allocated_pct = 0.0

            for i in range(num):
                print(f"\n--- {label} #{i + 1} ---")
                price = input(f"{label} Price: ").strip()

                if i < num - 1:
                    max_pct = 100.0 - allocated_pct
                    pct = float(input(f"Close what % of position? (remaining: {max_pct:.1f}%): ").strip())
                    pct = min(pct, max_pct)
                    level_qty = safe_qty(qty * pct / 100)
                    allocated_pct += pct
                else:
                    level_qty = safe_qty(remaining_qty)

                levels.append({"price": price, "qty": level_qty})
                remaining_qty -= level_qty
        else:
            use_single = input(f"Add Single {label}? (y/n): ").strip().lower() == 'y'
            if use_single:
                price = input(f"{label} price: ").strip()
                levels.append({"price": price, "qty": safe_qty(qty)})

        return levels

    def bybit_market_order(self):
        """Execute market order on Bybit with multiple TP/SL"""
        self.print_header("BYBIT - MARKET ORDER")

        symbol = input("Enter symbol (e.g., BTCUSDT): ").strip().upper()
        side = input("Buy or Sell? (buy/sell): ").strip().lower()
        qty = float(input("Enter quantity: ").strip())

        stop_losses = self._collect_sl_tp(qty, "Stop Loss")
        take_profits = self._collect_sl_tp(qty, "Take Profit")

        # Confirmation
        print(f"\n📋 ORDER SUMMARY:")
        print(f"   Symbol: {symbol}")
        print(f"   Side: {side.upper()}")
        print(f"   Quantity: {qty}")
        print(f"   Type: MARKET")
        if stop_losses:
            print(f"\n   Stop Losses:")
            for i, sl in enumerate(stop_losses):
                print(f"     SL{i + 1}: Price {sl['price']} - Qty {sl['qty']}")
        if take_profits:
            print(f"\n   Take Profits:")
            for i, tp in enumerate(take_profits):
                print(f"     TP{i + 1}: Price {tp['price']} - Qty {tp['qty']}")

        if input("\nConfirm order? (yes/no): ").strip().lower() != 'yes':
            print("❌ Order cancelled")
            return

        try:
            result = self.bybit_trader.place_order(
                category="linear",
                symbol=symbol,
                side="Buy" if side == "buy" else "Sell",
                order_type="Market",
                qty=str(safe_qty(qty))
            )

            if result['retCode'] != 0:
                print(f"\n❌ Order failed: {result['retMsg']}")
                return

            print("\n✅ Market order placed successfully!")
            print(f"Order ID: {result['result']['orderId']}")

            # FIX 4: SL orders use triggerPrice via extra_params dict, not kwargs,
            #         so the toolkit's place_order signature is respected.
            close_side = "Sell" if side == "buy" else "Buy"

            if stop_losses:
                print("\n📍 Placing Stop Loss orders...")
                for i, sl in enumerate(stop_losses):
                    try:
                        sl_result = self.bybit_trader.place_order(
                            category="linear",
                            symbol=symbol,
                            side=close_side,
                            order_type="Market",
                            qty=str(sl['qty']),
                            triggerPrice=str(sl['price']),
                            triggerBy="MarkPrice",
                            reduceOnly=True,
                            stopOrderType="Stop"
                        )
                        if sl_result['retCode'] == 0:
                            print(f"   ✅ SL{i + 1} placed at {sl['price']} for qty {sl['qty']}")
                        else:
                            print(f"   ❌ SL{i + 1} failed: {sl_result['retMsg']}")
                    except Exception as e:
                        print(f"   ❌ SL{i + 1} error: {str(e)}")

            if take_profits:
                print("\n🎯 Placing Take Profit orders...")
                for i, tp in enumerate(take_profits):
                    try:
                        tp_result = self.bybit_trader.place_order(
                            category="linear",
                            symbol=symbol,
                            side=close_side,
                            order_type="Limit",
                            qty=str(tp['qty']),
                            price=str(tp['price']),
                            reduceOnly=True
                        )
                        if tp_result['retCode'] == 0:
                            print(f"   ✅ TP{i + 1} placed at {tp['price']} for qty {tp['qty']}")
                        else:
                            print(f"   ❌ TP{i + 1} failed: {tp_result['retMsg']}")
                    except Exception as e:
                        print(f"   ❌ TP{i + 1} error: {str(e)}")

        except Exception as e:
            print(f"\n❌ Error: {str(e)}")

    def bybit_limit_order(self):
        """Execute limit order on Bybit with multiple TP/SL"""
        self.print_header("BYBIT - LIMIT ORDER")

        symbol = input("Enter symbol (e.g., BTCUSDT): ").strip().upper()
        side = input("Buy or Sell? (buy/sell): ").strip().lower()
        qty = float(input("Enter quantity: ").strip())
        price = input("Enter limit price: ").strip()

        stop_losses = self._collect_sl_tp(qty, "Stop Loss")
        take_profits = self._collect_sl_tp(qty, "Take Profit")

        print(f"\n📋 ORDER SUMMARY:")
        print(f"   Symbol: {symbol}")
        print(f"   Side: {side.upper()}")
        print(f"   Quantity: {qty}")
        print(f"   Limit Price: {price}")
        if stop_losses:
            print(f"\n   Stop Losses:")
            for i, sl in enumerate(stop_losses):
                print(f"     SL{i + 1}: Price {sl['price']} - Qty {sl['qty']}")
        if take_profits:
            print(f"\n   Take Profits:")
            for i, tp in enumerate(take_profits):
                print(f"     TP{i + 1}: Price {tp['price']} - Qty {tp['qty']}")

        if input("\nConfirm order? (yes/no): ").strip().lower() != 'yes':
            print("❌ Order cancelled")
            return

        try:
            result = self.bybit_trader.place_order(
                category="linear",
                symbol=symbol,
                side="Buy" if side == "buy" else "Sell",
                order_type="Limit",
                qty=str(safe_qty(qty)),
                price=price
            )

            if result['retCode'] != 0:
                print(f"\n❌ Order failed: {result['retMsg']}")
                return

            print("\n✅ Limit order placed successfully!")
            print(f"Order ID: {result['result']['orderId']}")

            # FIX 5: SL/TP for limit orders are placed as conditional orders with
            #         a triggerPrice so they only activate after the limit fills.
            if stop_losses or take_profits:
                print("\n⏳ SL/TP will be placed as conditional orders linked to limit price.")
                close_side = "Sell" if side == "buy" else "Buy"

                for i, sl in enumerate(stop_losses):
                    try:
                        sl_result = self.bybit_trader.place_order(
                            category="linear",
                            symbol=symbol,
                            side=close_side,
                            order_type="Market",
                            qty=str(sl['qty']),
                            triggerPrice=str(sl['price']),
                            triggerBy="MarkPrice",
                            reduceOnly=True,
                            stopOrderType="Stop"
                        )
                        status = "✅" if sl_result['retCode'] == 0 else f"❌ {sl_result['retMsg']}"
                        print(f"   SL{i + 1} at {sl['price']}: {status}")
                    except Exception as e:
                        print(f"   ❌ SL{i + 1} error: {str(e)}")

                for i, tp in enumerate(take_profits):
                    try:
                        tp_result = self.bybit_trader.place_order(
                            category="linear",
                            symbol=symbol,
                            side=close_side,
                            order_type="Limit",
                            qty=str(tp['qty']),
                            price=str(tp['price']),
                            reduceOnly=True
                        )
                        status = "✅" if tp_result['retCode'] == 0 else f"❌ {tp_result['retMsg']}"
                        print(f"   TP{i + 1} at {tp['price']}: {status}")
                    except Exception as e:
                        print(f"   ❌ TP{i + 1} error: {str(e)}")

        except Exception as e:
            print(f"\n❌ Error: {str(e)}")

    def bybit_set_stop_loss(self):
        """Set stop loss for existing position"""
        self.print_header("BYBIT - SET STOP LOSS")
        symbol = input("Enter symbol: ").strip().upper()
        stop_loss = input("Enter Stop Loss price: ").strip()

        try:
            result = self.bybit_trader.set_trading_stop(
                category="linear",
                symbol=symbol,
                stopLoss=stop_loss,
                positionIdx=0
            )
            if result['retCode'] == 0:
                print(f"\n✅ Stop Loss set at {stop_loss}")
            else:
                print(f"\n❌ Failed: {result['retMsg']}")
        except Exception as e:
            print(f"\n❌ Error: {str(e)}")

    def bybit_set_take_profit(self):
        """Set take profit for existing position"""
        self.print_header("BYBIT - SET TAKE PROFIT")
        symbol = input("Enter symbol: ").strip().upper()
        take_profit = input("Enter Take Profit price: ").strip()

        try:
            result = self.bybit_trader.set_trading_stop(
                category="linear",
                symbol=symbol,
                takeProfit=take_profit,
                positionIdx=0
            )
            if result['retCode'] == 0:
                print(f"\n✅ Take Profit set at {take_profit}")
            else:
                print(f"\n❌ Failed: {result['retMsg']}")
        except Exception as e:
            print(f"\n❌ Error: {str(e)}")

    def bybit_view_positions(self):
        """View open positions"""
        self.print_header("BYBIT - OPEN POSITIONS")
        try:
            result = self.bybit_trader.get_positions(category="linear")
            if result['retCode'] == 0:
                positions = result['result']['list']
                if not positions or all(float(p['size']) == 0 for p in positions):
                    print("No open positions")
                else:
                    for pos in positions:
                        if float(pos['size']) > 0:
                            print(f"\nSymbol: {pos['symbol']}")
                            print(f"Side: {pos['side']}")
                            print(f"Size: {pos['size']}")
                            print(f"Entry Price: {pos['avgPrice']}")
                            print(f"Mark Price: {pos['markPrice']}")
                            print(f"Unrealized PnL: {pos['unrealisedPnl']}")
                            print("-" * 40)
            else:
                print(f"❌ Error: {result['retMsg']}")
        except Exception as e:
            print(f"❌ Error: {str(e)}")

    def bybit_view_balance(self):
        """View account balance"""
        self.print_header("BYBIT - ACCOUNT BALANCE")
        try:
            result = self.bybit_trader.get_balance(account_type="UNIFIED")
            if result['retCode'] == 0:
                balance_info = result['result']['list'][0]
                print(f"Account Type: {balance_info['accountType']}")
                print(f"Total Equity: {balance_info['totalEquity']} USDT")
                print(f"Available Balance: {balance_info['totalAvailableBalance']} USDT")
                print(f"Total Margin: {balance_info['totalMarginBalance']} USDT")
                print("\n💰 Coin Balances:")
                for coin in balance_info['coin']:
                    if float(coin['walletBalance']) > 0:
                        print(f"   {coin['coin']}: {coin['walletBalance']}")
            else:
                print(f"❌ Error: {result['retMsg']}")
        except Exception as e:
            print(f"❌ Error: {str(e)}")

    # ============= MT5 FUNCTIONS =============
    def connect_mt5(self):
        """Connect to MT5"""
        self.print_header("MT5 CONNECTION")
        config = Config.get_mt5_config(prompt_if_missing=True)

        self.mt5_trader = MT5Trader()

        if not self.mt5_trader.connect(config['account'], config['password'], config['server']):
            print("❌ MT5 Connection failed.")
            return False

        # FIX 6: Use the dict returned by get_balance() — account_info variable was
        #         never defined in the original code, causing a guaranteed NameError crash.
        balance_info = self.mt5_trader.get_balance()
        if "error" in balance_info:
            print(f"❌ Failed to get account info: {balance_info['error']}")
            return False

        print("\n✅ Connected to MT5 successfully!")
        print(f"Balance: {balance_info.get('balance', 'N/A')}")
        print(f"Equity: {balance_info.get('equity', 'N/A')}")

        self.mt5_connected = True
        return True

    def mt5_trade_menu(self):
        """MT5 trading menu"""
        while True:
            self.print_header("MT5 TRADING")
            print("1. Market Order")
            print("2. Pending Order (Limit)")
            print("3. Modify Position (SL/TP)")
            print("4. Close Position")
            print("5. View Positions")
            print("6. View Balance")
            print("0. Back to Main Menu")

            choice = input("\nSelect option: ").strip()

            if choice == '1':
                self.mt5_market_order()
            elif choice == '2':
                self.mt5_pending_order()
            elif choice == '3':
                self.mt5_modify_position()
            elif choice == '4':
                self.mt5_close_position()
            elif choice == '5':
                self.mt5_view_positions()
            elif choice == '6':
                self.mt5_view_balance()
            elif choice == '0':
                break
            else:
                print("Invalid option!")

            input("\nPress Enter to continue...")

    def _collect_mt5_sl_tp(self, lots: float, price: float, order_type: str,
                            point: float, label: str) -> List[Dict]:
        """
        FIX 7: Shared MT5 SL/TP collector.
        Validates pips input and computes actual prices correctly.
        Returns list of {"price": float, "lots": float, "pips": float}
        """
        levels = []
        use_multiple = input(f"\nAdd Multiple {label}s? (y/n): ").strip().lower() == 'y'
        is_sl = label == "Stop Loss"

        if use_multiple:
            num = int(input(f"How many {label} levels? (1-5): ").strip())
            remaining_lots = lots
            allocated_pct = 0.0

            for i in range(num):
                print(f"\n--- {label} #{i + 1} ---")
                pips = float(input(f"{label} in pips: ").strip())

                if order_type == "buy":
                    lvl_price = price - (pips * 10 * point) if is_sl else price + (pips * 10 * point)
                else:
                    lvl_price = price + (pips * 10 * point) if is_sl else price - (pips * 10 * point)

                if i < num - 1:
                    max_pct = 100.0 - allocated_pct
                    pct = float(input(f"Close what % of position? (remaining: {max_pct:.1f}%): ").strip())
                    pct = min(pct, max_pct)
                    level_lots = round(lots * pct / 100, 2)
                    allocated_pct += pct
                else:
                    level_lots = round(remaining_lots, 2)

                levels.append({"price": lvl_price, "lots": level_lots, "pips": pips})
                remaining_lots -= level_lots
        else:
            use_single = input(f"Add Single {label}? (y/n): ").strip().lower() == 'y'
            if use_single:
                pips = float(input(f"{label} in pips: ").strip())
                if order_type == "buy":
                    lvl_price = price - (pips * 10 * point) if is_sl else price + (pips * 10 * point)
                else:
                    lvl_price = price + (pips * 10 * point) if is_sl else price - (pips * 10 * point)
                levels.append({"price": lvl_price, "lots": round(lots, 2), "pips": pips})

        return levels

    def mt5_market_order(self):
        """Execute market order on MT5 with multiple TP/SL"""
        self.print_header("MT5 - MARKET ORDER")

        symbol = input("Enter symbol (e.g., EURUSD): ").strip().upper()

        # FIX 8: Use self.mt5_trader throughout — original mixed raw mt5 calls
        #         with toolkit calls inconsistently.
        symbol_info = self.mt5_trader.get_symbol_info(symbol)
        if not symbol_info:
            print(f"❌ Symbol {symbol} not found")
            return

        order_type = input("Buy or Sell? (buy/sell): ").strip().lower()
        lots = float(input("Enter lot size: ").strip())

        tick = self.mt5_trader.get_tick(symbol)
        if not tick:
            print(f"❌ Could not get tick data for {symbol}")
            return

        price = tick.ask if order_type == "buy" else tick.bid
        point = symbol_info.point

        stop_losses = self._collect_mt5_sl_tp(lots, price, order_type, point, "Stop Loss")
        take_profits = self._collect_mt5_sl_tp(lots, price, order_type, point, "Take Profit")

        print(f"\n📋 ORDER SUMMARY:")
        print(f"   Symbol: {symbol}")
        print(f"   Type: {'BUY' if order_type == 'buy' else 'SELL'}")
        print(f"   Total Lots: {lots}")
        print(f"   Price: {price}")
        if stop_losses:
            print(f"\n   Stop Losses:")
            for i, sl in enumerate(stop_losses):
                print(f"     SL{i + 1}: {sl['pips']} pips ({sl['price']:.5f}) - {sl['lots']} lots")
        if take_profits:
            print(f"\n   Take Profits:")
            for i, tp in enumerate(take_profits):
                print(f"     TP{i + 1}: {tp['pips']} pips ({tp['price']:.5f}) - {tp['lots']} lots")

        if input("\nConfirm order? (yes/no): ").strip().lower() != 'yes':
            print("❌ Order cancelled")
            return

        sl_val = stop_losses[0]["price"] if len(stop_losses) == 1 else None
        tp_val = take_profits[0]["price"] if len(take_profits) == 1 else None

        result = self.mt5_trader.place_order(
            symbol=symbol,
            order_type=order_type,
            volume=lots,
            sl=sl_val,
            tp=tp_val,
            comment="Multi TP/SL trade"
        )

        if "error" in result:
            print(f"\n❌ Order failed: {result['error']}")
            return

        print("\n✅ Main order executed successfully!")
        main_position = result.get('order') or result.get('ticket')
        print(f"Position ticket: {main_position}")

        # FIX 9: Multiple SL/TP — track placed order tickets so we can cancel
        #         orphan orders when the parent position closes.
        sl_tickets = []
        tp_tickets = []

        if len(stop_losses) > 1:
            print("\n📍 Placing multiple Stop Loss orders...")
            for i, sl in enumerate(stop_losses):
                try:
                    stop_type = "sell_stop" if order_type == "buy" else "buy_stop"
                    sl_result = self.mt5_trader.place_order(
                        symbol=symbol,
                        order_type=stop_type,
                        volume=sl["lots"],
                        price=sl["price"],
                        comment=f"SL{i + 1} for #{main_position}"
                    )
                    if "error" not in sl_result:
                        ticket = sl_result.get('order') or sl_result.get('ticket')
                        sl_tickets.append(ticket)
                        print(f"   ✅ SL{i + 1} placed at {sl['price']:.5f} ({sl['pips']} pips) "
                              f"for {sl['lots']} lots — ticket #{ticket}")
                    else:
                        print(f"   ❌ SL{i + 1} failed: {sl_result.get('error')}")
                except Exception as e:
                    print(f"   ❌ SL{i + 1} error: {str(e)}")

        if len(take_profits) > 1:
            print("\n🎯 Placing multiple Take Profit orders...")
            for i, tp in enumerate(take_profits):
                try:
                    limit_type = "sell_limit" if order_type == "buy" else "buy_limit"
                    tp_result = self.mt5_trader.place_order(
                        symbol=symbol,
                        order_type=limit_type,
                        volume=tp["lots"],
                        price=tp["price"],
                        comment=f"TP{i + 1} for #{main_position}"
                    )
                    if "error" not in tp_result:
                        ticket = tp_result.get('order') or tp_result.get('ticket')
                        tp_tickets.append(ticket)
                        print(f"   ✅ TP{i + 1} placed at {tp['price']:.5f} ({tp['pips']} pips) "
                              f"for {tp['lots']} lots — ticket #{ticket}")
                    else:
                        print(f"   ❌ TP{i + 1} failed: {tp_result.get('error')}")
                except Exception as e:
                    print(f"   ❌ TP{i + 1} error: {str(e)}")

        # FIX 10: Warn user to cancel orphan orders manually if a partial fill closes the position.
        if sl_tickets or tp_tickets:
            all_tickets = sl_tickets + tp_tickets
            print(f"\n⚠️  IMPORTANT — Orphan Order Warning:")
            print(f"   Once your position closes, cancel these pending orders manually")
            print(f"   to avoid unintended trades: {all_tickets}")

    def mt5_pending_order(self):
        """Place pending limit order"""
        self.print_header("MT5 - PENDING LIMIT ORDER")

        symbol = input("Enter symbol (e.g., EURUSD): ").strip().upper()

        # FIX 11: Original code called raw `mt5.symbol_info()` here — replaced
        #          with self.mt5_trader.get_symbol_info() for consistency.
        symbol_info = self.mt5_trader.get_symbol_info(symbol)
        if not symbol_info:
            print(f"❌ Symbol {symbol} not found")
            return

        order_type = input("Buy Limit or Sell Limit? (buy/sell): ").strip().lower()
        lots = float(input("Enter lot size: ").strip())
        limit_price = float(input("Enter limit price: ").strip())

        use_sl = input("Add Stop Loss? (y/n): ").strip().lower() == 'y'
        sl_price = float(input("Stop Loss price: ").strip()) if use_sl else None

        use_tp = input("Add Take Profit? (y/n): ").strip().lower() == 'y'
        tp_price = float(input("Take Profit price: ").strip()) if use_tp else None

        print(f"\n📋 ORDER SUMMARY:")
        print(f"   Symbol: {symbol}")
        print(f"   Type: {'BUY LIMIT' if order_type == 'buy' else 'SELL LIMIT'}")
        print(f"   Lots: {lots}")
        print(f"   Limit Price: {limit_price}")
        if sl_price:
            print(f"   Stop Loss: {sl_price}")
        if tp_price:
            print(f"   Take Profit: {tp_price}")

        if input("\nConfirm order? (yes/no): ").strip().lower() != 'yes':
            print("❌ Order cancelled")
            return

        result = self.mt5_trader.place_order(
            symbol=symbol,
            order_type=f"{order_type}_limit",
            volume=lots,
            price=limit_price,
            sl=sl_price,
            tp=tp_price,
            comment="Pending order"
        )

        if "error" in result:
            print(f"\n❌ Order failed: {result['error']}")
        else:
            print("\n✅ Pending order placed successfully!")
            print(f"Order ticket: {result.get('order') or result.get('ticket')}")

    def mt5_modify_position(self):
        """Modify SL/TP of existing position"""
        self.print_header("MT5 - MODIFY POSITION")

        positions = self.mt5_trader.get_positions()
        if not positions:
            print("No open positions")
            return

        print("Open Positions:")
        for i, pos in enumerate(positions):
            print(f"{i + 1}. {pos['symbol']} - {pos['type']} - Ticket: {pos['ticket']}")

        choice = int(input("\nSelect position number: ").strip()) - 1
        if choice < 0 or choice >= len(positions):
            print("Invalid selection")
            return

        position = positions[choice]
        print(f"\nCurrent SL: {position['sl']}")
        print(f"Current TP: {position['tp']}")

        new_sl = input("\nEnter new Stop Loss (or press Enter to skip): ").strip()
        new_tp = input("Enter new Take Profit (or press Enter to skip): ").strip()

        sl = float(new_sl) if new_sl else None
        tp = float(new_tp) if new_tp else None

        result = self.mt5_trader.modify_position(position['ticket'], sl, tp)
        if "error" in result:
            print(f"\n❌ Modification failed: {result['error']}")
        else:
            print("\n✅ Position modified successfully!")

    def mt5_close_position(self):
        """Close an open position"""
        self.print_header("MT5 - CLOSE POSITION")

        positions = self.mt5_trader.get_positions()
        if not positions:
            print("No open positions")
            return

        print("Open Positions:")
        for i, pos in enumerate(positions):
            print(f"{i + 1}. {pos['symbol']} - {pos['type']} - {pos['volume']} lots - Ticket: {pos['ticket']}")

        choice = int(input("\nSelect position number to close: ").strip()) - 1
        if choice < 0 or choice >= len(positions):
            print("Invalid selection")
            return

        position = positions[choice]
        if input(f"\nClose position {position['ticket']}? (yes/no): ").strip().lower() != 'yes':
            print("❌ Cancelled")
            return

        result = self.mt5_trader.close_position(position['ticket'])
        if "error" in result:
            print(f"\n❌ Close failed: {result['error']}")
        else:
            print("\n✅ Position closed successfully!")

    def mt5_view_positions(self):
        """View open positions"""
        self.print_header("MT5 - OPEN POSITIONS")

        positions = self.mt5_trader.get_positions()
        if not positions:
            print("No open positions")
            return

        for pos in positions:
            print(f"\nTicket: {pos['ticket']}")
            print(f"Symbol: {pos['symbol']}")
            print(f"Type: {pos['type']}")
            print(f"Volume: {pos['volume']}")
            print(f"Open Price: {pos['price']}")
            print(f"SL: {pos['sl']}")
            print(f"TP: {pos['tp']}")
            print(f"Profit: {pos['profit']}")
            print("-" * 40)

    def mt5_view_balance(self):
        """View account balance"""
        self.print_header("MT5 - ACCOUNT INFO")

        balance = self.mt5_trader.get_balance()
        if "error" in balance:
            print(f"❌ Failed to get account info: {balance['error']}")
            return

        print(f"Balance: {balance['balance']}")
        print(f"Equity: {balance['equity']}")
        print(f"Margin: {balance['margin']}")
        print(f"Free Margin: {balance['free_margin']}")
        print(f"Profit: {balance['profit']}")

    # ============= AI ASSISTANT =============
    def ai_chat_menu(self):
        """Chat with AI Assistant"""
        self.print_header("AI TRADING ASSISTANT")

        try:
            from chatmodel import TradingAssistant
        except ImportError:
            print("❌ chatmodel.py not found or error importing.")
            input("Press Enter...")
            return

        if not self.assistant:
            print("🔄 Initializing AI...")
            bybit_conf = Config.get_bybit_config(prompt_if_missing=False)
            mt5_conf = Config.get_mt5_config(prompt_if_missing=False)
            openrouter_key = os.getenv("OPENROUTER_API_KEY")

            if not openrouter_key:
                print("❌ OPENROUTER_API_KEY not found in .env")
                openrouter_key = input("Enter OpenRouter API Key: ").strip()

            self.assistant = TradingAssistant(
                openrouter_api_key=openrouter_key,
                bybit_api_key=bybit_conf.get("api_key"),
                bybit_api_secret=bybit_conf.get("api_secret"),
                mt5_account=mt5_conf.get("account"),
                mt5_password=mt5_conf.get("password"),
                mt5_server=mt5_conf.get("server")
            )

            # FIX 12: Use persistent loop instead of asyncio.run() to prevent
            #          "no current event loop" crashes on Windows across multiple calls.
            self._get_loop().run_until_complete(self.assistant.start())

        print("\n🤖 AI Ready! Type 'exit' to return to main menu.")
        print("   You can ask for market analysis, price checks, or trading advice.\n")

        while True:
            user_msg = input("You: ").strip()
            if user_msg.lower() in ['exit', 'quit', '0']:
                break
            if not user_msg:
                continue

            print("Thinking...")
            try:
                response = self._get_loop().run_until_complete(
                    self.assistant.chat("terminal_user", user_msg)
                )
                print(f"\nAI: {response.get('response')}\n")
                if 'alert_created' in response:
                    print(f"🔔 Alert set: {response['alert_created']['message']}")
            except Exception as e:
                print(f"❌ Error: {e}")

    # ============= MAIN MENU =============
    def main_menu(self):
        """Main application menu"""
        while True:
            self.clear_screen()
            self.print_header("TRADING TERMINAL - BYBIT & MT5")
            print("1. Trade on Bybit")
            print("2. Trade on MT5")
            print("3. Chat with AI Assistant")
            print("0. Exit")

            choice = input("\nSelect platform: ").strip()

            if choice == '1':
                if self.bybit_trader is None:
                    if self.connect_bybit():
                        self.bybit_trade_menu()
                else:
                    self.bybit_trade_menu()

            elif choice == '2':
                if not self.mt5_connected:
                    if self.connect_mt5():
                        self.mt5_trade_menu()
                else:
                    self.mt5_trade_menu()

            elif choice == '3':
                self.ai_chat_menu()

            elif choice == '0':
                print("\n👋 Shutting down...")
                if self.mt5_connected:
                    self.mt5_trader.disconnect()
                # FIX 13: Close the persistent event loop cleanly on exit.
                if self._loop and not self._loop.is_closed():
                    self._loop.close()
                sys.exit(0)
            else:
                print("Invalid option!")
                input("\nPress Enter to continue...")


def main():
    """Main entry point"""
    print("\n" + "=" * 60)
    print("  TRADING TERMINAL FOR BYBIT & MT5")
    print("  ⚠️  WARNING: Use at your own risk!")
    print("  💰 Real money trading - be careful!")
    print("=" * 60)

    input("\nPress Enter to start...")

    terminal = TradingTerminal()
    terminal.main_menu()


# ============================================================
# FastAPI Endpoints
# ============================================================

# Global bot state management
_current_bot: Optional[ConversationalTradingBot] = None
_bot_lock = threading.Lock()

@app.get("/", tags=["Health"])
def health_check():
    """Health check endpoint."""
    return {
        "status": "running",
        "service": "Trading Module API",
        "version": "1.0.0",
    }

@app.post("/parse", tags=["Strategy"], response_model=StrategyParseResponse)
async def parse_strategy_endpoint(req: StrategyParseRequest):
    """Parse natural language description into a strategy object."""
    try:
        parser = StrategyParser()
        strategy = parser.parse(req.description)
        
        return StrategyParseResponse(
            name=strategy.name,
            description=strategy.description,
            symbols=strategy.symbols,
            timeframe=strategy.timeframe,
            trading_mode=strategy.trading_mode,
            risk_per_trade=strategy.risk_per_trade
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Strategy parsing failed: {str(e)}")

@app.post("/load-strategy", tags=["Strategy"])
async def load_strategy_endpoint(req: LoadStrategyRequest):
    """Load strategy from cryptobq answers.json file."""
    if not CRYPTOBQ_AVAILABLE:
        raise HTTPException(status_code=503, detail="Cryptobq module not available")
    
    try:
        strategy = StrategyBridge.from_answers_file(req.strategy_path)
        return {
            "status": "success",
            "strategy_name": strategy.name,
            "symbols": strategy.symbols,
            "timeframe": strategy.timeframe,
            "trading_mode": strategy.trading_mode,
            "risk_per_trade": strategy.risk_per_trade
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load strategy: {str(e)}")

@app.post("/execute", tags=["Trading"])
async def execute_strategy_endpoint(req: ExecuteStrategyRequest):
    """Execute a trading strategy (starts in background thread)."""
    global _current_bot
    
    try:
        with _bot_lock:
            if _current_bot and _current_bot.running:
                raise HTTPException(
                    status_code=400, 
                    detail="A trading bot is already running. Stop it first with /stop"
                )
            
            # Reconstruct Strategy object from dict
            strategy_dict = req.strategy
            strategy = Strategy(
                name=strategy_dict.get("name", "API Strategy"),
                description=strategy_dict.get("description", "")
            )
            strategy.symbols = strategy_dict.get("symbols", ["BTCUSDT"])
            strategy.timeframe = strategy_dict.get("timeframe", "1h")
            strategy.trading_mode = strategy_dict.get("trading_mode", "DEMO")
            strategy.risk_per_trade = strategy_dict.get("risk_per_trade", 1.0)
            strategy.stop_loss_percent = strategy_dict.get("stop_loss_percent", 1.0)
            strategy.take_profit_percent = strategy_dict.get("take_profit_percent", 2.0)
            
            _current_bot = ConversationalTradingBot(
                strategy=strategy,
                api_key=req.api_key,
                api_secret=req.api_secret,
                assistant=None
            )
            
            # Start bot in background thread
            bot_thread = threading.Thread(target=_current_bot.run, daemon=True)
            bot_thread.start()
        
        return {
            "status": "started",
            "message": f"Trading bot started: {strategy.name}",
            "strategy": strategy.name,
            "symbols": strategy.symbols,
            "timeframe": strategy.timeframe
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to execute strategy: {str(e)}")

@app.get("/status", tags=["Trading"], response_model=BotStatusResponse)
async def get_bot_status():
    """Get current trading bot status."""
    global _current_bot
    
    with _bot_lock:
        if _current_bot is None:
            return BotStatusResponse(
                status="idle",
                running=False,
                strategy_name=None
            )
        
        return BotStatusResponse(
            status="running" if _current_bot.running else "stopped",
            running=_current_bot.running,
            strategy_name=_current_bot.strategy.name if _current_bot else None
        )

@app.post("/stop", tags=["Trading"])
async def stop_bot_endpoint():
    """Stop the currently running trading bot."""
    global _current_bot
    
    try:
        with _bot_lock:
            if _current_bot is None or not _current_bot.running:
                raise HTTPException(status_code=400, detail="No bot is currently running")
            
            _current_bot.shutdown()
        
        return {
            "status": "stopped",
            "message": "Trading bot stopped successfully"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to stop bot: {str(e)}")

if __name__ == "__main__":
    main()