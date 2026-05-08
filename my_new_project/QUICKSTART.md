# QUOSSI + FASTAPI + WHATSAPP INTEGRATION QUICK START

## What's Needed

You have 3 main components to connect:

1. **Quossi ClawdBot** - Your AI middleware (C:\Users\Admin\quossi)
2. **FastAPI Server** - Your Python AI backend (C:\Users\Admin\fucking\my_new_project)
3. **WhatsApp** - Communication channel (via Twilio/MessageBird)

## Files Created

### In my_new_project folder:
- `whatsapp_integration.py` - WhatsApp client that handles sending/receiving
- `fastapi_bridge.py` - Bridge to connect Quossi to FastAPI (also in quossi folder)
- `api_server_whatsapp_addon.py` - Code snippets to add to api_server.py
- `test_integration.py` - Test script to verify everything works
- `FASTAPI_WHATSAPP_INTEGRATION.md` - Full integration guide

### In quossi folder:
- `fastapi_bridge.py` - Same bridge file for Quossi to use

## Quick Setup (5 minutes)

### 1. Update .env file

Add to `C:\Users\Admin\fucking\my_new_project\.env`:

```env
# FastAPI
FASTAPI_BASE_URL=http://localhost:8000
FASTAPI_AUTH_TOKEN=your_optional_token

# WhatsApp (choose one provider)
WHATSAPP_PROVIDER=twilio
WHATSAPP_PHONE_NUMBER=+1234567890

# For Twilio
WHATSAPP_TWILIO_API_KEY=your_account_sid
WHATSAPP_TWILIO_API_SECRET=your_auth_token

# For MessageBird
# WHATSAPP_MESSAGEBIRD_API_KEY=your_api_key
```

### 2. Install dependencies

```bash
cd C:\Users\Admin\fucking\my_new_project
pip install httpx python-dotenv
```

### 3. Update api_server.py

Manually add WhatsApp endpoints using code from `api_server_whatsapp_addon.py`:

- Add WhatsApp import after other imports
- Add WHATSAPP_AVAILABLE check
- Add WhatsApp models (WhatsAppSendRequest, etc.)
- Add WhatsApp endpoints (send, webhook, history, status)

OR use automated script (when ready).

### 4. Start FastAPI server

```bash
cd C:\Users\Admin\fucking\my_new_project
python -m uvicorn api_server:app --reload --host 0.0.0.0 --port 8000
```

Server runs on: http://localhost:8000

### 5. Test integration

```bash
cd C:\Users\Admin\fucking\my_new_project
python test_integration.py
```

Expected output:
```
✅ FastAPI connection OK
✅ WhatsApp integration available
✅ Chat functionality working
```

### 6. Use in Quossi

In your Quossi TypeScript/JavaScript code:

```javascript
import { FastAPICommunicator } from './fastapi_bridge';

const communicator = new FastAPICommunicator('http://localhost:8000');

// Send chat message to Trading Assistant
const aiResponse = await communicator.sendChat('user_id', 'Your message');
console.log(aiResponse.response);

// Send response to WhatsApp
await communicator.sendWhatsApp('user_id', '+1234567890', aiResponse.response);

// Get message history
const history = await communicator.getWhatsAppHistory('user_id');
```

## How It Works

```
User → WhatsApp (e.g., Twilio)
         ↓
    Webhook → FastAPI server
         ↓
    /whatsapp/webhook endpoint
         ↓
    Trading Assistant AI (processes message)
         ↓
    AI response → WhatsApp send
         ↓
    Response sent back to user
```

OR

```
Quossi ClawdBot
    ↓ (fastapi_bridge.py)
FastAPI server
    ↓ (routes to Trading Assistant)
Trading Assistant
    ↓ (generates response)
Quossi ClawdBot or WhatsApp user
```

## Testing Each Component

### Test FastAPI connection:
```bash
curl http://localhost:8000/whatsapp/status
```

### Test chat:
```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"user_id":"test","message":"hello"}'
```

### Test WhatsApp send (requires valid provider):
```bash
curl -X POST http://localhost:8000/whatsapp/send \
  -H "Content-Type: application/json" \
  -d '{"user_id":"test","phone_number":"+1234567890","message":"test"}'
```

## Getting WhatsApp Provider Credentials

### Twilio:
1. Go to twilio.com
2. Create account → Get Account SID and Auth Token
3. Enable WhatsApp Sandbox or set up Business Account
4. Set WHATSAPP_PHONE_NUMBER to your sandbox number

### MessageBird:
1. Go to messagebird.com
2. Create account → Get API key
3. Set up WhatsApp Business Account
4. Set WHATSAPP_PHONE_NUMBER to your business number

## Troubleshooting

### "Connection refused"
- Make sure FastAPI is running: `python -m uvicorn api_server:app --reload`

### "WhatsApp not available"
- Check .env has WHATSAPP_PROVIDER set
- Check .env has WHATSAPP_PHONE_NUMBER set

### "Send failed"
- Verify API keys are correct
- Phone numbers must be in +1234567890 format
- Check WhatsApp provider dashboard for errors

### "Webhook not working"
- Set NGROK_AUTH_TOKEN if using ngrok tunnel
- Webhook URL must be public (not localhost)
- Configure webhook in WhatsApp provider dashboard

## Next: Advanced Setup

For production deployment:
1. Set FASTAPI_AUTH_TOKEN for security
2. Configure proper webhook verification
3. Use HTTPS for webhook URLs
4. Set up rate limiting
5. Add error logging
6. Configure database for message persistence

See FASTAPI_WHATSAPP_INTEGRATION.md for full production setup.

## Files Reference

| File | Purpose | Location |
|------|---------|----------|
| whatsapp_integration.py | WhatsApp client module | my_new_project |
| fastapi_bridge.py | Quossi-to-FastAPI bridge | both folders |
| api_server_whatsapp_addon.py | Endpoint code snippets | my_new_project |
| test_integration.py | Integration tester | my_new_project |
| FASTAPI_WHATSAPP_INTEGRATION.md | Full docs | my_new_project |

---

**You're now connected!** 🎉

Start with test_integration.py to verify everything works, then use fastapi_bridge.py in your Quossi code.
