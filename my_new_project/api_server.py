"""
Main API Server for the Advanced Trading AI Assistant
Unified endpoint exposure for all trading modules via FastAPI
Now includes MCP-compatible endpoints for mcporter integration.
"""

from __future__ import annotations

import asyncio
import threading
import queue
import os
import json
import tempfile
from datetime import datetime
from typing import Optional, Dict, List, Any

from fastapi import FastAPI, HTTPException, UploadFile, File, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
import uvicorn
import numpy as np
import cv2
import sys

# --- CryptoBQ Integration ---
try:
    from cryptobq import app as cryptobq_app, StrategyConversationEngine
    CRYPTOBQ_AVAILABLE = True
except ImportError as e:
    print(f"[!] CryptoBQ module warning: {e}")
    CRYPTOBQ_AVAILABLE = False
    cryptobq_app = None
    StrategyConversationEngine = None

# --- CryptoBacktest Integration ---
try:
    from cryptobacktest import app as backtest_app, BacktestEngine
    BACKTEST_AVAILABLE = True
except ImportError as e:
    print(f"[!] CryptoBacktest module warning: {e}")
    BACKTEST_AVAILABLE = False
    backtest_app = None
    BacktestEngine = None

# --- PDF Integration ---
try:
    from pdf import BacktestReportGenerator, app as pdf_app
    PDF_AVAILABLE = True
except ImportError as e:
    print(f"[!] PDF module warning: {e}")
    PDF_AVAILABLE = False
    BacktestReportGenerator = None
    pdf_app = None

# --- Toolkit Integration ---
try:
    from toolkit import Config, BybitTrader, MT5Trader, app as toolkit_app
    TOOLKIT_AVAILABLE = True
except ImportError as e:
    print(f"[!] Toolkit module warning: {e}")
    TOOLKIT_AVAILABLE = False
    Config = None
    BybitTrader = None
    MT5Trader = None
    toolkit_app = None

# Import classes from other modules
try:
    from chatmodel import TradingAssistant
    CHATMODEL_AVAILABLE = True
except ImportError as e:
    print("[!] chatmodel.py not available. AI brain logic disabled.")
    CHATMODEL_AVAILABLE = False
    TradingAssistant = None

try:
    from eye import OpenRouterVision
    EYE_AVAILABLE = True
except ImportError as e:
    print(f"[!] eye.py not available. Vision disabled.")
    EYE_AVAILABLE = False
    OpenRouterVision = None

try:
    from cursormodel import UniversalBot
    CURSOR_AVAILABLE = True
    PYAUTOGUI_AVAILABLE = True
except ImportError as e:
    print(f"[!] cursormodel.py not available. Cursor control disabled.")
    CURSOR_AVAILABLE = False
    PYAUTOGUI_AVAILABLE = False
    UniversalBot = None

try:
    from GeminiLiveVoiceChat import VoiceChatAI
    VOICE_AVAILABLE = True
except ImportError as e:
    print(f"[!] GeminiLiveVoiceChat.py not available. Voice chat disabled.")
    VOICE_AVAILABLE = False
    VoiceChatAI = None

# --- Screen Share Integration (Flask - On-Demand Only) ---
try:
    from screenshare import app as screenshare_app
    SCREENSHARE_AVAILABLE = True
except ImportError as e:
    print(f"[!] screenshare.py not available: {e}")
    SCREENSHARE_AVAILABLE = False
    screenshare_app = None

# --- Trading Module Integration ---
try:
    from trade import TradingTerminal, load_and_execute_strategy
    TRADE_AVAILABLE = True
except ImportError as e:
    print(f"[!] trade.py not available: {e}")
    TRADE_AVAILABLE = False
    TradingTerminal = None
    load_and_execute_strategy = None

# --- Sub-App Mounting Configuration ---
ALLOW_SUB_APPS = True  # Set to False to disable mounting FastAPI sub-apps

# --- Pydantic Models for API Requests and Responses ---

class ChatRequest(BaseModel):
    user_id: str
    message: str
    symbol: Optional[str] = None
    visual_analysis_report: Optional[str] = None

class ChatResponse(BaseModel):
    response: str
    alert_created: Optional[Dict] = None

class UserRequest(BaseModel):
    user_id: str
    
class CursorMoveRequest(BaseModel):
    user_id: str
    x: int
    y: int

class CursorAnimateRequest(BaseModel):
    user_id: str
    type: str

class CursorClickRequest(BaseModel):
    user_id: str
    button: str # "left", "right", or "double"

class BacktestRequest(BaseModel):
    user_id: str
    strategy_description: str
    symbol: str = "BTCUSDT"
    data_source: str = "bybit"
    timeframe: str = "60"
    start_date: str
    end_date: str
    initial_capital: float = 10000.0
    position_size: float = 0.1
    api_key: Optional[str] = None
    use_ai_brain: bool = False

class TradeRequest(BaseModel):
    user_id: str
    strategy_description: str
    api_key: Optional[str] = None
    api_secret: Optional[str] = None
    mode: str = "DEMO"

class JudeBacktestRequest(BaseModel):
    user_id: str
    strategy_name: str = "My Jude Strategy"
    symbol: str = "BTCUSDT"
    timeframe: str = "24h"

class VisionAnalysisRequest(BaseModel):
    user_id: str

class VoiceServiceRequest(BaseModel):
    user_id: str

class StrategyGenerationRequest(BaseModel):
    user_id: str
    conversation: str
    symbol: Optional[str] = "BTCUSDT"
    timeframe: Optional[str] = "1h"
    api_key: Optional[str] = None

class StrategyGenerationResponse(BaseModel):
    strategy_id: str
    strategy_code: str
    strategy_description: str
    ready_for_backtest: bool

class PDFReportRequest(BaseModel):
    user_id: str
    backtest_results: Dict[str, Any]
    strategy_name: str
    symbol: str
    timeframe: str
    output_filename: str = "backtest_report.pdf"

class PDFReportResponse(BaseModel):
    success: bool
    pdf_path: str
    message: str

class StrategyExecutionRequest(BaseModel):
    user_id: str
    strategy_code: str
    symbol: str
    timeframe: str
    start_date: str
    end_date: str
    initial_capital: float = 10000.0
    position_size: float = 0.1
    generate_pdf: bool = False
    execute_trades: bool = False
    api_key: Optional[str] = None
    api_secret: Optional[str] = None

class StrategyExecutionResponse(BaseModel):
    status: str
    backtest_results: Optional[Dict] = None
    pdf_report_path: Optional[str] = None
    execution_message: str

class AccountBalanceRequest(BaseModel):
    user_id: str
    broker: str
    api_key: Optional[str] = None
    api_secret: Optional[str] = None

class AccountBalanceResponse(BaseModel):
    broker: str
    balance: float
    currency: str
    timestamp: str

class PositionsRequest(BaseModel):
    user_id: str
    broker: str
    api_key: Optional[str] = None
    api_secret: Optional[str] = None

class PositionsResponse(BaseModel):
    broker: str
    positions: List[Dict[str, Any]]
    total_value: float
    timestamp: str


# ============================================================
# MCP (Model Context Protocol) Models
# ============================================================

class MCPToolCallRequest(BaseModel):
    """
    Standard MCP tool call payload that mcporter sends.
    - tool:  the name of the tool to invoke (e.g. "chat", "run_backtest")
    - input: a dict of parameters for that tool
    """
    tool: str
    input: Dict[str, Any] = {}

class MCPToolInfo(BaseModel):
    name: str
    description: str
    input_schema: Dict[str, Any]

class MCPToolListResponse(BaseModel):
    tools: List[MCPToolInfo]

class MCPCallResponse(BaseModel):
    output: Any
    error: Optional[str] = None


# --- FastAPI App Initialization ---
app = FastAPI(
    title="Trading AI Assistant API",
    description="A unified API for the Trading Assistant, Vision Model, Virtual Cursor, Backtester, Voice Assistant, Trading Bot, Strategy Generator, and PDF Reports.",
    version="3.0.0",
)

# ============================================================
# CORS & Proxy Middleware Configuration
# ============================================================
# The following middleware configuration ensures compatibility with:
# 1. Local development (8000)
# 2. ngrok tunnels (public URLs with X-Forwarded-* headers)
# 3. Cross-origin requests from any client

# Import middleware classes first
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send

class NgrokHeaderMiddleware:
    """Middleware to handle ngrok-required headers and improve connection stability."""
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            # Add headers that help ngrok sessions stay alive
            headers = dict(scope.get("headers", []))
            if b"user-agent" not in headers:
                scope["headers"] = list(scope.get("headers", [])) + [(b"user-agent", b"api-server")]
            
            # Ensure Connection header is kept-alive for ngrok stability
            existing_headers = list(scope.get("headers", []))
            has_connection = any(h[0] == b"connection" for h in existing_headers)
            if not has_connection:
                scope["headers"] = existing_headers + [(b"connection", b"keep-alive")]
        
        await self.app(scope, receive, send)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add the ngrok-compatible middleware
app.add_middleware(NgrokHeaderMiddleware)

# Trust ngrok's forwarded headers
app.add_middleware(
    TrustedHostMiddleware, 
    allowed_hosts=["*"]
)


# ============================================================
# Health & Info Endpoints (accessible before full startup)
# ============================================================

@app.get("/", tags=["Health"], summary="API health check")
def health_check():
    """Quick health check endpoint. Returns 200 if the server is running."""
    return {
        "status": "running",
        "service": "Trading AI Assistant API",
        "version": "3.0.0",
        "accessible_via_ngrok": True,
    }


@app.get("/info", tags=["Health"], summary="API server info")
def server_info():
    """Returns detailed server info including setup instructions."""
    return {
        "status": "running",
        "service": "Trading AI Assistant API",
        "version": "3.0.0",
        "bindings": {
            "host": "0.0.0.0",
            "port": 8000,
            "localhost": "http://localhost:8000",
            "docs": "http://localhost:8000/docs",
        },
        "ngrok": {
            "note": "When running via ngrok tunnel, access the public URL provided by ngrok",
            "example": "https://your-ngrok-url.ngrok.io",
            "docs_via_ngrok": "https://your-ngrok-url.ngrok.io/docs",
        },
        "modules": {
            "cryptobq": CRYPTOBQ_AVAILABLE,
            "backtest_engine": BACKTEST_AVAILABLE,
            "pdf_reports": PDF_AVAILABLE,
            "toolkit": TOOLKIT_AVAILABLE,
            "chatmodel": CHATMODEL_AVAILABLE,
            "vision": EYE_AVAILABLE,
            "cursor": CURSOR_AVAILABLE,
            "voice": VOICE_AVAILABLE,
            "trading": TRADE_AVAILABLE,
        },
    }


# ============================================================
# SUB-APP MOUNTING (All FastAPI - safe to mount)
# ============================================================

if ALLOW_SUB_APPS:
    if CRYPTOBQ_AVAILABLE and cryptobq_app:
        app.mount("/cryptobq", cryptobq_app)
        print("[+] CryptoBQ service mounted at /cryptobq")

    if BACKTEST_AVAILABLE and backtest_app:
        app.mount("/backtest_engine", backtest_app)
        print("✅ Backtest Engine service mounted at /backtest_engine")

    if PDF_AVAILABLE and pdf_app:
        app.mount("/pdf", pdf_app)
        print("✅ PDF Report Generator service mounted at /pdf")

    if TOOLKIT_AVAILABLE and toolkit_app:
        app.mount("/config", toolkit_app)
        print("✅ Configuration Management service mounted at /config")
else:
    print("[⚠️] Sub-app mounting disabled")
    print("[ℹ️] Set ALLOW_SUB_APPS = True to enable sub-services")


# --- Global State Management ---
class AppState:
    def __init__(self):
        self.assistant: Optional[TradingAssistant] = None
        self.vision: Optional[OpenRouterVision] = None
        self.cursor_app: Optional[UniversalBot] = None
        self.cursor_command_queue = queue.Queue()
        self.cursor_thread: Optional[threading.Thread] = None
        self.cursor_stop_event = threading.Event()
        self.voice_service: Optional[VoiceChatAI] = None
        self.voice_thread: Optional[threading.Thread] = None
        self.trading_bot: Optional[ConversationalTradingBot] = None
        self.bot_thread: Optional[threading.Thread] = None
        self.strategy_engine: Optional[StrategyConversationEngine] = None
        self.backtest_engine: Optional[BacktestEngine] = None
        self.toolkit_config: Optional[Config] = None
        self.bybit_trader: Optional[BybitTrader] = None
        self.mt5_trader: Optional[MT5Trader] = None
        self.active_strategies: Dict[str, Dict[str, Any]] = {}
        self.last_backtest_results: Optional[Dict[str, Any]] = None
        self.screenshare_server: Optional[Any] = None  # Flask app for screenshare (on-demand)
        self.screenshare_thread: Optional[threading.Thread] = None

state = AppState()


# --- Helper Functions ---

def start_cursor_app_thread():
    if not CURSOR_AVAILABLE or not UniversalBot:
        print("[!] Cursor app not available.")
        return
    
    try:
        state.cursor_app = UniversalBot()
        print("[+] UniversalBot initialized successfully.")
    except Exception as e:
        print(f"[!] Failed to initialize cursor app: {e}")
        state.cursor_app = None
        return
    
    def process_command_queue():
        while not state.cursor_stop_event.is_set():
            try:
                command = state.cursor_command_queue.get(timeout=1)
                if not command:
                    continue
                action = command.get('action')
                try:
                    if action == 'move':
                        x, y = command.get('x'), command.get('y')
                        print(f"[info] Move cursor to ({x}, {y}) - Web browser automation only.")
                    elif action == 'animate':
                        anim_type = command.get('type')
                        print(f"[info] Animate cursor '{anim_type}' - Web browser automation only.")
                    elif action == 'stop':
                        print("[info] Stop animation request received.")
                    elif action == 'click':
                        button = command.get('button', 'left')
                        print(f"[info] {button} click command received.")
                    else:
                        print(f"[!] Unknown cursor action: {action}")
                except Exception as e:
                    print(f"[!] Error processing cursor command {action}: {e}")
            except queue.Empty:
                continue
            except Exception as e:
                print(f"[!] Unexpected error in cursor command queue: {e}")
                continue
    
    state.cursor_thread = threading.Thread(target=process_command_queue, daemon=True, name="CursorCommandProcessor")
    state.cursor_thread.start()
    print("[+] Cursor command processor thread started.")


def initialize_ngrok_async():
    """Initialize ngrok in a background thread so it doesn't block API startup."""
    try:
        from pyngrok import ngrok, conf
        
        print("\n[🔒 NGROK INITIALIZATION - Starting in background...]")
        
        # Check for both naming conventions
        auth_token = os.getenv("NGROK_AUTHTOKEN") or os.getenv("NGROK_AUTH_TOKEN")
        
        # IMPORTANT: Disable ngrok update checks to prevent "context deadline exceeded" warnings
        os.environ['NGROK_SKIP_BROWSER_WARNING'] = 'true'
        
        # Configure ngrok with PROPER HEARTBEAT settings to prevent timeout
        pyngrok_config = conf.PyngrokConfig(
            ngrok_path=None,
            max_logs=50,
            startup_timeout=30,
        )
        conf.set_default(pyngrok_config)
        
        # Set auth token if available
        if auth_token:
            ngrok.set_auth_token(auth_token)
            print("[+] ngrok auth token configured ✅")
        else:
            print("[⚠️] No NGROK_AUTHTOKEN set - using free tier (may disconnect frequently)")
        
        # Disable ngrok update checks
        try:
            ngrok_config_path = os.path.expanduser("~/.ngrok2")
            os.makedirs(ngrok_config_path, exist_ok=True)
            ngrok_yml_path = os.path.join(ngrok_config_path, "ngrok.yml")
            ngrok_config = "update: false\n"
            with open(ngrok_yml_path, 'w') as f:
                f.write(ngrok_config)
            print("[+] ngrok update check disabled")
        except Exception as e:
            print(f"[⚠️] Could not create ngrok config: {e}")
        
        # Connect ngrok
        try:
            tunnel = ngrok.connect(8000, bind_tls=True)
            public_url = tunnel.public_url
            print(f"\n✅ NGROK TUNNEL READY: {public_url}")
            print("[ℹ️] Update your Next.js .env.local:")
            print(f"    NEXT_PUBLIC_PYTHON_API_URL={public_url}")
            print(f"\n[ℹ️] Available endpoints:")
            print(f"    POST {public_url}/chat")
            print(f"    POST {public_url}/api/trading")
            print(f"    GET  {public_url}/docs\n")
        except Exception as e:
            print(f"⚠️ ngrok connection failed: {str(e)}")
            print("[ℹ️] API available at http://localhost:8000 (local only)")
            
    except ImportError:
        print("⚠️ pyngrok not installed")
    except Exception as e:
        print(f"⚠️ ngrok initialization error: {str(e)}")


def start_ngrok_in_background():
    """Start ngrok in daemon thread that won't block API startup."""
    ngrok_thread = threading.Thread(target=initialize_ngrok_async, daemon=True, name="NgrokInit")
    ngrok_thread.start()
    print("[🔄] ngrok will connect in background...")


# --- FastAPI Events ---

@app.on_event("startup")
async def startup_event():
    print("--- Starting API Server ---")
    
    openrouter_api_key = os.getenv('GEMINI_API_KEY') or os.getenv('GOOGLE_API_KEY') or os.getenv('OPENROUTER_API_KEY')
    bybit_api_key = os.getenv('BYBIT_API_KEY')
    bybit_api_secret = os.getenv('BYBIT_API_SECRET')
    mt5_account_str = os.getenv('MT5_ACCOUNT')
    mt5_password = os.getenv('MT5_PASSWORD')
    mt5_server = os.getenv('MT5_SERVER')
    
    if not openrouter_api_key:
        raise RuntimeError("GEMINI_API_KEY is not set.")

    print("Initializing Trading Assistant...")
    state.assistant = TradingAssistant(
        openrouter_api_key=openrouter_api_key,
        bybit_api_key=bybit_api_key,
        bybit_api_secret=bybit_api_secret,
        mt5_account=int(mt5_account_str) if mt5_account_str and mt5_account_str.isdigit() else None,
        mt5_password=mt5_password,
        mt5_server=mt5_server
    )
    await state.assistant.start()
    print("[+] Trading Assistant is ready.")

    print("Initializing Vision AI...")
    state.vision = OpenRouterVision()
    print("[+] Vision AI is ready.")

    if CRYPTOBQ_AVAILABLE and StrategyConversationEngine:
        print("Initializing Strategy Generator...")
        try:
            state.strategy_engine = StrategyConversationEngine(api_key=openrouter_api_key)
            print("✅ Strategy Generator is ready.")
        except Exception as e:
            print(f"⚠️ Strategy Generator initialization warning: {e}")

    if BACKTEST_AVAILABLE and BacktestEngine:
        print("Initializing Backtest Engine...")
        try:
            state.backtest_engine = BacktestEngine()
            print("✅ Backtest Engine is ready.")
        except Exception as e:
            print(f"⚠️ Backtest Engine initialization warning: {e}")

    if TOOLKIT_AVAILABLE and Config:
        print("Initializing Toolkit...")
        try:
            state.toolkit_config = Config()
            state.bybit_trader = BybitTrader(api_key=bybit_api_key, api_secret=bybit_api_secret)
            if mt5_account_str:
                state.mt5_trader = MT5Trader(
                    account=int(mt5_account_str),
                    password=mt5_password,
                    server=mt5_server
                )
            print("✅ Toolkit is ready.")
        except Exception as e:
            print(f"⚠️ Toolkit initialization warning: {e}")

    if PYAUTOGUI_AVAILABLE:
        print("Starting Virtual Cursor thread...")
        state.cursor_thread = threading.Thread(target=start_cursor_app_thread, daemon=True)
        state.cursor_thread.start()
        print("✅ Virtual Cursor is running.")
    else:
        print("⚠️ pyautogui not installed, virtual cursor disabled.")

    try:
        from pyngrok import ngrok, conf
        
        print("\n[🔒 NGROK INITIALIZATION]")
        print("[ℹ️] FastAPI-exclusive: Only this FastAPI server will use ngrok")
        print("[ℹ️] All sub-apps are FastAPI (mounted at /cryptobq, /backtest_engine, /pdf, /config)")
        print("[ℹ️] Screenshare (Flask) runs on separate port 5000 - use /screenshare/start to enable\n")
        
        # Check for both naming conventions
        auth_token = os.getenv("NGROK_AUTHTOKEN") or os.getenv("NGROK_AUTH_TOKEN")
        
        # IMPORTANT: Disable ngrok update checks to prevent "context deadline exceeded" warnings
        os.environ['NGROK_SKIP_BROWSER_WARNING'] = 'true'
        
        # Configure ngrok with PROPER HEARTBEAT settings to prevent timeout
        # These settings prevent "heartbeat timeout, terminating session" errors
        pyngrok_config = conf.PyngrokConfig(
            ngrok_path=None,  # Let pyngrok find ngrok automatically
            max_logs=50,
            startup_timeout=30,  # Allow time to start ngrok process
        )
        conf.set_default(pyngrok_config)
        
        # Set auth token if available
        if auth_token:
            ngrok.set_auth_token(auth_token)
            print("[+] ngrok auth token configured ✅")
            print("[ℹ️] Using paid tier - more stable & longer session duration")
        else:
            print("[⚠️] No NGROK_AUTHTOKEN set - using free tier")
            print("[ℹ️] Free tier may have intermittent disconnections")
            print("[ℹ️] Get your token from: https://dashboard.ngrok.com/auth/your-authtoken")
            print("[ℹ️] To fix heartbeat timeout errors, set NGROK_AUTHTOKEN in .env")
        
        # Disable ngrok update checks to prevent "context deadline exceeded" errors
        # This disables the automatic update check that tries to phone home to ngrok servers
        try:
            ngrok_config_path = os.path.expanduser("~/.ngrok2")
            os.makedirs(ngrok_config_path, exist_ok=True)
            ngrok_yml_path = os.path.join(ngrok_config_path, "ngrok.yml")
            
            # Create ngrok config with update check disabled
            ngrok_config = "update: false\n"
            with open(ngrok_yml_path, 'w') as f:
                f.write(ngrok_config)
            print("[+] ngrok update check disabled (no more timeout warnings)")
        except Exception as e:
            print(f"[⚠️] Could not create ngrok config: {e} (non-critical)")
        
        # Connect with custom options for stability
        try:
            # Using ngrok.connect with options to improve stability
            tunnel = ngrok.connect(
                8000, 
                bind_tls=True,
                options={
                    "name": "trading-api",  # Named tunnel for better tracking
                    "remote-addr": "127.0.0.1",  # Bind to localhost
                }
            )
            public_url = tunnel.public_url
            print(f"✅ ngrok tunnel established: {public_url}")
            print("[ℹ️] Use this URL in your Next.js client code")
            print("[ℹ️] Tunnel endpoints available:")
            print(f"    - Chat:     POST {public_url}/chat")
            print(f"    - Trading:  POST {public_url}/api/trading")
            print(f"    - Docs:     GET  {public_url}/docs")
            
        except Exception as tunnel_error:
            print(f"⚠️ Failed to establish ngrok tunnel: {str(tunnel_error)}")
            print("[ℹ️] Continuing without ngrok - API available at http://localhost:8000")
            print("[!] IMPORTANT: If you see 'heartbeat timeout' errors:")
            print("    1. Set NGROK_AUTHTOKEN in .env (free tier has connection issues)")
            print("    2. Check your internet connection")
            print("    3. Restart the server")
            
    except ImportError:
        print("⚠️ pyngrok not installed. Install with: pip install pyngrok")
        print("[ℹ️] Continuing without ngrok - API available at http://localhost:8000")
    except Exception as e:
        print(f"⚠️ Failed to initialize ngrok: {str(e)}")
        print("[ℹ️] Continuing without ngrok - API available at http://localhost:8000")
        print("[!] TROUBLESHOOTING ngrok heartbeat timeout:")
        print("    - Ensure NGROK_AUTHTOKEN is set in .env")
        print("    - Try restarting the server")
        print("    - Check: https://dashboard.ngrok.com/status")

    print("--- API Server is ready to accept requests ---")


@app.on_event("shutdown")
async def shutdown_event():
    print("--- Shutting down API Server ---")
    if state.assistant:
        await state.assistant.stop()
        print("👋 Trading Assistant stopped.")
    
    if state.cursor_app:
        try:
            state.cursor_stop_event.set()
            if hasattr(state.cursor_app, 'driver') and state.cursor_app.driver:
                state.cursor_app.driver.quit()
            if state.cursor_thread and state.cursor_thread.is_alive():
                state.cursor_thread.join(timeout=5)
            print("👋 Virtual Cursor stopped.")
        except Exception as e:
            print(f"[!] Error shutting down cursor app: {e}")

    if state.trading_bot and state.trading_bot.running:
        state.trading_bot.shutdown()
        print("👋 Trading Bot stopped.")
    
    if state.screenshare_thread and state.screenshare_thread.is_alive():
        print("[!] Screenshare (Flask) service stopping...")
        try:
            # Flask daemon threads will stop when main program exits
            state.screenshare_thread.join(timeout=3)
            print("👋 Screenshare service stopped.")
        except Exception as e:
            print(f"[!] Error stopping screenshare: {e}")
        
    print("--- Server shutdown complete ---")


# ============================================================
# EXISTING API ENDPOINTS (unchanged)
# ============================================================

@app.get("/")
def read_root():
    return {"message": "Welcome to the Trading AI Assistant API. See /docs for details."}


@app.post("/chat", response_model=ChatResponse)
async def handle_chat(request: ChatRequest):
    """Main endpoint to chat with the Trading Assistant."""
    if not state.assistant:
        raise HTTPException(status_code=503, detail="Trading Assistant not initialized.")
    try:
        response = await state.assistant.chat(
            user_id=request.user_id,
            message=request.message,
            symbol=request.symbol,
            visual_analysis_report=request.visual_analysis_report
        )
        return response
    except asyncio.TimeoutError:
        raise HTTPException(
            status_code=504, 
            detail="Chat service timeout. If using ngrok, check: 1) NGROK_AUTHTOKEN is set, 2) Connection is stable"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/vision/analyze-screen")
async def analyze_screen_image(user_id: str, file: UploadFile = File(...)):
    """Upload a screen capture image for analysis."""
    if not state.vision:
        raise HTTPException(status_code=503, detail="Vision AI not initialized.")
    if not file.content_type.startswith('image/'):
        raise HTTPException(status_code=400, detail="File provided is not an image.")
    try:
        contents = await file.read()
        nparr = np.frombuffer(contents, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        result = await state.vision.analyze_image(img, prompt="Analyze this screen capture.")
        return {"analysis_report": result.get("analysis", "No analysis generated.")}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing image: {str(e)}")


@app.post("/cursor/move", status_code=202)
def move_cursor(req: CursorMoveRequest):
    if not state.cursor_app:
        raise HTTPException(status_code=503, detail="Cursor model not ready.")
    state.cursor_command_queue.put({"action": "move", "x": req.x, "y": req.y})
    return {"message": f"Move command to ({req.x}, {req.y}) queued."}


@app.post("/cursor/animate", status_code=202)
def animate_cursor(req: CursorAnimateRequest):
    if not state.cursor_app:
        raise HTTPException(status_code=503, detail="Cursor model not ready.")
    state.cursor_command_queue.put({"action": "animate", "type": req.type})
    return {"message": f"Animate command '{req.type}' queued."}


@app.post("/cursor/click", status_code=202)
def click_cursor(req: CursorClickRequest):
    if not state.cursor_app:
        raise HTTPException(status_code=503, detail="Cursor model not ready.")
    state.cursor_command_queue.put({"action": "click", "button": req.button})
    return {"message": f"Click command '{req.button}' queued."}


@app.post("/jude_backtest")
async def run_jude_backtest(req: JudeBacktestRequest):
    try:
        from strategy import TradingStrategy
    except ImportError:
        raise HTTPException(status_code=500, detail="strategy.py with TradingStrategy class not found.")
    try:
        from jude import Backtester as JudeBacktester
        strategy_obj = TradingStrategy()
        credentials = {
            "bybit_key": os.getenv("BYBIT_API_KEY"),
            "bybit_secret": os.getenv("BYBIT_API_SECRET"),
            "mt5_login": int(os.getenv("MT5_ACCOUNT")) if os.getenv("MT5_ACCOUNT") else None,
            "mt5_password": os.getenv("MT5_PASSWORD"),
            "mt5_server": os.getenv("MT5_SERVER"),
        }
        backtester = JudeBacktester(timeframe=req.timeframe, strategy_name=req.strategy_name)
        results = backtester.run_backtest(req.symbol, strategy_obj, credentials)
        return {"status": "success", "results": results}
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/voice/start")
async def start_voice_service(request: VoiceServiceRequest):
    if state.voice_thread and state.voice_thread.is_alive():
        return {"status": "already running"}
    deepgram_key = os.getenv('DEEPGRAM_API_KEY')
    if not deepgram_key:
        raise HTTPException(status_code=500, detail="DEEPGRAM_API_KEY not set.")
    async def run_service():
        state.voice_service = VoiceChatAI()
        await state.voice_service.start_chat()
    def thread_target():
        asyncio.run(run_service())
    state.voice_thread = threading.Thread(target=thread_target, daemon=True)
    state.voice_thread.start()
    return {"status": "started"}


@app.post("/voice/stop")
async def stop_voice_service(request: VoiceServiceRequest):
    if state.voice_thread and state.voice_thread.is_alive():
        return {"status": "stop request received (thread will run until server restart)"}
    return {"status": "not running"}


@app.post("/trade/start")
async def start_trading_bot(req: TradeRequest):
    if state.bot_thread and state.bot_thread.is_alive():
        raise HTTPException(status_code=400, detail="A trading bot is already running.")
    parser = StrategyParser()
    strategy = parser.parse(req.strategy_description)
    strategy.trading_mode = req.mode
    try:
        api_key = req.api_key or os.getenv('BYBIT_API_KEY')
        api_secret = req.api_secret or os.getenv('BYBIT_API_SECRET')
        state.trading_bot = ConversationalTradingBot(strategy, api_key=api_key, api_secret=api_secret, assistant=state.assistant)
        state.bot_thread = threading.Thread(target=state.trading_bot.run, daemon=True)
        state.bot_thread.start()
        return {
            "status": "started",
            "strategy_name": strategy.name,
            "strategy_hash": strategy.strategy_hash,
            "mode": strategy.trading_mode,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to start trading bot: {str(e)}")


# NEW: /api/trading alias endpoint for Next.js compatibility
@app.post("/api/trading")
async def api_trading(req: TradeRequest):
    """Alias endpoint for /trade/start - for Next.js/client compatibility."""
    return await start_trading_bot(req)


@app.post("/trade/stop")
async def stop_trading_bot(request: UserRequest):
    if state.trading_bot and state.trading_bot.running:
        state.trading_bot.shutdown()
        return {"status": "stopping"}
    return {"status": "not running"}


@app.post("/trade/status")
async def get_bot_status(request: UserRequest):
    if state.trading_bot and state.trading_bot.running:
        return {
            "status": "running",
            "positions": state.trading_bot.state_manager.get_total_positions(),
            "strategy_hash": state.trading_bot.strategy.strategy_hash,
        }
    return {"status": "stopped"}


# ============================================================
# SCREENSHARE SERVICE ENDPOINTS (Flask - On-Demand Only)
# ============================================================

@app.post("/screenshare/start", status_code=202)
async def start_screenshare_service(request: UserRequest):
    """Start the Flask-based screenshare service on demand (port 5000)."""
    if not SCREENSHARE_AVAILABLE:
        raise HTTPException(status_code=503, detail="screenshare.py not available.")
    
    if state.screenshare_thread and state.screenshare_thread.is_alive():
        return {"status": "already running", "port": 5000}
    
    try:
        def run_screenshare():
            if screenshare_app:
                screenshare_app.run(host="0.0.0.0", port=5000, debug=False)
        
        state.screenshare_thread = threading.Thread(target=run_screenshare, daemon=True, name="ScreenshareServer")
        state.screenshare_thread.start()
        print("[+] Screenshare service started on port 5000")
        return {
            "status": "started",
            "port": 5000,
            "note": "Flask screenshare server is now running - access at http://localhost:5000"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to start screenshare: {str(e)}")


@app.post("/screenshare/stop", status_code=202)
async def stop_screenshare_service(request: UserRequest):
    """Stop the Flask-based screenshare service."""
    if not state.screenshare_thread or not state.screenshare_thread.is_alive():
        return {"status": "not running"}
    
    # Note: Flask doesn't have a built-in shutdown mechanism without using werkzeug
    # The daemon thread will stop when API server shuts down
    print("[!] Screenshare service will stop on next API server restart")
    return {
        "status": "stop requested",
        "note": "Screenshare will shut down when API server restarts or times out"
    }


@app.get("/screenshare/status", tags=["Screenshare"])
async def get_screenshare_status():
    """Check if screenshare service is running."""
    is_running = state.screenshare_thread and state.screenshare_thread.is_alive()
    return {
        "status": "running" if is_running else "stopped",
        "port": 5000 if is_running else None,
        "available": SCREENSHARE_AVAILABLE,
        "type": "Flask (On-Demand)"
    }


# ============================================================
# MCP ENDPOINTS — for mcporter integration
# ============================================================
#
# How it works:
#   1. mcporter calls GET /mcp/tools  → discovers all available tools
#   2. mcporter calls POST /mcp/call  → invokes a specific tool by name
#
# To register with mcporter, run:
#   mcporter add --name trading-ai --url http://localhost:8000 --transport http
# ============================================================

# --- Tool registry: defines every tool mcporter can discover and call ---
MCP_TOOLS: List[Dict[str, Any]] = [
    {
        "name": "chat",
        "description": "Send a message to the Trading AI Assistant and get an AI response. This is the main conversational interface.",
        "input_schema": {
            "type": "object",
            "properties": {
                "user_id":               {"type": "string", "description": "Unique identifier for the user session"},
                "message":               {"type": "string", "description": "The message or question to send to the AI"},
                "symbol":                {"type": "string", "description": "Optional trading symbol (e.g. BTCUSDT)"},
                "visual_analysis_report":{"type": "string", "description": "Optional screen analysis report to include as context"},
            },
            "required": ["user_id", "message"]
        }
    },
    {
        "name": "run_backtest",
        "description": "Run a strategy backtest on historical crypto data using the Jude backtesting engine.",
        "input_schema": {
            "type": "object",
            "properties": {
                "user_id":         {"type": "string",  "description": "Unique user session ID"},
                "strategy_name":   {"type": "string",  "description": "Name of the trading strategy"},
                "symbol":          {"type": "string",  "description": "Trading pair, e.g. BTCUSDT"},
                "timeframe":       {"type": "string",  "description": "Candle timeframe, e.g. 1h, 4h, 24h"},
            },
            "required": ["user_id", "strategy_name", "symbol", "timeframe"]
        }
    },
    {
        "name": "start_trade",
        "description": "Start a live or demo trading bot with a given strategy description.",
        "input_schema": {
            "type": "object",
            "properties": {
                "user_id":              {"type": "string", "description": "Unique user session ID"},
                "strategy_description": {"type": "string", "description": "Plain English description of the trading strategy"},
                "mode":                 {"type": "string", "description": "DEMO or LIVE", "enum": ["DEMO", "LIVE"]},
                "api_key":              {"type": "string", "description": "Optional Bybit API key (falls back to env var)"},
                "api_secret":           {"type": "string", "description": "Optional Bybit API secret (falls back to env var)"},
            },
            "required": ["user_id", "strategy_description"]
        }
    },
    {
        "name": "stop_trade",
        "description": "Stop the currently running trading bot.",
        "input_schema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "Unique user session ID"},
            },
            "required": ["user_id"]
        }
    },
    {
        "name": "trade_status",
        "description": "Get the current status of the trading bot including open positions.",
        "input_schema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "Unique user session ID"},
            },
            "required": ["user_id"]
        }
    },
    {
        "name": "start_voice",
        "description": "Start the Gemini Live voice chat assistant.",
        "input_schema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "Unique user session ID"},
            },
            "required": ["user_id"]
        }
    },
    {
        "name": "stop_voice",
        "description": "Stop the voice assistant.",
        "input_schema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "Unique user session ID"},
            },
            "required": ["user_id"]
        }
    },
    {
        "name": "cursor_move",
        "description": "Move the virtual cursor to a specific screen coordinate.",
        "input_schema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string",  "description": "Unique user session ID"},
                "x":       {"type": "integer", "description": "X coordinate in pixels"},
                "y":       {"type": "integer", "description": "Y coordinate in pixels"},
            },
            "required": ["user_id", "x", "y"]
        }
    },
    {
        "name": "cursor_click",
        "description": "Perform a mouse click (left, right, or double).",
        "input_schema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "Unique user session ID"},
                "button":  {"type": "string", "description": "Click type", "enum": ["left", "right", "double"]},
            },
            "required": ["user_id", "button"]
        }
    },
    {
        "name": "cursor_animate",
        "description": "Trigger a cursor animation sequence.",
        "input_schema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "Unique user session ID"},
                "type":    {"type": "string", "description": "Animation type identifier"},
            },
            "required": ["user_id", "type"]
        }
    },
]


@app.get(
    "/mcp/tools",
    response_model=MCPToolListResponse,
    summary="[MCP] List all available tools",
    tags=["MCP"],
)
def mcp_list_tools():
    """
    mcporter calls this endpoint to discover what tools your backend exposes.
    Run:  mcporter list --server trading-ai
    """
    return MCPToolListResponse(tools=[MCPToolInfo(**t) for t in MCP_TOOLS])


@app.post(
    "/mcp/call",
    response_model=MCPCallResponse,
    summary="[MCP] Call a tool by name",
    tags=["MCP"],
)
async def mcp_call_tool(request: MCPToolCallRequest):
    """
    mcporter sends every tool invocation here.
    Payload:  { "tool": "<tool_name>", "input": { ...params... } }

    Example via mcporter CLI:
        mcporter call --server trading-ai --tool chat \\
            --input '{"user_id": "u1", "message": "What is BTC doing today?"}'
    """
    tool = request.tool
    inp  = request.input

    try:
        # ── chat ──────────────────────────────────────────────────────────────
        if tool == "chat":
            if not state.assistant:
                return MCPCallResponse(error="Trading Assistant not initialized.")
            result = await state.assistant.chat(
                user_id=inp.get("user_id", "mcp_user"),
                message=inp["message"],
                symbol=inp.get("symbol"),
                visual_analysis_report=inp.get("visual_analysis_report"),
            )
            return MCPCallResponse(output=result)

        # ── run_backtest ───────────────────────────────────────────────────────
        elif tool == "run_backtest":
            try:
                from strategy import TradingStrategy
                from jude import Backtester as JudeBacktester
            except ImportError as e:
                return MCPCallResponse(error=f"Backtest modules not available: {e}")

            strategy_obj = TradingStrategy()
            credentials = {
                "bybit_key":    os.getenv("BYBIT_API_KEY"),
                "bybit_secret": os.getenv("BYBIT_API_SECRET"),
                "mt5_login":    int(os.getenv("MT5_ACCOUNT")) if os.getenv("MT5_ACCOUNT") else None,
                "mt5_password": os.getenv("MT5_PASSWORD"),
                "mt5_server":   os.getenv("MT5_SERVER"),
            }
            backtester = JudeBacktester(
                timeframe=inp.get("timeframe", "24h"),
                strategy_name=inp.get("strategy_name", "MCP Strategy")
            )
            results = backtester.run_backtest(
                inp.get("symbol", "BTCUSDT"), strategy_obj, credentials
            )
            return MCPCallResponse(output={"status": "success", "results": results})

        # ── start_trade ────────────────────────────────────────────────────────
        elif tool == "start_trade":
            if not TRADE_AVAILABLE:
                return MCPCallResponse(error="Trade module not available.")
            if state.bot_thread and state.bot_thread.is_alive():
                return MCPCallResponse(error="A trading bot is already running.")

            parser = StrategyParser()
            strategy = parser.parse(inp["strategy_description"])
            strategy.trading_mode = inp.get("mode", "DEMO")
            api_key    = inp.get("api_key")    or os.getenv("BYBIT_API_KEY")
            api_secret = inp.get("api_secret") or os.getenv("BYBIT_API_SECRET")

            state.trading_bot = ConversationalTradingBot(
                strategy, api_key=api_key, api_secret=api_secret, assistant=state.assistant
            )
            state.bot_thread = threading.Thread(target=state.trading_bot.run, daemon=True)
            state.bot_thread.start()
            return MCPCallResponse(output={
                "status": "started",
                "strategy_name": strategy.name,
                "mode": strategy.trading_mode,
            })

        # ── stop_trade ─────────────────────────────────────────────────────────
        elif tool == "stop_trade":
            if state.trading_bot and state.trading_bot.running:
                state.trading_bot.shutdown()
                return MCPCallResponse(output={"status": "stopping"})
            return MCPCallResponse(output={"status": "not running"})

        # ── trade_status ───────────────────────────────────────────────────────
        elif tool == "trade_status":
            if state.trading_bot and state.trading_bot.running:
                return MCPCallResponse(output={
                    "status": "running",
                    "positions": state.trading_bot.state_manager.get_total_positions(),
                    "strategy_hash": state.trading_bot.strategy.strategy_hash,
                })
            return MCPCallResponse(output={"status": "stopped"})

        # ── start_voice ────────────────────────────────────────────────────────
        elif tool == "start_voice":
            if not VOICE_AVAILABLE:
                return MCPCallResponse(error="Voice module not available.")
            if state.voice_thread and state.voice_thread.is_alive():
                return MCPCallResponse(output={"status": "already running"})
            deepgram_key = os.getenv("DEEPGRAM_API_KEY")
            if not deepgram_key:
                return MCPCallResponse(error="DEEPGRAM_API_KEY not set.")
            async def run_voice():
                state.voice_service = VoiceChatAI()
                await state.voice_service.start_chat()
            def voice_thread_target():
                asyncio.run(run_voice())
            state.voice_thread = threading.Thread(target=voice_thread_target, daemon=True)
            state.voice_thread.start()
            return MCPCallResponse(output={"status": "started"})

        # ── stop_voice ─────────────────────────────────────────────────────────
        elif tool == "stop_voice":
            if state.voice_thread and state.voice_thread.is_alive():
                return MCPCallResponse(output={"status": "stop requested"})
            return MCPCallResponse(output={"status": "not running"})

        # ── cursor_move ────────────────────────────────────────────────────────
        elif tool == "cursor_move":
            if not state.cursor_app:
                return MCPCallResponse(error="Cursor model not ready.")
            state.cursor_command_queue.put({"action": "move", "x": inp["x"], "y": inp["y"]})
            return MCPCallResponse(output={"message": f"Move to ({inp['x']}, {inp['y']}) queued."})

        # ── cursor_click ───────────────────────────────────────────────────────
        elif tool == "cursor_click":
            if not state.cursor_app:
                return MCPCallResponse(error="Cursor model not ready.")
            state.cursor_command_queue.put({"action": "click", "button": inp.get("button", "left")})
            return MCPCallResponse(output={"message": f"Click '{inp.get('button', 'left')}' queued."})

        # ── cursor_animate ─────────────────────────────────────────────────────
        elif tool == "cursor_animate":
            if not state.cursor_app:
                return MCPCallResponse(error="Cursor model not ready.")
            state.cursor_command_queue.put({"action": "animate", "type": inp["type"]})
            return MCPCallResponse(output={"message": f"Animate '{inp['type']}' queued."})

        # ── unknown tool ───────────────────────────────────────────────────────
        else:
            return MCPCallResponse(
                error=f"Unknown tool '{tool}'. Call GET /mcp/tools to see available tools."
            )

    except KeyError as e:
        return MCPCallResponse(error=f"Missing required input field: {e}")
    except Exception as e:
        return MCPCallResponse(error=f"Tool execution error: {str(e)}")


# ============================================================
# MCP Server Info — mcporter reads this on registration
# ============================================================

@app.get("/mcp", tags=["MCP"], summary="[MCP] Server info and tool count")
def mcp_server_info():
    """Returns basic info about this MCP server."""
    return {
        "name":        "trading-ai",
        "version":     "3.0.0",
        "description": "Advanced Trading AI Assistant MCP Server",
        "tool_count":  len(MCP_TOOLS),
        "tools_url":   "/mcp/tools",
        "call_url":    "/mcp/call",
        "transport":   "http",
    }


# --- Main Execution Block ---
if __name__ == "__main__":
    print("\n" + "="*70)
    print("TRADING AI ASSISTANT API SERVER")
    print("="*70 + "\n")
    
    print("🚀 LOCAL ACCESS:")
    print("  API Docs: http://127.0.0.1:8000/docs")
    print("  Health:   http://127.0.0.1:8000")
    print("  Info:     http://127.0.0.1:8000/info")
    
    print("\n📺 SCREENSHARE SERVICE (Flask - On-Demand):")
    print("  Start:  POST http://localhost:8000/screenshare/start  (runs on port 5000)")
    print("  Stop:   POST http://localhost:8000/screenshare/stop")
    print("  Status: GET  http://localhost:8000/screenshare/status")
    
    print("\n🌐 NGROK ACCESS (for remote clients):")
    print("  1. Start this server: python api_server.py")
    print("  2. In another terminal, start ngrok tunnel:")
    print("     ngrok http 8000")
    print("  3. Access via ngrok URL (e.g., https://your-ngrok-url.ngrok.io)")
    print("     - API Docs: https://your-ngrok-url.ngrok.io/docs")
    
    print("\n📡 MCP ENDPOINTS:")
    print("  GET  /mcp                     → Server info & tool count")
    print("  GET  /mcp/tools               → List all available tools")
    print("  POST /mcp/call                → Call a tool")
    
    print("\n🔧 SUB-APPS (All FastAPI - Always Available):")
    print("  GET  /cryptobq/docs           → Strategy Generator API")
    print("  GET  /backtest_engine/docs    → Backtest Engine API")
    print("  GET  /pdf/docs                → PDF Report Generator API")
    print("  GET  /config/docs             → Toolkit/Config API")
    
    print("\n" + "="*70 + "\n")
    
    uvicorn.run("api_server:app", host="0.0.0.0", port=8000, reload=True)
