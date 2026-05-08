"""
AI-Powered Trading Strategy Converter - v3.0 (Conversational Edition)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Instead of asking 7 rigid questions, this version holds a NATURAL
conversation with the user. The AI listens, asks smart follow-up
questions, and when it fully understands the strategy, it automatically
extracts all required fields and generates the Python strategy code.

Key upgrade over v2:
- Replaced rigid 7-question form with an AI chat loop
- Claude acts as a professional trading strategy analyst
- Detects when it has gathered enough information automatically
- Generates StrategyAnswers from the conversation summary
- All v2.0 improvements retained (logging, config, validation, security)
"""

# ============================================================================
# STANDARD LIBRARY IMPORTS
# ============================================================================
import json
import logging
import os
import re
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# ============================================================================
# THIRD-PARTY IMPORTS
# ============================================================================
import numpy as np
import pandas as pd
import requests
from gemini_client import GeminiClient
import asyncio
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, validator

# ============================================================================
# LOGGING CONFIGURATION
# ============================================================================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("StrategyConverter")


# ============================================================================
# LM STUDIO CONFIGURATION
# ============================================================================
LM_STUDIO_API_URL = os.environ.get("LM_STUDIO_API_URL", "http://localhost:1234/v1")
LM_STUDIO_API_KEY = os.environ.get("LM_STUDIO_API_KEY", "lm-studio")
LM_STUDIO_MODEL   = os.environ.get("LM_STUDIO_MODEL",   "google/gemma-3-1b")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")


# ============================================================================
# CONSTANTS
# ============================================================================
DEFAULT_MA_FAST: int = 20
DEFAULT_MA_SLOW: int = 50
DEFAULT_RSI_PERIOD: int = 14
DEFAULT_RSI_OVERSOLD: int = 30
DEFAULT_RSI_OVERBOUGHT: int = 70
DEFAULT_BOLLINGER_PERIOD: int = 20
DEFAULT_BOLLINGER_STD: float = 2.0
DEFAULT_VOLUME_MULTIPLIER: float = 1.5
DEFAULT_VOLUME_MA_PERIOD: int = 20
MAX_ANSWER_DISPLAY_LENGTH: int = 200
MAX_STRATEGY_NAME_LENGTH: int = 100
MAX_CONVERSATION_TURNS: int = 20
OUTPUT_DIR: Path = Path("strategy_outputs")

# AI powered by chatmodel OpenCodeAnalyzer (local LM Studio)
LOCAL_AI_MODEL = GEMINI_MODEL

# ============================================================================
# CUSTOM EXCEPTION HIERARCHY
# ============================================================================
class StrategyConverterError(Exception):
    """Base exception for all strategy converter errors."""

class StrategyParseError(StrategyConverterError):
    """Raised when strategy text cannot be parsed."""

class StrategyGenerationError(StrategyConverterError):
    """Raised when code generation fails."""

class StrategyIOError(StrategyConverterError):
    """Raised when saving or loading strategy files fails."""

class InvalidAnswerError(StrategyConverterError):
    """Raised when a user-provided answer fails validation."""

class ConversationError(StrategyConverterError):
    """Raised when the AI conversation fails or times out."""


# ============================================================================
# CONFIGURATION
# ============================================================================
@dataclass
class StrategyConfig:
    """Centralised configuration — replaces all magic numbers."""
    ma_fast: int = DEFAULT_MA_FAST
    ma_slow: int = DEFAULT_MA_SLOW
    rsi_period: int = DEFAULT_RSI_PERIOD
    rsi_oversold: int = DEFAULT_RSI_OVERSOLD
    rsi_overbought: int = DEFAULT_RSI_OVERBOUGHT
    bollinger_period: int = DEFAULT_BOLLINGER_PERIOD
    bollinger_std: float = DEFAULT_BOLLINGER_STD
    volume_multiplier: float = DEFAULT_VOLUME_MULTIPLIER
    volume_ma_period: int = DEFAULT_VOLUME_MA_PERIOD
    output_dir: Path = OUTPUT_DIR

    def validate(self) -> None:
        if self.ma_fast >= self.ma_slow:
            raise ValueError(f"ma_fast ({self.ma_fast}) must be less than ma_slow ({self.ma_slow}).")
        if not (0 < self.rsi_oversold < self.rsi_overbought < 100):
            raise ValueError("RSI thresholds must satisfy: 0 < oversold < overbought < 100.")
        if self.bollinger_std <= 0:
            raise ValueError("Bollinger Bands std_dev must be positive.")


# ============================================================================
# DATA MODELS
# ============================================================================
@dataclass
class StrategyAnswers:
    """
    Holds all extracted strategy fields.
    Validated and sanitised on creation.
    """
    bias: str
    analysis_part1: str
    analysis_part2: str
    confirmation: str
    invalidation: str
    flexibility: str
    no_trade_conditions: str

    MIN_LENGTH: int = field(default=10, init=False, repr=False)

    def __post_init__(self) -> None:
        for attr_name in [
            "bias", "analysis_part1", "analysis_part2",
            "confirmation", "invalidation", "flexibility", "no_trade_conditions"
        ]:
            value = getattr(self, attr_name).strip()
            if len(value) < self.MIN_LENGTH:
                raise InvalidAnswerError(
                    f"Field '{attr_name}' is too short (min {self.MIN_LENGTH} chars). Got: '{value}'"
                )
            setattr(self, attr_name, value)

    def to_dict(self) -> Dict[str, str]:
        return {
            "bias": self.bias,
            "analysis_part1": self.analysis_part1,
            "analysis_part2": self.analysis_part2,
            "confirmation": self.confirmation,
            "invalidation": self.invalidation,
            "flexibility": self.flexibility,
            "no_trade_conditions": self.no_trade_conditions,
        }

    def combined_text(self) -> str:
        return " ".join(self.to_dict().values()).lower()


# ============================================================================
# AI CONVERSATION ENGINE
# ============================================================================
class StrategyConversationEngine:
    """
    Drives a natural, free-flowing conversation with the user to
    extract their trading strategy. Uses the Anthropic API as the
    conversational brain. Replaces the rigid 7-question form entirely.
    """

    # System prompt that makes the AI a professional strategy analyst
    SYSTEM_PROMPT = """You are an expert trading strategy analyst and interviewer powered by Gemma 3.1B.
Your job is to have a NATURAL, friendly conversation with a trader to fully understand their trading strategy.

YOUR GOAL:
Extract enough information to fill these 7 areas (but DO NOT ask them as numbered questions):
1. Bias - How they decide market direction
2. Analysis Part 1 - What they study/wait for before a trade becomes interesting
3. Analysis Part 2 - What further narrows the setup
4. Confirmation - What confirms a valid entry
5. Invalidation - What breaks/invalidates the setup
6. Flexibility - Which parts of the strategy are flexible
7. No-trade conditions - When they would never trade

HOW TO BEHAVE:
- Start by warmly welcoming the trader and asking them to describe their strategy in their own words
- Listen carefully and ask smart, natural follow-up questions based on what they say
- If they mention an indicator, ask how they use it specifically
- If they mention entry conditions, ask about their exit/stop conditions
- Be conversational — never say "Question 3 of 7" or anything robotic
- Ask ONE follow-up question at a time, not multiple at once
- When you feel you have gathered enough information across all 7 areas, 
  say EXACTLY this phrase to signal you're done: "STRATEGY_COMPLETE"
  Then immediately output a JSON block like this (and nothing else after):

```json
{
  "bias": "...",
  "analysis_part1": "...",
  "analysis_part2": "...",
  "confirmation": "...",
  "invalidation": "...",
  "flexibility": "...",
  "no_trade_conditions": "..."
}
```

IMPORTANT: Only output STRATEGY_COMPLETE and the JSON when you are truly confident 
you understand all 7 areas well. Each field must be at least 2 sentences long.
If the user gives very short answers, gently probe deeper before concluding."""

    def __init__(self) -> None:
        """
        Initialize conversation engine with LM Studio client.
        Uses local Gemma 3.1B model running at http://localhost:1234/v1
        """
        self.client = GeminiClient(model=GEMINI_MODEL)
        self.conversation_history: List[Dict[str, str]] = []
        self.turn_count: int = 0
        print(f"✅ LM Studio connected: {LM_STUDIO_MODEL}")

    def _call_api(self, user_message: str) -> str:
        """
        Send conversation to local LM Studio (Gemma 3.1B).
        """
        self.conversation_history.append({
            "role": "user",
            "content": user_message
        })

        try:
            response_text = self.client.generate_from_messages(
                [{"role": "system", "content": self.SYSTEM_PROMPT}] + self.conversation_history,
                temperature=0.7
            )
            
            # Add to history
            self.conversation_history.append({
                "role": "assistant",
                "content": response_text
            })
            
            self.turn_count += 1
            return response_text
            
        except Exception as e:
            raise ConversationError(f"LM Studio error: {str(e)}")

    def _extract_strategy_json(self, response: str) -> Optional[Dict]:
        """
        Extract the JSON strategy block from the AI's final response.

        Args:
            response: The AI's final message containing the JSON block.

        Returns:
            Parsed strategy dictionary, or None if extraction fails.
        """
        try:
            # Find JSON block between ```json and ```
            json_match = re.search(r"```json\s*(\{.*?\})\s*```", response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group(1))

            # Fallback: try to find raw JSON object
            json_match = re.search(r"\{[^{}]*\"bias\"[^{}]*\}", response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group(0))

        except json.JSONDecodeError as e:
            logger.error("Failed to parse strategy JSON: %s", e)

        return None

    def run_conversation(self) -> StrategyAnswers:
        """
        Run the full interactive conversation loop in the terminal.
        The AI leads the conversation and signals when it's done.

        Returns:
            Populated and validated StrategyAnswers instance.

        Raises:
            ConversationError: If max turns exceeded or extraction fails.
        """
        print("\n" + "=" * 70)
        print("  🤖  AI STRATEGY ANALYST — CONVERSATIONAL MODE")
        print("=" * 70)
        print("  Chat naturally about your trading strategy.")
        print("  Type 'quit' at any time to exit.")
        print("=" * 70 + "\n")

        # Kick off the conversation with a greeting from the AI
        opening = self._call_api("Hello, I'm ready to discuss my trading strategy.")
        print(f"\n🤖 Analyst (Gemma): {opening}\n")

        while self.turn_count < MAX_CONVERSATION_TURNS:
            # Get user input
            try:
                user_input = input("👤 You: ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\n\nConversation ended by user.")
                sys.exit(0)

            if user_input.lower() in ("quit", "exit", "q"):
                print("\nConversation ended. Goodbye!")
                sys.exit(0)

            if not user_input:
                continue

            # Get AI response
            try:
                response = self._call_api(user_input)
            except ConversationError as e:
                logger.error("Conversation error: %s", e)
                print(f"\n❌ Error communicating with LM Studio: {e}")
                print(f"Make sure LM Studio is running at {LM_STUDIO_API_URL}")
                sys.exit(1)

            # Check if the AI has finished gathering information
            if "STRATEGY_COMPLETE" in response:
                print(f"\n🤖 Analyst (Gemma): {response.replace('STRATEGY_COMPLETE', '').strip()}\n")
                print("\n✅ Great! I now have everything I need to build your strategy.\n")

                # Extract the JSON from the response
                strategy_data = self._extract_strategy_json(response)

                if not strategy_data:
                    raise ConversationError(
                        "AI signalled completion but strategy JSON could not be extracted. "
                        "Please try again."
                    )

                # Validate and return
                try:
                    return StrategyAnswers(**strategy_data)
                except (TypeError, InvalidAnswerError) as e:
                    raise ConversationError(
                        f"Extracted strategy data is incomplete: {e}"
                    ) from e

            else:
                print(f"\n🤖 Analyst (Gemma): {response}\n")

        raise ConversationError(
            f"Conversation exceeded {MAX_CONVERSATION_TURNS} turns without completing. "
            "Please try again and provide more detailed answers."
        )


# ============================================================================
# STRATEGY PARSER
# ============================================================================
class StrategyParser:
    """Parses strategy text and extracts structured trading logic."""

    INDICATOR_PATTERNS: Dict[str, List[re.Pattern]] = {
        "moving_average": [re.compile(p) for p in [
            r"moving average", r"\bma\b", r"sma", r"ema",
            r"(\d+)[\s-]*(period|day|candle)", r"cross over", r"crossover",
        ]],
        "rsi": [re.compile(p) for p in [
            r"\brsi\b", r"relative strength", r"oversold", r"overbought",
            r"below\s+(\d+)", r"above\s+(\d+)",
        ]],
        "macd": [re.compile(p) for p in [
            r"\bmacd\b", r"signal line", r"histogram", r"divergence",
        ]],
        "bollinger": [re.compile(p) for p in [
            r"bollinger", r"\bbb\b", r"bands", r"upper band", r"lower band",
        ]],
        "volume": [re.compile(p) for p in [
            r"volume", r"high volume", r"low volume",
            r"volume spike", r"above average volume",
        ]],
        "support_resistance": [re.compile(p) for p in [
            r"support", r"resistance", r"key level",
            r"horizontal level", r"price level", r"zone",
        ]],
        "trend": [re.compile(p) for p in [
            r"uptrend", r"downtrend", r"trend", r"higher high",
            r"lower low", r"bullish", r"bearish",
        ]],
        "candlestick": [re.compile(p) for p in [
            r"candle", r"doji", r"hammer", r"engulfing",
            r"pin bar", r"rejection", r"wick",
        ]],
        "breakout": [re.compile(p) for p in [
            r"breakout", r"break above", r"break below", r"breakthrough",
        ]],
        "retracement": [re.compile(p) for p in [
            r"pullback", r"retrace", r"retest", r"correction",
        ]],
    }

    TREND_KEYWORDS = ["trend", "breakout", "momentum", "continuation", "follow"]
    REVERSION_KEYWORDS = ["reversion", "reversal", "oversold", "overbought", "extreme"]

    def extract_indicators(self, text: str) -> Dict[str, List[str]]:
        text_lower = text.lower()
        found: Dict[str, List[str]] = {}
        for indicator, patterns in self.INDICATOR_PATTERNS.items():
            for pattern in patterns:
                match = pattern.search(text_lower)
                if match:
                    numbers = re.findall(r"\d+", match.group())
                    found.setdefault(indicator, []).extend(numbers)
        return found

    def detect_bias_type(self, bias_text: str) -> str:
        text_lower = bias_text.lower()
        trend_score = sum(1 for kw in self.TREND_KEYWORDS if kw in text_lower)
        reversion_score = sum(1 for kw in self.REVERSION_KEYWORDS if kw in text_lower)
        if trend_score > reversion_score:
            return "trend_following"
        if reversion_score > trend_score:
            return "mean_reversion"
        return "neutral"

    def parse_strategy(self, answers: StrategyAnswers) -> Dict:
        try:
            all_text = answers.combined_text()
            return {
                "name": "Custom_User_Strategy",
                "bias_type": self.detect_bias_type(answers.bias),
                "indicators": self.extract_indicators(all_text),
                "entry_conditions": self.extract_indicators(answers.confirmation),
                "exit_conditions": self.extract_indicators(answers.invalidation),
                "no_trade_conditions": answers.no_trade_conditions,
                "flexibility_notes": answers.flexibility,
                "raw_answers": answers.to_dict(),
            }
        except Exception as exc:
            raise StrategyParseError(f"Failed to parse strategy: {exc}") from exc


# ============================================================================
# CODE GENERATOR
# ============================================================================
class StrategyCodeGenerator:
    """Generates clean, executable Python strategy code from parsed info."""

    def __init__(self, config: Optional[StrategyConfig] = None) -> None:
        self.config = config or StrategyConfig()
        self.config.validate()
        self.parser = StrategyParser()

    def _generate_indicator_code(self, indicators: Dict[str, List[str]]) -> str:
        lines: List[str] = []
        cfg = self.config

        if "moving_average" in indicators:
            nums = sorted(int(n) for n in indicators["moving_average"] if n)
            fast = nums[0] if len(nums) >= 1 else cfg.ma_fast
            slow = nums[1] if len(nums) >= 2 else cfg.ma_slow
        else:
            fast, slow = cfg.ma_fast, cfg.ma_slow

        lines += [
            f"        # Moving averages (fast={fast}, slow={slow})",
            f"        df['ma_fast'] = df['close'].rolling(window={fast}).mean()",
            f"        df['ma_slow'] = df['close'].rolling(window={slow}).mean()",
            f"        logger.info('MA {fast}/{slow}: %d valid rows', df['ma_fast'].notna().sum())",
        ]

        if "rsi" in indicators:
            nums = [int(n) for n in indicators["rsi"] if n]
            period = nums[0] if nums else cfg.rsi_period
            lines += [
                f"        # RSI (period={period})",
                f"        df['rsi'] = self._calculate_rsi(df['close'], {period})",
                f"        logger.info('RSI {period}: range %.2f-%.2f', df['rsi'].min(), df['rsi'].max())",
            ]

        if "macd" in indicators:
            lines += [
                "        # MACD",
                "        df['macd'], df['signal_line'], df['histogram'] = self._calculate_macd(df['close'])",
                "        logger.info('MACD: %d valid rows', df['macd'].notna().sum())",
            ]

        if "bollinger" in indicators:
            nums = [int(n) for n in indicators["bollinger"] if n]
            period = nums[0] if nums else cfg.bollinger_period
            lines += [
                f"        # Bollinger Bands (period={period})",
                f"        df['bb_upper'], df['bb_mid'], df['bb_lower'] = self._calculate_bollinger(df['close'], {period})",
            ]

        if "volume" in indicators:
            lines += [
                f"        # Volume analysis",
                f"        df['volume_ma'] = df['volume'].rolling(window={cfg.volume_ma_period}).mean()",
                f"        df['high_volume'] = df['volume'] > df['volume_ma'] * {cfg.volume_multiplier}",
            ]

        return "\n".join(lines)

    def _generate_signal_logic(self, strategy_info: Dict) -> str:
        indicators = strategy_info["indicators"]
        bias_type = strategy_info["bias_type"]
        cfg = self.config

        lines: List[str] = ["        df['signal'] = 0"]

        if bias_type == "trend_following":
            lines += [
                "",
                "        # Trend-following: hold in direction of MA alignment",
                "        df.loc[df['ma_fast'] > df['ma_slow'], 'signal'] = 1",
                "        df.loc[df['ma_fast'] < df['ma_slow'], 'signal'] = -1",
            ]
        else:
            lines += [
                "",
                "        # Crossover: trade on MA direction change",
                "        df['ma_cross'] = (df['ma_fast'] > df['ma_slow']).astype(int)",
                "        df['ma_cross_prev'] = df['ma_cross'].shift(1)",
                "        df.loc[(df['ma_cross'] == 1) & (df['ma_cross_prev'] == 0), 'signal'] = 1",
                "        df.loc[(df['ma_cross'] == 0) & (df['ma_cross_prev'] == 1), 'signal'] = -1",
            ]

        if "rsi" in indicators:
            raw_text = strategy_info["raw_answers"]["confirmation"].lower()
            rsi_nums = sorted(int(n) for n in re.findall(r"\b(\d+)\b", raw_text) if 0 < int(n) <= 100)
            oversold = rsi_nums[0] if rsi_nums else cfg.rsi_oversold
            overbought = rsi_nums[1] if len(rsi_nums) >= 2 else cfg.rsi_overbought

            if bias_type == "mean_reversion":
                lines += [
                    f"        df.loc[df['rsi'] < {oversold}, 'signal'] = 1",
                    f"        df.loc[df['rsi'] > {overbought}, 'signal'] = -1",
                ]
            else:
                lines += [
                    f"        df.loc[df['rsi'] < {oversold}, 'signal'] = 0",
                    f"        df.loc[df['rsi'] > {overbought}, 'signal'] = 0",
                ]

        lines += [
            "",
            "        buys  = int((df['signal'] == 1).sum())",
            "        sells = int((df['signal'] == -1).sum())",
            "        logger.info('Signals → Buys: %d | Sells: %d', buys, sells)",
            "        if buys == 0 and sells == 0:",
            "            logger.warning('No signals generated. Strategy conditions may be too strict.')",
        ]

        return "\n".join(lines)

    def _generate_helper_methods(self, indicators: Dict[str, List[str]]) -> str:
        methods: List[str] = []

        methods.append(f"""
    def _calculate_rsi(self, prices: pd.Series, period: int = {self.config.rsi_period}) -> pd.Series:
        \"\"\"Calculate RSI; NaN values filled with neutral 50.\"\"\"
        delta = prices.diff()
        gain = delta.where(delta > 0, 0.0).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0.0)).rolling(window=period).mean()
        rs = gain / loss.replace(0, np.nan)
        return (100 - (100 / (1 + rs))).fillna(50)""")

        if "macd" in indicators:
            methods.append("""
    def _calculate_macd(self, prices: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> Tuple[pd.Series, pd.Series, pd.Series]:
        \"\"\"Return (macd_line, signal_line, histogram).\"\"\"
        ema_fast = prices.ewm(span=fast, adjust=False).mean()
        ema_slow = prices.ewm(span=slow, adjust=False).mean()
        macd = ema_fast - ema_slow
        signal_line = macd.ewm(span=signal, adjust=False).mean()
        return macd, signal_line, macd - signal_line""")

        if "bollinger" in indicators:
            methods.append(f"""
    def _calculate_bollinger(self, prices: pd.Series, period: int = {self.config.bollinger_period}, std_dev: float = {self.config.bollinger_std}) -> Tuple[pd.Series, pd.Series, pd.Series]:
        \"\"\"Return (upper, middle, lower) Bollinger Band series.\"\"\"
        middle = prices.rolling(window=period).mean()
        std = prices.rolling(window=period).std()
        return middle + std * std_dev, middle, middle - std * std_dev""")

        return "\n".join(methods)

    def generate_strategy_class(self, answers: StrategyAnswers) -> Tuple[str, Dict]:
        try:
            strategy_info = self.parser.parse_strategy(answers)
            indicator_code = self._generate_indicator_code(strategy_info["indicators"])
            signal_code = self._generate_signal_logic(strategy_info)
            helper_methods = self._generate_helper_methods(strategy_info["indicators"])
            indicators_display = ", ".join(strategy_info["indicators"].keys()) or "Simple Moving Averages (default)"

            code = f'''
class GeneratedStrategy(Strategy):
    """
    Auto-generated strategy.
    Bias Type : {strategy_info["bias_type"]}
    Indicators: {indicators_display}
    """

    def __init__(self) -> None:
        super().__init__("Generated_{strategy_info["bias_type"]}")
        self.strategy_info: Dict = {json.dumps(strategy_info, indent=8)}
{helper_methods}

    def generate_signals(self, data: pd.DataFrame) -> pd.DataFrame:
        """Generate buy/sell signals."""
        df = data.copy()
        logger.info("Analysing %d bars ...", len(df))

{indicator_code}

{signal_code}

        return df
'''
            logger.info("Strategy class generated: type=%s | indicators=%s", strategy_info["bias_type"], indicators_display)
            return code, strategy_info

        except StrategyParseError:
            raise
        except Exception as exc:
            raise StrategyGenerationError(f"Code generation failed: {exc}") from exc


# ============================================================================
# FILE I/O
# ============================================================================
def _safe_strategy_folder(strategy_name: str, base_dir: Path) -> Path:
    safe_name = re.sub(r"[^\w\s-]", "", strategy_name).strip().replace(" ", "_")
    safe_name = safe_name[:MAX_STRATEGY_NAME_LENGTH]
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    folder = (base_dir / f"strategy_{safe_name}_{timestamp}").resolve()
    if not str(folder).startswith(str(base_dir.resolve())):
        raise StrategyIOError(f"Resolved path '{folder}' escapes the allowed output directory.")
    return folder


def save_strategy_package(
    answers: StrategyAnswers,
    strategy_code: str,
    strategy_info: Dict,
    strategy_name: str,
    config: Optional[StrategyConfig] = None,
) -> Path:
    cfg = config or StrategyConfig()
    try:
        folder = _safe_strategy_folder(strategy_name, cfg.output_dir)
        folder.mkdir(parents=True, exist_ok=True)

        (folder / "answers.json").write_text(json.dumps(answers.to_dict(), indent=2), encoding="utf-8")
        (folder / "strategy_info.json").write_text(json.dumps(strategy_info, indent=2), encoding="utf-8")

        header = (
            "# Auto-generated trading strategy\n"
            f"# Strategy Name: {strategy_name}\n"
            f"# Generated   : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
            "import logging\nfrom typing import Dict, Tuple\n"
            "import numpy as np\nimport pandas as pd\n"
            "from abc import ABC, abstractmethod\n\n"
            "logger = logging.getLogger(__name__)\n\n"
            "try:\n    from cryptobacktest import Strategy\n"
            "except ImportError:\n"
            "    class Strategy(ABC):\n"
            "        def __init__(self, name: str) -> None:\n"
            "            self.name = name\n\n"
            "        @abstractmethod\n"
            "        def generate_signals(self, data: pd.DataFrame) -> pd.DataFrame: ...\n\n"
        )
        (folder / "strategy_code.py").write_text(header + strategy_code, encoding="utf-8")

        readme = (
            f"# {strategy_name}\n\n"
            f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  \n"
            f"**Type:** {strategy_info['bias_type']}  \n"
            f"**Indicators:** {', '.join(strategy_info['indicators'].keys()) or 'Default MAs'}  \n\n"
            "## Strategy Q&A\n\n"
            + "\n\n".join(f"**{k.replace('_', ' ').title()}:**\n{v}" for k, v in answers.to_dict().items())
            + "\n\n## Files\n\n"
            "- `answers.json` — extracted strategy answers\n"
            "- `strategy_info.json` — parsed strategy data\n"
            "- `strategy_code.py` — executable strategy class\n"
        )
        (folder / "README.md").write_text(readme, encoding="utf-8")

        logger.info("Strategy package saved → %s", folder)
        return folder

    except StrategyIOError:
        raise
    except OSError as exc:
        raise StrategyIOError(f"File system error: {exc}") from exc


def load_answers(filepath: Path) -> StrategyAnswers:
    if not filepath.is_file():
        raise StrategyIOError(f"File not found: {filepath}")
    try:
        data = json.loads(filepath.read_text(encoding="utf-8"))
        return StrategyAnswers(**data)
    except (json.JSONDecodeError, TypeError, InvalidAnswerError) as exc:
        raise StrategyIOError(f"Failed to load answers: {exc}") from exc


# ============================================================================
# FASTAPI APPLICATION
# ============================================================================
app = FastAPI(title="CryptoBQ Strategy Generator", version="3.0.0")


class StrategyGenerationRequest(BaseModel):
    bias: str = Field(..., min_length=10)
    analysis_part1: str = Field(..., min_length=10)
    analysis_part2: str = Field(..., min_length=10)
    confirmation: str = Field(..., min_length=10)
    invalidation: str = Field(..., min_length=10)
    flexibility: str = Field(..., min_length=10)
    no_trade_conditions: str = Field(..., min_length=10)
    strategy_name: str = Field(default="My_Strategy", max_length=MAX_STRATEGY_NAME_LENGTH)

    @validator("strategy_name")
    @classmethod
    def sanitise_name(cls, v: str) -> str:
        return re.sub(r"[^\w\s-]", "", v).strip() or "My_Strategy"


@app.exception_handler(StrategyConverterError)
async def strategy_error_handler(request: Request, exc: StrategyConverterError) -> JSONResponse:
    status = 422 if isinstance(exc, (InvalidAnswerError, StrategyParseError)) else 500
    return JSONResponse(status_code=status, content={"error": type(exc).__name__, "detail": str(exc)})


@app.post("/generate")
def generate_strategy(request: StrategyGenerationRequest) -> Dict:
    try:
        answers = StrategyAnswers(**{
            k: v for k, v in request.dict().items() if k != "strategy_name"
        })
        generator = StrategyCodeGenerator()
        strategy_code, strategy_info = generator.generate_strategy_class(answers)
        return {"status": "success", "strategy_name": request.strategy_name, "strategy_info": strategy_info, "code": strategy_code}
    except StrategyConverterError:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ============================================================================
# DISPLAY HELPERS
# ============================================================================
def display_strategy_summary(strategy_info: Dict, answers: StrategyAnswers) -> None:
    print("\n" + "=" * 70)
    print("  📊  STRATEGY SUMMARY")
    print("=" * 70)
    print(f"\n  Type      : {strategy_info['bias_type'].upper().replace('_', ' ')}")

    if strategy_info["indicators"]:
        indicator_list = ", ".join(
            name.replace("_", " ").title() for name in strategy_info["indicators"]
        )
        print(f"  Indicators: {indicator_list}")
    else:
        print("  Indicators: Simple Moving Averages (default)")

    no_trade = answers.no_trade_conditions
    preview = no_trade[:MAX_ANSWER_DISPLAY_LENGTH]
    ellipsis = "..." if len(no_trade) > MAX_ANSWER_DISPLAY_LENGTH else ""
    print(f"\n  No-Trade  : {preview}{ellipsis}")
    print("\n" + "=" * 70)


# ============================================================================
# ENTRY POINT
# ============================================================================
if __name__ == "__main__":
    print("\n" + "=" * 70)
    print("  🚀  AI TRADING STRATEGY CONVERTER  v3.0")
    print("=" * 70)
    print("\n  1. Chat with AI analyst (conversational — recommended)")
    print("  2. Load from saved JSON file")
    print()

    mode = input("  Choice (1/2): ").strip()

    if mode == "2":
        filepath_str = input("  Path to answers.json (or strategy folder): ").strip()
        filepath = Path(filepath_str)
        if filepath.is_dir():
            filepath = filepath / "answers.json"
        answers = load_answers(filepath)
        print("\n✅ Answers loaded successfully.\n")

    else:
        # ── CONVERSATIONAL MODE (LM STUDIO) ──────────────────────────────
        # Verify LM Studio is running
        print(f"\n  🔗 Checking LM Studio at {LM_STUDIO_API_URL}...")
        try:
            response = requests.get(
                f"{LM_STUDIO_API_URL}/models",
                headers={"Authorization": f"Bearer {LM_STUDIO_API_KEY}"},
                timeout=5
            )
            if response.status_code != 200:
                print(f"\n❌ LM Studio not responding at {LM_STUDIO_API_URL}")
                print("   Make sure LM Studio is running and the model is loaded.")
                sys.exit(1)
            print(f"  ✅ LM Studio connected!\n")
        except Exception as e:
            print(f"\n❌ Cannot connect to LM Studio at {LM_STUDIO_API_URL}")
            print(f"   Error: {e}")
            print(f"   Make sure:")
            print(f"   1. LM Studio is running")
            print(f"   2. Model '{LM_STUDIO_MODEL}' is loaded")
            print(f"   3. API is available at http://localhost:1234/v1")
            sys.exit(1)

        engine = StrategyConversationEngine()

        try:
            answers = engine.run_conversation()
        except ConversationError as e:
            print(f"\n❌ Conversation failed: {e}")
            sys.exit(1)

    # ── GENERATE STRATEGY CODE ───────────────────────────────────────────
    print("\n" + "=" * 70)
    print("  ⚙️   GENERATING STRATEGY CODE ...")
    print("=" * 70 + "\n")

    generator = StrategyCodeGenerator()
    strategy_code, strategy_info = generator.generate_strategy_class(answers)
    display_strategy_summary(strategy_info, answers)

    print("\n" + "=" * 70)
    print("  📄  GENERATED CODE PREVIEW")
    print("=" * 70)
    print(strategy_code)

    strategy_name = input("\n  Name your strategy (e.g. 'MA Cross V1'): ").strip() or "Unnamed_Strategy"
    folder = save_strategy_package(answers, strategy_code, strategy_info, strategy_name)

    print(f"\n✅ Strategy package saved → {folder}")
    print("=" * 70)
    
    # ── AUTO-BACKTEST OPTION ───────────────────────────────────────────
    print("\n✨ Would you like to automatically backtest this strategy?")
    autotest = input("   Backtest now? (y/n): ").strip().lower()
    
    if autotest == 'y':
        print("\n" + "=" * 70)
        print("  🚀 LAUNCHING INTEGRATED BACKTESTER")
        print("=" * 70)
        print(f"\n  This will automatically load your strategy and run")
        print(f"  a backtest using historical market data.")
        print("")
        
        try:
            # Import backtester components
            from cryptobacktest import (
                BacktestEngine, BybitDataFetcher, Timeframe, 
                RiskSizingMethod, Strategy
            )
            import importlib.util
            
            # Load the generated strategy
            from strategy_integration import StrategyLoader, StrategyBacktester, BacktestConfig
            
            print("  📂 Loading strategy...")
            strategy, strat_info, strat_answers = StrategyLoader.load_strategy_from_folder(folder)
            
            # Get backtest parameters
            print("\n  Backtest Configuration:")
            symbol = input("    Symbol [BTCUSDT]: ").strip() or "BTCUSDT"
            timeframe_str = input("    Timeframe [D1] (H1/H4/D1/W1): ").strip().upper() or "D1"
            
            timeframe_map = {
                'H1': Timeframe.H1, 'H4': Timeframe.H4,
                'D1': Timeframe.D1, 'W1': Timeframe.W1
            }
            timeframe = timeframe_map.get(timeframe_str, Timeframe.D1)
            
            num_bars = input("    Number of bars [500]: ").strip()
            num_bars = int(num_bars) if num_bars else 500
            
            capital = input("    Initial capital [$10,000]: ").strip()
            capital = float(capital.replace('$', '').replace(',', '')) if capital else 10_000.0
            
            # Create config
            config = BacktestConfig(
                symbol=symbol,
                timeframe=timeframe,
                num_bars=num_bars,
                initial_capital=capital
            )
            
            # Run backtest
            backtester = StrategyBacktester(config)
            data = backtester.fetch_data()
            metrics = backtester.run_backtest(strategy, data)
            backtester.save_backtest_results(folder, metrics, config.to_dict())
            
            print("\n" + "=" * 70)
            print("  ✅ BACKTESTING COMPLETE!")
            print("=" * 70)
            print(f"  Results saved to: {folder / 'backtest_results.json'}")
            print("=" * 70)
            
            # ── AUTO-TRADE OPTION (after successful backtest) ───────────────────────
            print("\n✨ Would you like to execute this strategy with LIVE TRADING?")
            print("   ⚠️  Make sure to review backtest results first!")
            autotrade = input("   Trade now? (demo/live/skip): ").strip().lower()
            
            if autotrade in ['demo', 'live']:
                print("\n" + "=" * 70)
                print("  🚀 LAUNCHING LIVE TRADER")
                print("=" * 70)
                
                try:
                    # Import trade execution modules
                    from trade import StrategyBridge, ConversationalTradingBot, load_and_execute_strategy
                    
                    # Convert generated strategy to executable format
                    print("\n  📤 Converting strategy for execution...")
                    strategy = StrategyBridge.from_answers_file(f"{folder}/answers.json")
                    
                    # Get trading credentials
                    print("\n  🔑 Trading Configuration:")
                    api_key = input("    Bybit API Key: ").strip()
                    api_secret = input("    Bybit API Secret: ").strip()
                    
                    if not api_key or not api_secret:
                        print("\n  ⚠️  API credentials required. Skipping execution.")
                    else:
                        # Create and run trading bot
                        mode = "LIVE" if autotrade == 'live' else "DEMO"
                        print(f"\n  ⚡ Starting {mode} Trading...")
                        print(f"  Strategy: {strategy_name}")
                        print(f"  Symbols: {', '.join(strategy.symbols)}")
                        print(f"  Timeframe: {strategy.timeframe}")
                        
                        try:
                            bot = ConversationalTradingBot(strategy, api_key, api_secret)
                            bot.run()
                        except KeyboardInterrupt:
                            print("\n\n  ⏹️  Trading stopped by user.")
                            bot.shutdown()
                        except Exception as e:
                            print(f"\n  ❌ Trading execution error: {e}")
                            import traceback
                            traceback.print_exc()
                
                except ImportError as e:
                    print(f"\n  ⚠️  Trading requires trade.py module: {e}")
                except Exception as e:
                    print(f"\n  ⚠️  Trading setup failed: {e}")
                    import traceback
                    traceback.print_exc()
            
            else:
                print("\n  💡 Tip: You can trade this strategy later by running:")
                print(f"     python -c \"from trade import load_and_execute_strategy; load_and_execute_strategy('{folder}/answers.json', 'YOUR_API_KEY', 'YOUR_SECRET')\"")
            
        except ImportError as e:
            print(f"\n  ⚠️  Backtesting requires: pip install MetaTrader5")
            print(f"     or set GEMINI_API_KEY for AI-assisted backtesting")
            print(f"     Error: {e}")
        except Exception as e:
            print(f"\n  ⚠️  Backtesting failed: {e}")
            import traceback
            traceback.print_exc()
    
    else:
        print("\n  💡 Tip: Run backtesting later with:")
        print(f"     python strategy_integration.py")
        print(f"     Then choose option 2 to backtest this strategy")
        print("=" * 70)
