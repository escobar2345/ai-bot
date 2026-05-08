"""
MANUAL: How to Update api_server.py with WhatsApp Support

This file shows EXACTLY what lines to add and where in api_server.py

Follow these steps in order:
"""

# ============================================================================
# STEP 1: Add WhatsApp Import (add after line ~125)
# ============================================================================
# FIND THIS LINE:
#     from trade import ConversationalTradingBot, StrategyParser, load_and_execute_strategy

# ADD THIS BLOCK AFTER IT:
"""
# --- WhatsApp Integration ---
try:
    from whatsapp_integration import get_whatsapp_client
    WHATSAPP_AVAILABLE = True
except ImportError as e:
    print(f"[!] WhatsApp integration warning: {e}")
    WHATSAPP_AVAILABLE = False
    get_whatsapp_client = None
"""

# ============================================================================
# STEP 2: Add WhatsApp Pydantic Models (add after line ~165)
# ============================================================================
# FIND THIS LINE:
#     class PositionsResponse(BaseModel):

# ADD THIS BLOCK AFTER THE PositionsResponse CLASS DEFINITION:
"""
# --- NEW: WhatsApp Models ---
class WhatsAppSendRequest(BaseModel):
    user_id: str
    phone_number: str
    message: str
    media_url: Optional[str] = None

class WhatsAppSendResponse(BaseModel):
    success: bool
    message_id: Optional[str] = None
    status: str
    timestamp: str = None

class WhatsAppWebhookRequest(BaseModel):
    provider: str
    payload: Dict[str, Any]

class WhatsAppHistoryRequest(BaseModel):
    user_id: str
    phone_number: Optional[str] = None
"""

# ============================================================================
# STEP 3: Add WhatsApp to AppState (add after line ~200)
# ============================================================================
# FIND THIS LINE:
#     self.last_backtest_results: Optional[Dict[str, Any]] = None

# ADD THIS LINE AFTER IT:
"""
        self.whatsapp_client: Optional[Any] = None
"""

# ============================================================================
# STEP 4: Add WhatsApp Init to startup_event (add before line ~350)
# ============================================================================
# FIND THIS SECTION:
#     print("--- API Server is ready to accept requests ---")

# ADD THIS BLOCK BEFORE IT (inside startup_event function):
"""
    # --- Initialize WhatsApp Integration ---
    if WHATSAPP_AVAILABLE:
        print("Initializing WhatsApp Integration...")
        try:
            provider = os.getenv("WHATSAPP_PROVIDER", "twilio")
            state.whatsapp_client = await get_whatsapp_client(provider=provider)
            print(f"✅ WhatsApp Integration ({provider}) is ready.")
        except Exception as e:
            print(f"⚠️ WhatsApp Integration initialization warning: {e}")
"""

# ============================================================================
# STEP 5: Add WhatsApp Endpoints (add before line ~750, before main block)
# ============================================================================
# FIND THIS COMMENT:
#     # --- Main Execution Block ---

# ADD ALL THESE ENDPOINTS BEFORE THAT COMMENT:
"""
# --- WhatsApp Endpoints ---

@app.post("/whatsapp/send", response_model=WhatsAppSendResponse)
async def send_whatsapp_message(request: WhatsAppSendRequest, current_user: User = Depends(get_current_user)):
    \"\"\"Send a WhatsApp message.\"\"\"
    
    if not WHATSAPP_AVAILABLE:
        raise HTTPException(status_code=503, detail="WhatsApp integration not available.")
    
    try:
        provider = os.getenv("WHATSAPP_PROVIDER", "twilio")
        client = await get_whatsapp_client(provider=provider)
        
        result = await client.send_message(
            phone_number=request.phone_number,
            message=request.message,
            media_url=request.media_url
        )
        
        return WhatsAppSendResponse(
            success=result.get("success", False),
            message_id=result.get("data", {}).get("sid") if result.get("success") else None,
            status="sent" if result.get("success") else "failed",
            timestamp=datetime.now().isoformat()
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to send WhatsApp message: {str(e)}")

@app.post("/whatsapp/webhook")
async def whatsapp_webhook(request: WhatsAppWebhookRequest):
    \"\"\"Receive incoming WhatsApp messages via webhook.\"\"\"
    
    if not WHATSAPP_AVAILABLE:
        raise HTTPException(status_code=503, detail="WhatsApp integration not available.")
    
    try:
        provider = request.provider.lower()
        client = await get_whatsapp_client(provider=provider)
        
        # Process the incoming message
        message_data = await client.receive_message(request.payload)
        
        # Forward to your AI brain (Trading Assistant or other)
        if state.assistant and message_data.get("message"):
            ai_response = await state.assistant.chat(
                user_id=message_data.get("from"),
                message=message_data.get("message")
            )
            
            # Send AI response back via WhatsApp
            await client.send_message(
                phone_number=message_data.get("from"),
                message=ai_response.get("response", "Sorry, I couldn't generate a response.")
            )
        
        return {"status": "processed", "message_id": message_data.get("message_id")}
    except Exception as e:
        print(f"Webhook processing error: {e}")
        raise HTTPException(status_code=500, detail=f"Webhook processing failed: {str(e)}")

@app.get("/whatsapp/history")
async def get_whatsapp_history(user_id: str, phone_number: Optional[str] = None, current_user: User = Depends(get_current_user)):
    \"\"\"Get WhatsApp message history.\"\"\"
    
    if not WHATSAPP_AVAILABLE:
        raise HTTPException(status_code=503, detail="WhatsApp integration not available.")
    
    try:
        provider = os.getenv("WHATSAPP_PROVIDER", "twilio")
        client = await get_whatsapp_client(provider=provider)
        
        history = await client.get_message_history(phone_number=phone_number)
        return {"user_id": user_id, "messages": history, "count": len(history)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve history: {str(e)}")

@app.get("/whatsapp/status")
async def whatsapp_status(current_user: User = Depends(get_current_user)):
    \"\"\"Check WhatsApp integration status.\"\"\"
    
    return {
        "available": WHATSAPP_AVAILABLE,
        "provider": os.getenv("WHATSAPP_PROVIDER", "not configured"),
        "phone_number": os.getenv("WHATSAPP_PHONE_NUMBER", "not configured"),
        "connected": WHATSAPP_AVAILABLE and bool(os.getenv("WHATSAPP_TWILIO_API_KEY") or os.getenv("WHATSAPP_MESSAGEBIRD_API_KEY"))
    }
"""

# ============================================================================
# VERIFICATION CHECKLIST
# ============================================================================
"""
After making these changes, verify:

[ ] Line ~125: WhatsApp import block added
[ ] Line ~165: WhatsApp model classes added
[ ] Line ~200: whatsapp_client in AppState
[ ] Line ~350: WhatsApp initialization in startup_event
[ ] Line ~750: Five WhatsApp endpoints added
[ ] No syntax errors: python -m py_compile api_server.py
[ ] Server starts: python -m uvicorn api_server:app --reload
[ ] Check /docs for new endpoints: http://localhost:8000/docs
"""

# ============================================================================
# TESTING AFTER UPDATE
# ============================================================================
"""
1. Start server:
   python -m uvicorn api_server:app --reload

2. Check endpoints added:
   curl http://localhost:8000/whatsapp/status

3. Check in Swagger UI:
   http://localhost:8000/docs
   Look for /whatsapp/* endpoints

4. Run integration test:
   python test_integration.py
"""

# ============================================================================
# ALTERNATIVE: Use sed for automated update (Linux/Mac only)
# ============================================================================
"""
# This would require sed commands - not recommended for .py files
# Better to do manual edits as shown above
"""

# ============================================================================
# TROUBLESHOOTING COMMON MISTAKES
# ============================================================================
"""
ERROR: "WHATSAPP_AVAILABLE is not defined"
→ Make sure WhatsApp import block was added correctly

ERROR: "get_whatsapp_client is not a function"
→ Check import: from whatsapp_integration import get_whatsapp_client

ERROR: "WhatsAppSendRequest is not defined"
→ Make sure Pydantic models were added

ERROR: "syntax error"
→ Check indentation (Python is sensitive to indentation)
→ Make sure quotes and parentheses are balanced

ERROR: "server won't start"
→ Check: python -m py_compile api_server.py
→ Fix any syntax errors shown
"""
