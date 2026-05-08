# CLAWDBOT ngrok INTEGRATION - COMPLETE GUIDE
# For all Python scripts in C:\Users\Admin\fucking

## SETUP INSTRUCTIONS

### 1. Install python-dotenv (if not already installed)
```powershell
pip install python-dotenv
```

### 2. Get your ngrok URL
```powershell
# Make sure Clawdbot is running:
clawdbot gateway

# In a new terminal, run ngrok:
ngrok http 18791
```

You'll see output like:
```
Session Status                online
Account                       yourname
Version                       3.3.0
Region                        us
Forwarding                    https://abc123def456.ngrok.io -> http://localhost:18791
```

Copy the URL: `https://abc123def456.ngrok.io`

### 3. Update .env file
Edit `C:\Users\Admin\fucking\.env` and set:
```
CLAWDBOT_NGROK_URL=https://abc123def456.ngrok.io
```

### 4. Update your Python scripts

In ANY Python file that uses AI, add at the top:
```python
from clawdbot_config import clawdbot_client, get_ai_response, get_trading_advice
```

Then replace all OpenRouter/Gemini calls with:

**For general AI responses:**
```python
# OLD (OpenRouter):
response = requests.post(OPENROUTER_URL, ...)

# NEW (Clawdbot via ngrok):
response = get_ai_response(prompt)
```

**For trading signals:**
```python
# OLD (OpenRouter):
response = requests.post(OPENROUTER_URL, json={"symbol": symbol, ...})

# NEW (Clawdbot via ngrok):
signal = get_trading_advice(symbol, market_data)
```

## PYTHON FILES TO UPDATE

### main.py
- Line 928, 955, 972-975: Replace OPENROUTER calls
- Line 2618, 2629, 2684, 2695, 2750, 2761: Replace API calls
- Add: `from clawdbot_config import get_ai_response, get_trading_advice`

### chatmodel.py
- Line 1030, 1336, 1342, 1350, 1812: Replace OpenRouter references
- Add: `from clawdbot_config import clawdbot_client`

### trade.py
- Line 937, 939, 941, 944: Replace OpenRouter API calls
- Add: `from clawdbot_config import get_trading_advice`

### api_server.py
- Line 216, 223, 229: Replace OpenRouter references
- Add: `from clawdbot_config import clawdbot_client`

### eye.py
- Line 10, 13, 16, 95, 274, 607-617: Replace all OpenRouter calls
- Add: `from clawdbot_config import get_ai_response`

### GeminiLiveVoiceChat.py
- Line 32: Replace openrouter_api_key
- Add: `from clawdbot_config import clawdbot_client`

## QUICK TEST

Run this to verify everything works:
```powershell
python C:\Users\Admin\fucking\clawdbot_config.py
```

You should see:
```
✅ Connected to Clawdbot via ngrok: https://...
✅ Response: Hello from Python
✅ Signal: BUY (confidence: 75%)
✅ ALL TESTS PASSED
```

## RUNNING YOUR BOT

```powershell
# Terminal 1: Start Clawdbot
clawdbot gateway

# Terminal 2: Start ngrok (in same directory)
ngrok http 18791

# Terminal 3: Run your Python bot
cd C:\Users\Admin\fucking
python main.py
```

## WHEN YOU UPLOAD ONLINE

1. Your Python script connects to: `https://abc123def456.ngrok.io`
2. ngrok forwards to your local Clawdbot
3. Everything works seamlessly ✅

## FALLBACK OPTIONS

If Clawdbot ngrok fails, scripts automatically fallback to:
1. Groq (if GROQ_API_KEY set in .env)
2. OpenRouter (if OPENROUTER_API_KEY set in .env)

This ensures your bot keeps running!

## TROUBLESHOOTING

### "Cannot reach Clawdbot"
- Make sure `clawdbot gateway` is running
- Make sure `ngrok http 18791` is running
- Check CLAWDBOT_NGROK_URL in .env is correct

### "ngrok URL keeps changing"
- Get a paid ngrok plan for static URL
- Or update .env each time ngrok restarts

### "Connection timeout"
- Increase CLAWDBOT_TIMEOUT in .env (try 30)
- Check your internet connection

## ENVIRONMENT VARIABLES (.env)

```
# Required
CLAWDBOT_NGROK_URL=https://your-ngrok-url.ngrok.io

# Optional (fallback)
GROQ_API_KEY=your_groq_key
OPENROUTER_API_KEY=your_openrouter_key

# Settings
CLAWDBOT_TIMEOUT=10
```

Done! Your entire Python codebase now uses Clawdbot via ngrok! ✅
