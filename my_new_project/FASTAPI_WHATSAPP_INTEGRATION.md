# QUOSSI CLAWDBOT ↔️ FASTAPI WHATSAPP INTEGRATION GUIDE

## Architecture Overview

```
Quossi ClawdBot (Middleware)
    ↓
FastAPI Bridge (fastapi_bridge.py)
    ↓
FastAPI Server (api_server.py)
    ↓
WhatsApp Integration Module (whatsapp_integration.py)
    ↓
WhatsApp Business API / Twilio / MessageBird
    ↓
WhatsApp User
```

## Step 1: Setup Environment Variables

Create or update your `.env` file in `C:\Users\Admin\fucking\my_new_project\`:

```env
# FastAPI Server Configuration
FASTAPI_BASE_URL=http://localhost:8000
FASTAPI_AUTH_TOKEN=your_bearer_token_here

# WhatsApp Provider (choose one: twilio, messagebird, custom)
WHATSAPP_PROVIDER=twilio
WHATSAPP_PHONE_NUMBER=+1234567890

# Twilio Configuration (if using Twilio)
WHATSAPP_TWILIO_API_KEY=your_twilio_account_sid
WHATSAPP_TWILIO_API_SECRET=your_twilio_auth_token

# MessageBird Configuration (if using MessageBird)
WHATSAPP_MESSAGEBIRD_API_KEY=your_messagebird_api_key

# Custom WhatsApp API (if using custom provider)
WHATSAPP_CUSTOM_BASE_URL=http://your_custom_api:9000

# Trading AI Configuration
OPENROUTER_API_KEY=your_openrouter_key
BYBIT_API_KEY=your_bybit_key
BYBIT_API_SECRET=your_bybit_secret
```

## Step 2: Install Required Dependencies

Run in your project directory:

```bash
pip install httpx fastapi uvicorn python-dotenv
```

## Step 3: Update Your FastAPI Server

### Option A: Manual Update (Recommended for production)

1. Open `api_server.py`
2. Add the WhatsApp import at the top:
   ```python
   from whatsapp_integration import get_whatsapp_client
   ```

3. Add availability check:
   ```python
   try:
       from whatsapp_integration import get_whatsapp_client
       WHATSAPP_AVAILABLE = True
   except ImportError as e:
       print(f"[!] WhatsApp integration warning: {e}")
       WHATSAPP_AVAILABLE = False
       get_whatsapp_client = None
   ```

4. Add to AppState class:
   ```python
   self.whatsapp_client: Optional[Any] = None
   ```

5. Add to startup_event():
   ```python
   if WHATSAPP_AVAILABLE:
       print("Initializing WhatsApp Integration...")
       try:
           provider = os.getenv("WHATSAPP_PROVIDER", "twilio")
           state.whatsapp_client = await get_whatsapp_client(provider=provider)
           print(f"✅ WhatsApp Integration ({provider}) is ready.")
       except Exception as e:
           print(f"⚠️ WhatsApp Integration initialization warning: {e}")
   ```

6. Add the endpoint functions (see api_server_whatsapp_addon.py for full code)

### Option B: Automated Update

Use the provided script:
```bash
python update_api_server_whatsapp.py
```

## Step 4: Integrate Quossi ClawdBot

### In your Quossi project structure:

1. Copy `fastapi_bridge.py` to `C:\Users\Admin\quossi\`

2. Create a new file `C:\Users\Admin\quossi\app\integration.ts` (TypeScript):

```typescript
// integration.ts - Quossi to FastAPI bridge

interface ChatRequest {
  userId: string;
  message: string;
  symbol?: string;
}

interface WhatsAppMessage {
  userId: string;
  phoneNumber: string;
  message: string;
}

export class FastAPICommunicator {
  private apiUrl: string;
  private authToken: string;

  constructor(apiUrl: string = 'http://localhost:8000', authToken?: string) {
    this.apiUrl = apiUrl;
    this.authToken = authToken || localStorage.getItem('fastapi_token') || '';
  }

  async sendChat(userId: string, message: string): Promise<any> {
    const response = await fetch(`${this.apiUrl}/chat`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': this.authToken ? `Bearer ${this.authToken}` : '',
      },
      body: JSON.stringify({
        user_id: userId,
        message: message,
      }),
    });
    return response.json();
  }

  async sendWhatsApp(userId: string, phoneNumber: string, message: string): Promise<any> {
    const response = await fetch(`${this.apiUrl}/whatsapp/send`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': this.authToken ? `Bearer ${this.authToken}` : '',
      },
      body: JSON.stringify({
        user_id: userId,
        phone_number: phoneNumber,
        message: message,
      }),
    });
    return response.json();
  }

  async getWhatsAppHistory(userId: string, phoneNumber?: string): Promise<any> {
    const params = new URLSearchParams({ user_id: userId });
    if (phoneNumber) params.append('phone_number', phoneNumber);
    
    const response = await fetch(`${this.apiUrl}/whatsapp/history?${params}`, {
      headers: {
        'Authorization': this.authToken ? `Bearer ${this.authToken}` : '',
      },
    });
    return response.json();
  }

  async checkStatus(): Promise<any> {
    const response = await fetch(`${this.apiUrl}/whatsapp/status`, {
      headers: {
        'Authorization': this.authToken ? `Bearer ${this.authToken}` : '',
      },
    });
    return response.json();
  }
}
```

3. Create `C:\Users\Admin\quossi\QUOSSI_FASTAPI_INTEGRATION.md`:

```markdown
# Quossi to FastAPI Integration

This Quossi agent is connected to your FastAPI Trading AI Assistant.

## How It Works

1. Quossi receives user input
2. Quossi sends message to FastAPI via bridge
3. FastAPI routes to Trading Assistant AI
4. Trading Assistant AI generates response
5. Response is sent back to Quossi
6. Optionally, Quossi can send response to WhatsApp

## Example Usage

```javascript
const communicator = new FastAPICommunicator('http://localhost:8000');
const response = await communicator.sendChat('user_123', 'What is Bitcoin price?');
console.log(response);

// Send response to WhatsApp
await communicator.sendWhatsApp('user_123', '+1234567890', response.response);
```

## Configuration

Set these environment variables in your `.env`:
- FASTAPI_BASE_URL
- FASTAPI_AUTH_TOKEN
- WHATSAPP_PROVIDER
- WHATSAPP_PHONE_NUMBER
```

## Step 5: Run the Integration

### Terminal 1 - Start FastAPI Server:
```bash
cd C:\Users\Admin\fucking\my_new_project
python -m uvicorn api_server:app --reload --host 0.0.0.0 --port 8000
```

### Terminal 2 - Start Quossi Frontend (if applicable):
```bash
cd C:\Users\Admin\quossi
npm run dev
```

### Terminal 3 - Test Connection:
```bash
cd C:\Users\Admin\fucking\my_new_project
python -c "
import asyncio
from fastapi_bridge import get_bridge

async def test():
    bridge = await get_bridge('http://localhost:8000')
    connected = await bridge.verify_connection()
    print(f'Connected: {connected}')
    
    status = await bridge.check_whatsapp_status()
    print(f'WhatsApp Status: {status}')
    
    await bridge.close()

asyncio.run(test())
"
```

## Step 6: Setup WhatsApp Webhook (if receiving messages)

### For Twilio:

1. Go to Twilio Console
2. Navigate to: Messaging → WhatsApp → Sandbox
3. Set webhook URL to: `https://your-domain.com/whatsapp/webhook`
4. Your ngrok URL will be displayed on FastAPI startup

### For MessageBird:

1. Go to MessageBird Dashboard
2. Navigate to: Channels → WhatsApp
3. Set webhook URL: `https://your-domain.com/whatsapp/webhook`

## API Endpoints Reference

### Chat
- **POST** `/chat`
  - Send message to Trading Assistant
  - Body: `{"user_id": "...", "message": "..."}`

### WhatsApp Send
- **POST** `/whatsapp/send`
  - Send WhatsApp message
  - Body: `{"user_id": "...", "phone_number": "...", "message": "..."}`

### WhatsApp Webhook
- **POST** `/whatsapp/webhook`
  - Receive incoming WhatsApp messages
  - Automatically processes and sends AI response back

### WhatsApp History
- **GET** `/whatsapp/history?user_id=...&phone_number=...`
  - Get message history

### WhatsApp Status
- **GET** `/whatsapp/status`
  - Check integration status

## Troubleshooting

### Connection Failed
- Ensure FastAPI server is running on port 8000
- Check firewall allows localhost connections
- Verify FASTAPI_BASE_URL in .env

### WhatsApp Messages Not Sending
- Verify WHATSAPP_PROVIDER is set correctly
- Check API keys are valid for your provider
- Ensure phone numbers are in E.164 format (+1234567890)

### Webhook Not Receiving Messages
- Set NGROK_AUTH_TOKEN if using custom ngrok URL
- Verify webhook URL is publicly accessible
- Check WhatsApp provider webhook configuration

## Files Created

1. `whatsapp_integration.py` - WhatsApp client module
2. `fastapi_bridge.py` - Quossi to FastAPI bridge (in quossi folder)
3. `api_server_whatsapp_addon.py` - Reference for api_server.py updates
4. `FASTAPI_WHATSAPP_INTEGRATION.md` - This file

## Next Steps

1. Start the FastAPI server
2. Test endpoints using Swagger UI at http://localhost:8000/docs
3. Connect Quossi frontend to use the bridge
4. Configure WhatsApp provider credentials
5. Set up webhook for incoming messages

## Security Notes

- Always use Bearer tokens in production
- Store API keys in .env, never commit to git
- Use HTTPS for webhook URLs
- Validate webhook signatures from WhatsApp provider
- Implement rate limiting on endpoints

## Support

For issues:
1. Check server logs: `tail -f server.log`
2. Verify .env configuration
3. Test endpoints individually with curl or Postman
4. Check WhatsApp provider documentation
