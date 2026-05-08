"""
🚀 INTEGRATED STRATEGY GENERATION + BACKTESTING ENGINE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

This script connects cryptobq.py (Strategy Generator) with cryptobacktest.py (Backtester)

WORKFLOW:
1. Generate a trading strategy via conversational AI (cryptobq.py)
2. Automatically backtest the generated strategy (cryptobacktest.py)
3. Display comprehensive backtest results
4. Save results to strategy folder

USAGE:
    python strategy_integration.py
    - Choose mode: Create new strategy or backtest existing one
    - If creating: Have a conversation with AI analyst
    - Strategy is automatically backtested after generation
"""

import os
import sys
import json
import importlib.util
from pathlib import Path
from typing import Optional, Dict, Tuple
from dataclasses import dataclass, asdict
import pandas as pd
import numpy as np
import logging

# ============================================================================
# IMPORTS FROM CUSTOM MODULES
# ============================================================================
from cryptobq import (
    StrategyConversationEngine,
    StrategyCodeGenerator,
    StrategyAnswers,
    save_strategy_package,
    load_answers,
    ConversationError,
    StrategyConfig
)

from cryptobacktest import (
    BacktestEngine,
    BybitDataFetcher,
    Timeframe,
    RiskSizingMethod,
    Strategy,
)

# ============================================================================
# PDF REPORT GENERATOR
# ============================================================================
try:
    from pdf import BacktestReportGenerator
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False
    logger_temp = logging.getLogger("StrategyIntegration")
    logger_temp.warning("PDF generation not available. Install reportlab: pip install reportlab")

# ============================================================================
# LOGGING SETUP
# ============================================================================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger("StrategyIntegration")


# ============================================================================
# CONFIGURATION
# ============================================================================
@dataclass
class BacktestConfig:
    """Configuration for backtesting generated strategies"""
    symbol: str = "BTCUSDT"
    timeframe: Timeframe = Timeframe.D1
    num_bars: int = 500
    initial_capital: float = 10_000.0
    commission: float = 0.001  # 0.1% Bybit spot trading fee
    slippage: float = 0.0005   # 0.05%
    position_size: float = 0.95
    use_stop_loss: bool = True
    stop_loss_pct: float = 0.02  # 2%
    use_take_profit: bool = True
    take_profit_pct: float = 0.04  # 4%
    sizing_method: RiskSizingMethod = RiskSizingMethod.FIXED_CAPITAL
    risk_per_trade: float = 0.02
    leverage: float = 1.0
    
    def to_dict(self) -> Dict:
        """Convert to dictionary, handling Enum types"""
        d = asdict(self)
        if isinstance(self.timeframe, Timeframe):
            d['timeframe'] = self.timeframe.display_name
        if isinstance(self.sizing_method, RiskSizingMethod):
            d['sizing_method'] = self.sizing_method.value
        return d


class StrategyLoader:
    """Load dynamically generated strategy code into Strategy class"""
    
    @staticmethod
    def load_strategy_from_folder(folder: Path) -> Tuple[Strategy, Dict, Dict]:
        """
        Load strategy from generated folder
        
        Returns:
            Tuple of (strategy_instance, strategy_info, answers)
        """
        strategy_code_file = folder / "strategy_code.py"
        strategy_info_file = folder / "strategy_info.json"
        answers_file = folder / "answers.json"
        
        if not strategy_code_file.exists():
            raise FileNotFoundError(f"strategy_code.py not found in {folder}")
        
        logger.info(f"📂 Loading strategy from: {folder.name}")
        
        # Load strategy info and answers
        with open(strategy_info_file, 'r') as f:
            strategy_info = json.load(f)
        
        with open(answers_file, 'r') as f:
            answers = json.load(f)
        
        # Dynamically load the strategy class
        spec = importlib.util.spec_from_file_location("generated_strategy", strategy_code_file)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        
        # Find the strategy class (usually UserStrategy or similar)
        strategy_class = None
        for name in dir(module):
            obj = getattr(module, name)
            if isinstance(obj, type) and issubclass(obj, Strategy) and obj != Strategy:
                strategy_class = obj
                break
        
        if strategy_class is None:
            raise ValueError("No Strategy subclass found in generated code")
        
        # Instantiate the strategy
        strategy = strategy_class()
        logger.info(f"✅ Strategy loaded: {strategy.name}")
        
        return strategy, strategy_info, answers


class StrategyBacktester:
    """Run backtest on generated strategy"""
    
    def __init__(self, config: BacktestConfig = None):
        self.config = config or BacktestConfig()
        self.fetcher = BybitDataFetcher()
    
    def fetch_data(self) -> pd.DataFrame:
        """Fetch historical data for backtesting"""
        logger.info(f"📊 Fetching {self.config.num_bars} bars of {self.config.symbol} @ {self.config.timeframe.display_name}")
        
        df = self.fetcher.get_klines(
            symbol=self.config.symbol,
            timeframe=self.config.timeframe,
            limit=self.config.num_bars
        )
        
        if df.empty:
            raise ValueError("No data fetched from Bybit")
        
        # Set timestamp as index
        if 'timestamp' in df.columns and 'timestamp' not in df.index.names:
            df.set_index('timestamp', inplace=True)
        
        logger.info(f"✅ Fetched {len(df)} candles from {df.index[0]} to {df.index[-1]}")
        return df
    
    def run_backtest(self, strategy: Strategy, data: pd.DataFrame) -> Dict:
        """Run backtest with the strategy"""
        logger.info(f"🚀 Running backtest with {strategy.name}...")
        logger.info(f"   Initial Capital: ${self.config.initial_capital:,.2f}")
        logger.info(f"   Commission: {self.config.commission*100:.3f}%")
        logger.info(f"   Slippage: {self.config.slippage*100:.3f}%")
        
        engine = BacktestEngine(
            initial_capital=self.config.initial_capital,
            commission=self.config.commission,
            slippage=self.config.slippage,
            position_size=self.config.position_size,
            risk_per_trade=self.config.risk_per_trade,
            sizing_method=self.config.sizing_method,
            use_stop_loss=self.config.use_stop_loss,
            stop_loss_pct=self.config.stop_loss_pct,
            use_take_profit=self.config.use_take_profit,
            take_profit_pct=self.config.take_profit_pct,
            leverage=self.config.leverage,
        )
        
        metrics = engine.run(data, strategy, self.config.timeframe.display_name)
        
        logger.info(f"✅ Backtest complete!")
        engine.print_summary(metrics)
        
        # Store engine for PDF generation
        self.last_engine = engine
        return metrics
    
    def save_backtest_results(self, folder: Path, metrics: Dict, config_used: Dict, strategy_name: str = "Strategy"):
        """Save backtest results to strategy folder and optionally generate PDF"""
        results_file = folder / "backtest_results.json"
        
        results = {
            "timestamp": pd.Timestamp.now().isoformat(),
            "backtest_config": config_used,
            "metrics": metrics,
            "status": "completed"
        }
        
        with open(results_file, 'w') as f:
            json.dump(results, f, indent=2, default=str)
        
        logger.info(f"💾 Backtest results saved to: {results_file}")
        
        # ── Generate PDF Report ────────────────────────────────────────────
        if PDF_AVAILABLE and hasattr(self, 'last_engine'):
            try:
                logger.info("📄 Generating PDF report...")
                
                pdf_gen = BacktestReportGenerator(output_dir=str(folder))
                
                # Create results dict for PDF with actual backtest data
                pdf_results = {
                    "metrics": metrics,
                    "trades": self.last_engine.trades,
                    "equity_curve": pd.DataFrame(self.last_engine.equity_curve),
                    "timeframe": config_used.get('timeframe', 'Unknown')
                }
                
                pdf_path = pdf_gen.generate(
                    results=pdf_results,
                    strategy_name=strategy_name,
                    symbol=config_used.get('symbol', 'UNKNOWN'),
                    decision_log=None
                )
                
                logger.info(f"✅ PDF report generated: {pdf_path}")
                print(f"  📄 PDF Report: {pdf_path}")
                
                # Save PDF path to results
                results['pdf_report'] = str(pdf_path)
                with open(results_file, 'w') as f:
                    json.dump(results, f, indent=2, default=str)
                    
            except Exception as e:
                logger.warning(f"PDF generation failed (continuing): {e}")


class StrategyIntegrationWorkflow:
    """Main workflow coordinating strategy generation and backtesting"""
    
    def __init__(self):
        self.config = BacktestConfig()
    
    def run_interactive(self):
        """Run full interactive workflow"""
        print("\n" + "="*70)
        print("  🚀  INTEGRATED STRATEGY GENERATOR + BACKTESTER")
        print("="*70)
        print("\n  What would you like to do?")
        print("  1. Create new strategy (chat with AI analyst)")
        print("  2. Backtest existing strategy (from saved folder)")
        print()
        
        choice = input("  Choice (1/2): ").strip()
        
        if choice == "1":
            self.create_and_backtest_new_strategy()
        elif choice == "2":
            self.backtest_existing_strategy()
        else:
            print("❌ Invalid choice")
            sys.exit(1)
    
    def create_and_backtest_new_strategy(self):
        """Generate new strategy and automatically backtest it"""
        
        # ── STEP 1: Get API Key ────────────────────────────────────────────
        api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
        
        if not api_key:
            print("\n  ⚠️  ANTHROPIC_API_KEY environment variable not set.")
            api_key = input("  Enter your Anthropic API key: ").strip()
        
        if not api_key:
            print("\n❌ No API key provided. Cannot start conversation.")
            sys.exit(1)
        
        # ── STEP 2: Generate Strategy ──────────────────────────────────────
        print("\n" + "="*70)
        print("  STEP 1: GENERATE STRATEGY")
        print("="*70)
        
        engine = StrategyConversationEngine(api_key=api_key)
        
        try:
            answers = engine.run_conversation()
        except ConversationError as e:
            print(f"\n❌ Conversation failed: {e}")
            sys.exit(1)
        
        # Generate code
        print("\n" + "="*70)
        print("  GENERATING STRATEGY CODE ...")
        print("="*70 + "\n")
        
        generator = StrategyCodeGenerator()
        strategy_code, strategy_info = generator.generate_strategy_class(answers)
        
        # Get strategy name
        strategy_name = input("\n  Name your strategy (e.g. 'MA Cross V1'): ").strip()
        strategy_name = strategy_name or "Unnamed_Strategy"
        
        # Save strategy package
        strategy_folder = save_strategy_package(answers, strategy_code, strategy_info, strategy_name)
        print(f"\n✅ Strategy package saved → {strategy_folder}")
        
        # ── STEP 3: Configure Backtest ─────────────────────────────────────
        print("\n" + "="*70)
        print("  STEP 2: CONFIGURE BACKTEST")
        print("="*70)
        
        self._configure_backtest()
        
        # ── STEP 4: Run Backtest ───────────────────────────────────────────
        print("\n" + "="*70)
        print("  STEP 3: RUNNING BACKTEST")
        print("="*70 + "\n")
        
        self._run_backtest_on_strategy(strategy_folder)
    
    def backtest_existing_strategy(self):
        """Backtest an existing strategy from a folder"""
        folder_path = input("\n  Path to strategy folder: ").strip()
        folder = Path(folder_path)
        
        if not folder.exists():
            print(f"❌ Folder not found: {folder}")
            sys.exit(1)
        
        if not (folder / "strategy_code.py").exists():
            print(f"❌ strategy_code.py not found in {folder}")
            sys.exit(1)
        
        # Configure backtest
        self._configure_backtest()
        
        # Run backtest
        print("\n" + "="*70)
        print("  RUNNING BACKTEST")
        print("="*70 + "\n")
        
        self._run_backtest_on_strategy(folder)
    
    def _configure_backtest(self):
        """Allow user to configure backtest parameters"""
        print(f"\n  Current Backtest Configuration:")
        print(f"    Symbol: {self.config.symbol}")
        print(f"    Timeframe: {self.config.timeframe.display_name}")
        print(f"    Bars: {self.config.num_bars}")
        print(f"    Initial Capital: ${self.config.initial_capital:,.2f}")
        
        modify = input("\n  Modify settings? (y/n): ").strip().lower()
        
        if modify == 'y':
            symbol = input(f"  Symbol [{self.config.symbol}]: ").strip()
            if symbol:
                self.config.symbol = symbol
            
            timeframe_choice = input(f"  Timeframe [{self.config.timeframe.display_name}] (H1/H4/D1/W1): ").strip().upper()
            if timeframe_choice:
                timeframe_map = {
                    'H1': Timeframe.H1, 'H4': Timeframe.H4,
                    'D1': Timeframe.D1, 'W1': Timeframe.W1
                }
                if timeframe_choice in timeframe_map:
                    self.config.timeframe = timeframe_map[timeframe_choice]
            
            num_bars = input(f"  Bars [{self.config.num_bars}]: ").strip()
            if num_bars:
                self.config.num_bars = int(num_bars)
            
            capital = input(f"  Initial Capital [${self.config.initial_capital:,.2f}]: ").strip()
            if capital:
                self.config.initial_capital = float(capital)
    
    def _run_backtest_on_strategy(self, strategy_folder: Path):
        """Load strategy and run backtest"""
        try:
            # Load strategy
            strategy, strategy_info, answers = StrategyLoader.load_strategy_from_folder(strategy_folder)
            
            # Run backtest
            backtester = StrategyBacktester(self.config)
            
            # Fetch data
            data = backtester.fetch_data()
            
            # Run backtest
            metrics = backtester.run_backtest(strategy, data)
            
            # Save results and generate PDF
            backtester.save_backtest_results(
                strategy_folder,
                metrics,
                self.config.to_dict(),
                strategy_name=strategy.name  # Pass strategy name for PDF
            )
            
            print("\n" + "="*70)
            print("  ✅ BACKTEST COMPLETE")
            print("="*70)
            print(f"\n  Strategy: {strategy.name}")
            print(f"  Folder: {strategy_folder}")
            print(f"  Final Return: {metrics['total_return']:.2f}%")
            print(f"  Total Trades: {metrics['total_trades']}")
            print(f"  Win Rate: {metrics['win_rate']:.2f}%")
            print("="*70 + "\n")
            
        except Exception as e:
            logger.error(f"❌ Backtest failed: {e}", exc_info=True)
            print(f"\n❌ Error: {e}")
            sys.exit(1)


# ============================================================================
# ENTRY POINT
# ============================================================================
if __name__ == "__main__":
    try:
        workflow = StrategyIntegrationWorkflow()
        workflow.run_interactive()
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)
