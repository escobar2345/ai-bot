"""
Multi-Platform Trading Script for Bybit and MT5
Supports spot, futures trading on Bybit and forex/CFD trading on MT5
"""

import MetaTrader5 as mt5
from pybit.unified_trading import HTTP
import time
from datetime import datetime
from typing import Optional, Dict, List, Any
import json
import os
from dotenv import load_dotenv, set_key, find_dotenv


class Config:
    """Configuration for trading platforms"""

    # Load environment variables from .env file
    load_dotenv()

    # Trading Mode: "DEMO" or "LIVE"
    TRADING_MODE = os.getenv("TRADING_MODE", "DEMO")

    # Bybit Configuration - Demo Account (uses same API as live, just different sub-account)
    BYBIT_DEMO_API_KEY = os.getenv("BYBIT_DEMO_API_KEY")
    BYBIT_DEMO_API_SECRET = os.getenv("BYBIT_DEMO_API_SECRET")

    # Bybit Configuration - Live Account
    BYBIT_LIVE_API_KEY = os.getenv("BYBIT_LIVE_API_KEY")
    BYBIT_LIVE_API_SECRET = os.getenv("BYBIT_LIVE_API_SECRET")

    # MT5 Configuration - Demo Account
    MT5_DEMO_ACCOUNT = os.getenv("MT5_DEMO_ACCOUNT")
    MT5_DEMO_PASSWORD = os.getenv("MT5_DEMO_PASSWORD")
    MT5_DEMO_SERVER = os.getenv("MT5_DEMO_SERVER")

    # MT5 Configuration - Live Account
    MT5_LIVE_ACCOUNT = os.getenv("MT5_LIVE_ACCOUNT")
    MT5_LIVE_PASSWORD = os.getenv("MT5_LIVE_PASSWORD")
    MT5_LIVE_SERVER = os.getenv("MT5_LIVE_SERVER")

    @classmethod
    def set_trading_mode(cls, mode: str):
        """Set the trading mode to 'DEMO' or 'LIVE'."""
        mode = mode.upper()
        if mode in ["DEMO", "LIVE"]:
            cls.TRADING_MODE = mode
            print(f"Trading mode switched to: {mode}")
            # Also update the .env file
            dotenv_path = find_dotenv()
            if not dotenv_path:
                with open(".env", "w") as f:
                    pass
                dotenv_path = find_dotenv()
            if dotenv_path:
                set_key(dotenv_path, "TRADING_MODE", mode)
        else:
            print("Invalid mode. Please use 'DEMO' or 'LIVE'.")

    @classmethod
    def get_bybit_config(cls, prompt_if_missing: bool = True) -> Dict[str, Any]:
        """Get Bybit configuration based on trading mode, prompting if not found."""
        is_demo = cls.TRADING_MODE == "DEMO"
        
        if is_demo:
            api_key_env, api_secret_env = "BYBIT_DEMO_API_KEY", "BYBIT_DEMO_API_SECRET"
            api_key, api_secret = cls.BYBIT_DEMO_API_KEY, cls.BYBIT_DEMO_API_SECRET
        else:
            api_key_env, api_secret_env = "BYBIT_LIVE_API_KEY", "BYBIT_LIVE_API_SECRET"
            api_key, api_secret = cls.BYBIT_LIVE_API_KEY, cls.BYBIT_LIVE_API_SECRET

        if (not api_key or not api_secret) and prompt_if_missing:
            print(f"\n--- Bybit {cls.TRADING_MODE} API Setup ---")
            print(f"API Key/Secret for {cls.TRADING_MODE} mode not found in .env file.")
            api_key = input(f"Enter Bybit {cls.TRADING_MODE} API Key: ").strip()
            api_secret = input(f"Enter Bybit {cls.TRADING_MODE} API Secret: ").strip()
            
            dotenv_path = find_dotenv() or ".env"
            set_key(dotenv_path, api_key_env, api_key)
            set_key(dotenv_path, api_secret_env, api_secret)
            print("✅ API keys saved to .env file for future use.")

            if is_demo:
                cls.BYBIT_DEMO_API_KEY, cls.BYBIT_DEMO_API_SECRET = api_key, api_secret
            else:
                cls.BYBIT_LIVE_API_KEY, cls.BYBIT_LIVE_API_SECRET = api_key, api_secret

        return {"api_key": api_key, "api_secret": api_secret}

    @classmethod
    def get_mt5_config(cls, prompt_if_missing: bool = True) -> Dict[str, Any]:
        """Get MT5 configuration based on trading mode, prompting if not found."""
        if cls.TRADING_MODE == "DEMO":
            account, password, server = cls.MT5_DEMO_ACCOUNT, cls.MT5_DEMO_PASSWORD, cls.MT5_DEMO_SERVER
            account_env, password_env, server_env = "MT5_DEMO_ACCOUNT", "MT5_DEMO_PASSWORD", "MT5_DEMO_SERVER"
        else:
            account, password, server = cls.MT5_LIVE_ACCOUNT, cls.MT5_LIVE_PASSWORD, cls.MT5_LIVE_SERVER
            account_env, password_env, server_env = "MT5_LIVE_ACCOUNT", "MT5_LIVE_PASSWORD", "MT5_LIVE_SERVER"

        if (not all([account, password, server]) or "your_" in str(password)) and prompt_if_missing:
            print(f"\n--- MT5 {cls.TRADING_MODE} Setup ---")
            print(f"Account details for {cls.TRADING_MODE} mode not found or incomplete in .env file.")
            account = int(input(f"Enter MT5 {cls.TRADING_MODE} Account: ").strip())
            password = input(f"Enter MT5 {cls.TRADING_MODE} Password: ").strip()
            server = input(f"Enter MT5 {cls.TRADING_MODE} Server: ").strip()
            
            dotenv_path = find_dotenv() or ".env"
            set_key(dotenv_path, account_env, str(account))
            set_key(dotenv_path, password_env, password)
            set_key(dotenv_path, server_env, server)
            print("✅ MT5 credentials saved to .env file for future use.")

            if cls.TRADING_MODE == "DEMO":
                cls.MT5_DEMO_ACCOUNT, cls.MT5_DEMO_PASSWORD, cls.MT5_DEMO_SERVER = account, password, server
            else:
                cls.MT5_LIVE_ACCOUNT, cls.MT5_LIVE_PASSWORD, cls.MT5_LIVE_SERVER = account, password, server

        return {"account": int(account) if account else None, "password": str(password) if password else None, "server": str(server) if server else None}


class BybitTrader:
    """Handler for Bybit trading operations"""
    
    def __init__(self, api_key: str, api_secret: str, demo_mode: bool = False):
        self.session = HTTP(
            demo=demo_mode, # Use demo=True for paper trading on mainnet
            api_key=api_key,
            api_secret=api_secret
        )
        mode = "DEMO" if demo_mode else "LIVE"
        print(f"Bybit connected in {mode} mode")
        
    def get_balance(self, account_type: str = "UNIFIED", coin: Optional[str] = None) -> Dict:
        """Get account balance"""
        try:
            params = {"accountType": account_type}
            if coin:
                params["coin"] = coin
            response = self.session.get_wallet_balance(**params)
            return response
        except Exception as e:
            return {"error": str(e)}
    
    def place_order(self, 
                   category: str,
                   symbol: str,
                   side: str,
                   order_type: str,
                   qty: str,
                   price: Optional[str] = None,
                   time_in_force: str = "GTC",
                   stop_loss: Optional[str] = None,
                   take_profit: Optional[str] = None,
                   **kwargs) -> Dict:
        """
        Place an order on Bybit
        
        Args:
            category: "spot", "linear", "inverse"
            symbol: e.g., "BTCUSDT"
            side: "Buy" or "Sell"
            order_type: "Market" or "Limit"
            qty: Order quantity as string
            price: Price for limit orders
            time_in_force: "GTC", "IOC", "FOK"
            stop_loss: Stop loss price
            take_profit: Take profit price
        """
        try:
            params = {
                "category": category,
                "symbol": symbol,
                "side": side,
                "orderType": order_type,
                "qty": qty,
                "timeInForce": time_in_force
            }
            
            if order_type == "Limit" and price:
                params["price"] = price
            
            if stop_loss:
                params["stopLoss"] = stop_loss
            if take_profit:
                params["takeProfit"] = take_profit
                
            params.update(kwargs)
            response = self.session.place_order(**params)
            return response
        except Exception as e:
            return {"error": str(e)}

    def set_trading_stop(self, category: str, symbol: str, **kwargs) -> Dict:
        """Set stop loss or take profit for a position"""
        try:
            return self.session.set_trading_stop(
                category=category, symbol=symbol, **kwargs
            )
        except Exception as e:
            return {"error": str(e)}
    
    def get_positions(self, category: str = "linear", symbol: Optional[str] = None) -> Dict:
        """Get current positions"""
        try:
            params = {"category": category}
            if symbol:
                params["symbol"] = symbol
            response = self.session.get_positions(**params)
            return response
        except Exception as e:
            return {"error": str(e)}
    
    def close_position(self, category: str, symbol: str, side: str, qty: str) -> Dict:
        """Close a position"""
        close_side = "Sell" if side == "Buy" else "Buy"
        return self.place_order(
            category=category,
            symbol=symbol,
            side=close_side,
            order_type="Market",
            qty=qty
        )
    
    def get_orderbook(self, category: str, symbol: str, limit: int = 25) -> Dict:
        """Get order book data"""
        try:
            response = self.session.get_orderbook(
                category=category,
                symbol=symbol,
                limit=limit
            )
            return response
        except Exception as e:
            return {"error": str(e)}

    def get_api_key_information(self):
        """Get API key information to verify permissions."""
        try:
            return self.session.get_api_key_information()
        except Exception as e:
            return {"error": str(e)}

    def get_kline(self, **params):
        """Get kline data."""
        try:
            return self.session.get_kline(**params)
        except Exception as e:
            return {"error": str(e)}

    def get_tickers(self, **params) -> Dict:
        """Get tickers."""
        try:
            return self.session.get_tickers(**params)
        except Exception as e:
            return {"error": str(e)}


class MT5Trader:
    """Handler for MT5 trading operations"""
    
    def __init__(self):
        self.connected = False
        
    def connect(self, account: int, password: str, server: str) -> bool:
        """Connect to MT5"""
        if not mt5.initialize():
            print(f"MT5 initialization failed: {mt5.last_error()}")
            return False
        
        authorized = mt5.login(account, password=password, server=server)
        if authorized:
            self.connected = True
            account_info = mt5.account_info()
            account_type = "DEMO" if account_info.trade_mode == mt5.ACCOUNT_TRADE_MODE_DEMO else "LIVE"
            print(f"Connected to MT5 {account_type} account #{account} on {server}")
            return True
        else:
            print(f"MT5 login failed: {mt5.last_error()}")
            return False
    
    def disconnect(self):
        """Disconnect from MT5"""
        mt5.shutdown()
        self.connected = False
        print("Disconnected from MT5")
    
    def get_balance(self) -> Dict:
        """Get account balance"""
        if not self.connected:
            return {"error": "Not connected to MT5"}
        
        account_info = mt5.account_info()
        if account_info is None:
            return {"error": str(mt5.last_error())}
        
        return {
            "balance": account_info.balance,
            "equity": account_info.equity,
            "margin": account_info.margin,
            "free_margin": account_info.margin_free,
            "profit": account_info.profit
        }
    
    def place_order(self,
                   symbol: str,
                   order_type: str,
                   volume: float,
                   price: Optional[float] = None,
                   sl: Optional[float] = None,
                   tp: Optional[float] = None,
                   deviation: int = 20,
                   comment: str = "") -> Dict:
        """
        Place an order on MT5
        
        Args:
            symbol: e.g., "EURUSD"
            order_type: "buy", "sell", "buy_limit", "sell_limit", "buy_stop", "sell_stop"
            volume: Lot size
            price: Price for pending orders
            sl: Stop loss price
            tp: Take profit price
            deviation: Maximum price deviation in points
            comment: Order comment
        """
        if not self.connected:
            return {"error": "Not connected to MT5"}
        
        # Map order types
        order_type_map = {
            "buy": mt5.ORDER_TYPE_BUY,
            "sell": mt5.ORDER_TYPE_SELL,
            "buy_limit": mt5.ORDER_TYPE_BUY_LIMIT,
            "sell_limit": mt5.ORDER_TYPE_SELL_LIMIT,
            "buy_stop": mt5.ORDER_TYPE_BUY_STOP,
            "sell_stop": mt5.ORDER_TYPE_SELL_STOP
        }
        
        mt5_order_type = order_type_map.get(order_type.lower())
        if mt5_order_type is None:
            return {"error": f"Invalid order type: {order_type}"}
        
        # Get symbol info
        symbol_info = mt5.symbol_info(symbol)
        if symbol_info is None:
            return {"error": f"Symbol {symbol} not found"}
        
        if not symbol_info.visible:
            if not mt5.symbol_select(symbol, True):
                return {"error": f"Failed to select {symbol}"}
        
        # Set price for market orders
        if price is None:
            if "buy" in order_type.lower():
                price = mt5.symbol_info_tick(symbol).ask
            else:
                price = mt5.symbol_info_tick(symbol).bid
        
        # Prepare request
        request = {
            "action": mt5.TRADE_ACTION_DEAL if "limit" not in order_type.lower() and "stop" not in order_type.lower() else mt5.TRADE_ACTION_PENDING,
            "symbol": symbol,
            "volume": volume,
            "type": mt5_order_type,
            "price": price,
            "deviation": deviation,
            "magic": 234000,
            "comment": comment,
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        
        if sl:
            request["sl"] = sl
        if tp:
            request["tp"] = tp
        
        # Send order
        result = mt5.order_send(request)
        
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            return {
                "error": f"Order failed: {result.comment}",
                "retcode": result.retcode
            }
        
        return {
            "success": True,
            "order": result.order,
            "volume": result.volume,
            "price": result.price,
            "comment": result.comment
        }
    
    def get_positions(self, symbol: Optional[str] = None) -> List[Dict]:
        """Get open positions"""
        if not self.connected:
            return [{"error": "Not connected to MT5"}]
        
        if symbol:
            positions = mt5.positions_get(symbol=symbol)
        else:
            positions = mt5.positions_get()
        
        if positions is None:
            return []
        
        return [{
            "ticket": pos.ticket,
            "symbol": pos.symbol,
            "type": "buy" if pos.type == mt5.ORDER_TYPE_BUY else "sell",
            "volume": pos.volume,
            "price": pos.price_open,
            "sl": pos.sl,
            "tp": pos.tp,
            "profit": pos.profit,
            "comment": pos.comment
        } for pos in positions]
    
    def close_position(self, ticket: int) -> Dict:
        """Close a position by ticket"""
        if not self.connected:
            return {"error": "Not connected to MT5"}
        
        positions = mt5.positions_get(ticket=ticket)
        if not positions:
            return {"error": f"Position {ticket} not found"}
        
        position = positions[0]
        
        # Determine close type
        close_type = mt5.ORDER_TYPE_SELL if position.type == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY
        price = mt5.symbol_info_tick(position.symbol).bid if position.type == mt5.ORDER_TYPE_BUY else mt5.symbol_info_tick(position.symbol).ask
        
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": position.symbol,
            "volume": position.volume,
            "type": close_type,
            "position": ticket,
            "price": price,
            "deviation": 20,
            "magic": 234000,
            "comment": "Close position",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        
        result = mt5.order_send(request)
        
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            return {"error": f"Close failed: {result.comment}"}
        
        return {"success": True, "closed_ticket": ticket}

    def modify_position(self, ticket: int, sl: float = None, tp: float = None) -> Dict:
        """Modify SL/TP of a position"""
        if not self.connected:
            return {"error": "Not connected to MT5"}

        positions = mt5.positions_get(ticket=ticket)
        if not positions:
            return {"error": "Position not found"}
        
        symbol = positions[0].symbol
        
        request = {
            "action": mt5.TRADE_ACTION_SLTP,
            "position": ticket,
            "symbol": symbol,
            "sl": sl if sl is not None else positions[0].sl,
            "tp": tp if tp is not None else positions[0].tp,
        }
        
        result = mt5.order_send(request)
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            return {"error": f"Modification failed: {result.comment}"}
        
        return {"success": True}

    def get_symbol_info(self, symbol: str):
        """Get symbol information"""
        return mt5.symbol_info(symbol)

    def get_tick(self, symbol: str):
        """Get current price tick"""
        return mt5.symbol_info_tick(symbol)


class MultiPlatformTrader:
    """Main trader class managing both platforms"""
    
    def __init__(self, config: Config):
        bybit_config = config.get_bybit_config()
        self.bybit = BybitTrader(
            api_key=bybit_config["api_key"],
            api_secret=bybit_config["api_secret"],
            demo_mode=(config.TRADING_MODE == "DEMO")
        )
        self.mt5 = MT5Trader()
        self.config = config
        self.mt5_config = config.get_mt5_config()
        
        print("\n" + "=" * 60)
        print(f"TRADING MODE: {config.TRADING_MODE}")
        print("=" * 60)
        
    def connect_mt5(self) -> bool:
        """Connect to MT5"""
        return self.mt5.connect(
            self.mt5_config["account"],
            self.mt5_config["password"],
            self.mt5_config["server"]
        )
    
    def get_all_balances(self) -> Dict:
        """Get balances from both platforms"""
        return {
            "bybit": self.bybit.get_balance(),
            "mt5": self.mt5.get_balance()
        }
    
    def get_all_positions(self) -> Dict:
        """Get positions from both platforms"""
        return {
            "bybit": self.bybit.get_positions(),
            "mt5": self.mt5.get_positions()
        }
    
    def execute_strategy(self):
        """
        Example strategy execution
        Customize this method with your trading logic
        """
        print("=" * 50)
        print("Executing Multi-Platform Trading Strategy")
        print("=" * 50)
        
        # Get balances
        balances = self.get_all_balances()
        print("\n--- Account Balances ---")
        print(json.dumps(balances, indent=2))
        
        # Get positions
        positions = self.get_all_positions()
        print("\n--- Open Positions ---")
        print(json.dumps(positions, indent=2))
        
        # Example: Place orders (uncomment to use)
        # Bybit order
        # bybit_order = self.bybit.place_order(
        #     category="linear",
        #     symbol="BTCUSDT",
        #     side="Buy",
        #     order_type="Market",
        #     qty="0.001"
        # )
        # print(f"\nBybit Order: {bybit_order}")
        
        # MT5 order
        # mt5_order = self.mt5.place_order(
        #     symbol="EURUSD",
        #     order_type="buy",
        #     volume=0.01
        # )
        # print(f"\nMT5 Order: {mt5_order}")


def main():
    """Main execution function"""
    
    # Initialize configuration and allow user to select mode
    config = Config()
    mode_input = input(f"Enter trading mode (DEMO/LIVE) [current: {config.TRADING_MODE}]: ").strip().upper()
    if mode_input in ["DEMO", "LIVE"]:
        config.set_trading_mode(mode_input)
    
    # Create trader instance
    trader = MultiPlatformTrader(config)
    
    # Connect to MT5
    if not trader.connect_mt5():
        print("Failed to connect to MT5. Check your credentials.")
        return
    
    try:
        # Execute your trading strategy
        trader.execute_strategy()
        
        # Keep running or add your trading loop here
        # while True:
        #     trader.execute_strategy()
        #     time.sleep(60)  # Wait 60 seconds
        
    except KeyboardInterrupt:
        print("\nTrading stopped by user")
    except Exception as e:
        print(f"Error: {e}")
    finally:
        # Cleanup
        trader.mt5.disconnect()
        print("Disconnected from all platforms")


# ============================================================================
# 🚀 FASTAPI WRAPPER FOR CONFIGURATION MANAGEMENT
# ============================================================================

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any

# ── Pydantic Models ────────────────────────────────────────────────────────

class TradingModeRequest(BaseModel):
    """Request to set trading mode"""
    mode: str  # "DEMO" or "LIVE"


class CredentialsRequest(BaseModel):
    """Request to update trading credentials"""
    broker: str  # "bybit" or "mt5"
    api_key: Optional[str] = None
    api_secret: Optional[str] = None
    account: Optional[str] = None
    password: Optional[str] = None
    server: Optional[str] = None


class ConfigStatusResponse(BaseModel):
    """Current configuration status"""
    trading_mode: str
    bybit_configured: bool
    mt5_configured: bool
    bybit_demo_available: bool
    bybit_live_available: bool
    mt5_demo_available: bool
    mt5_live_available: bool


class AccountInfoResponse(BaseModel):
    """Account information from broker"""
    broker: str
    account_id: Optional[str]
    balance: Optional[float]
    available_balance: Optional[float]
    currency: Optional[str]
    status: str


# ── FastAPI App ────────────────────────────────────────────────────────────

app = FastAPI(
    title="Trading Configuration API",
    description="Manage trading configuration, credentials, and account settings",
    version="1.0.0"
)

# Add CORS middleware
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "Trading Configuration v1.0"}

@app.get("/status", response_model=ConfigStatusResponse)
async def get_config_status():
    """Get current trading configuration status"""
    try:
        return ConfigStatusResponse(
            trading_mode=Config.TRADING_MODE,
            bybit_configured=bool(Config.BYBIT_DEMO_API_KEY or Config.BYBIT_LIVE_API_KEY),
            mt5_configured=bool(Config.MT5_DEMO_ACCOUNT or Config.MT5_LIVE_ACCOUNT),
            bybit_demo_available=bool(Config.BYBIT_DEMO_API_KEY),
            bybit_live_available=bool(Config.BYBIT_LIVE_API_KEY),
            mt5_demo_available=bool(Config.MT5_DEMO_ACCOUNT),
            mt5_live_available=bool(Config.MT5_LIVE_ACCOUNT),
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get configuration status: {str(e)}"
        )

@app.post("/set-mode")
async def set_trading_mode(request: TradingModeRequest):
    """Switch between DEMO and LIVE trading mode"""
    try:
        if request.mode.upper() not in ["DEMO", "LIVE"]:
            raise HTTPException(
                status_code=400,
                detail="Mode must be 'DEMO' or 'LIVE'"
            )
        
        Config.set_trading_mode(request.mode.upper())
        
        return {
            "status": "success",
            "new_mode": Config.TRADING_MODE,
            "message": f"Trading mode switched to {request.mode.upper()}"
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to set trading mode: {str(e)}"
        )

@app.post("/set-credentials")
async def set_credentials(request: CredentialsRequest):
    """Update trading credentials for Bybit or MT5"""
    try:
        if request.broker.lower() == "bybit":
            if not request.api_key or not request.api_secret:
                raise HTTPException(
                    status_code=400,
                    detail="Bybit requires api_key and api_secret"
                )
            
            # Update in environment and config
            os.environ["BYBIT_DEMO_API_KEY"] = request.api_key
            os.environ["BYBIT_DEMO_API_SECRET"] = request.api_secret
            Config.BYBIT_DEMO_API_KEY = request.api_key
            Config.BYBIT_DEMO_API_SECRET = request.api_secret
            
            # Also update .env file
            env_file = find_dotenv()
            if env_file:
                set_key(env_file, "BYBIT_DEMO_API_KEY", request.api_key)
                set_key(env_file, "BYBIT_DEMO_API_SECRET", request.api_secret)
            
            return {
                "status": "success",
                "broker": "bybit",
                "message": "Bybit credentials updated successfully"
            }
            
        elif request.broker.lower() == "mt5":
            if not request.account or not request.password or not request.server:
                raise HTTPException(
                    status_code=400,
                    detail="MT5 requires account, password, and server"
                )
            
            # Update in environment and config
            os.environ["MT5_DEMO_ACCOUNT"] = str(request.account)
            os.environ["MT5_DEMO_PASSWORD"] = request.password
            os.environ["MT5_DEMO_SERVER"] = request.server
            Config.MT5_DEMO_ACCOUNT = str(request.account)
            Config.MT5_DEMO_PASSWORD = request.password
            Config.MT5_DEMO_SERVER = request.server
            
            # Also update .env file
            env_file = find_dotenv()
            if env_file:
                set_key(env_file, "MT5_DEMO_ACCOUNT", str(request.account))
                set_key(env_file, "MT5_DEMO_PASSWORD", request.password)
                set_key(env_file, "MT5_DEMO_SERVER", request.server)
            
            return {
                "status": "success",
                "broker": "mt5",
                "message": "MT5 credentials updated successfully"
            }
        else:
            raise HTTPException(
                status_code=400,
                detail="Broker must be 'bybit' or 'mt5'"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to set credentials: {str(e)}"
        )

@app.post("/test-connection")
async def test_connection(broker: str = "bybit"):
    """Test connection to trading broker"""
    try:
        if broker.lower() == "bybit":
            if not Config.BYBIT_DEMO_API_KEY:
                return {
                    "broker": "bybit",
                    "status": "not_configured",
                    "message": "Bybit credentials not configured"
                }
            
            try:
                bybit_client = HTTP(
                    testnet=True,
                    api_key=Config.BYBIT_DEMO_API_KEY,
                    api_secret=Config.BYBIT_DEMO_API_SECRET
                )
                # Try to fetch account info
                account_info = bybit_client.get_wallet_balance(accountType="UNIFIED")
                
                return {
                    "broker": "bybit",
                    "status": "connected",
                    "message": "Successfully connected to Bybit",
                    "account_info": account_info
                }
            except Exception as conn_error:
                return {
                    "broker": "bybit",
                    "status": "connection_failed",
                    "message": f"Connection failed: {str(conn_error)}"
                }
        
        elif broker.lower() == "mt5":
            if not Config.MT5_DEMO_ACCOUNT:
                return {
                    "broker": "mt5",
                    "status": "not_configured",
                    "message": "MT5 credentials not configured"
                }
            
            try:
                mt5_client = MT5Trader(
                    account=int(Config.MT5_DEMO_ACCOUNT),
                    password=Config.MT5_DEMO_PASSWORD,
                    server=Config.MT5_DEMO_SERVER
                )
                mt5_client.connect()
                account_info = mt5.account_info()
                mt5_client.disconnect()
                
                return {
                    "broker": "mt5",
                    "status": "connected",
                    "message": "Successfully connected to MT5",
                    "account": account_info._asdict() if account_info else None
                }
            except Exception as conn_error:
                return {
                    "broker": "mt5",
                    "status": "connection_failed",
                    "message": f"Connection failed: {str(conn_error)}"
                }
        else:
            raise HTTPException(
                status_code=400,
                detail="Broker must be 'bybit' or 'mt5'"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to test connection: {str(e)}"
        )

@app.get("/config")
async def get_full_config():
    """Get full configuration (without sensitive data)"""
    try:
        return {
            "trading_mode": Config.TRADING_MODE,
            "bybit": {
                "demo": {
                    "api_key_set": bool(Config.BYBIT_DEMO_API_KEY),
                    "api_secret_set": bool(Config.BYBIT_DEMO_API_SECRET)
                },
                "live": {
                    "api_key_set": bool(Config.BYBIT_LIVE_API_KEY),
                    "api_secret_set": bool(Config.BYBIT_LIVE_API_SECRET)
                }
            },
            "mt5": {
                "demo": {
                    "account_set": bool(Config.MT5_DEMO_ACCOUNT),
                    "password_set": bool(Config.MT5_DEMO_PASSWORD),
                    "server_set": bool(Config.MT5_DEMO_SERVER)
                },
                "live": {
                    "account_set": bool(Config.MT5_LIVE_ACCOUNT),
                    "password_set": bool(Config.MT5_LIVE_PASSWORD),
                    "server_set": bool(Config.MT5_LIVE_SERVER)
                }
            }
        }
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get configuration: {str(e)}"
        )


if __name__ == "__main__":
    main()