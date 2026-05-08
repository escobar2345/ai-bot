# LM STUDIO INTEGRATION GUIDE

## What You're Doing

You're connecting your **Gemma 3.4B model in LM Studio** (running locally on your computer) to your Python **chatmodel.py** script so the Gemma model becomes the AI "brain" that controls your trading bot.

---

## SETUP STEPS

### STEP 1: Start LM Studio with Gemma 3.4B

1. **Open LM Studio**
2. **Search for**: `google/gemma-3-4b`
3. **Download** the model (if not already done)
4. **Click "Load Model"** on the right
5. **Wait for the model to load** (takes 30-60 seconds depending on your system)
6. **Go to Local Server tab** (bottom left)
7. **Set Port to 1234** (or keep default if already 1234)
8. **Click "Start Server"** - you should see:
   ```
   ✓ LM Studio is listening on http://localhost:1234
   ```

---

### STEP 2: Update Your `.env` File

The `.env` file in your project is already updated with LM Studio settings:

```env
# LOCAL LM STUDIO CONFIGURATION (Primary AI Brain - Gemma 3 4B)
LM_STUDIO_API_URL=http://localhost:1234/v1
LM_STUDIO_API_KEY=lm-studio
LM_STUDIO_MODEL=google/gemma-3-4b
```

These are correct - no changes needed.

---

### STEP 3: Update Your chatmodel.py

**Option A: Quick Replace (Recommended)**

Replace the old `OpenCodeAnalyzer` class with the updated version:

1. Open `chatmodel.py`
2. Find the `class OpenCodeAnalyzer:` line (around line 800)
3. Copy the entire class definition (from `class OpenCodeAnalyzer:` to before `class TradingAssistant:`)
4. Replace it with the code from `PATCH_OpenCodeAnalyzer_LMStudio.py`

Or use this simpler approach - just update the `__init__` method to try LM Studio first:

---

### STEP 4: Install Dependencies (if needed)

```bash
pip install openai aiohttp python-dotenv
```

Already installed? Skip this.

---

### STEP 5: Test the Connection

Run this test script:

```bash
python lm_studio_integration.py
```

Expected output:
```
🔌 Initializing LM Studio Connection...
   URL: http://localhost:1234/v1
   Model: google/gemma-3-4b
✅ LM Studio Connector Ready - Using google/gemma-3-4b
```

---

### STEP 6: Run Your Trading Bot

```bash
python chatmodel.py
```

You should see:
```
🚀 Starting Trading Assistant...
✅ LM Studio connected at http://localhost:1234/v1
🧠 LM Studio (Gemma 3.4B) initialized!
🤖 Trading Assistant Ready! (Type 'exit' to quit)
```

---

## PRIORITY FALLBACK CHAIN

Your bot now tries AI services in this order:

1. **LM Studio (Gemma 3.4B)** - Local, private, fastest ✅
2. **OpenCode (Local)** - If LM Studio is offline
3. **OpenRouter (Cloud)** - If both local services are down

---

## HOW IT WORKS

**When you send a message to chatmodel.py:**

1. Your message goes to the AI class
2. AI class connects to LM Studio via API
3. LM Studio's Gemma model processes your message
4. Response comes back to your script
5. Script parses commands (buy/sell, alerts, etc.)
6. Trading logic executes

**Example conversation:**

```
You: Analyze BTCUSDT

AI (Gemma): Price is at support level. RSI shows oversold condition. 
Consider entering a long position with stop loss at 60000.

STRATEGY_REQUEST: Long BTCUSDT when RSI < 30
```

---

## TROUBLESHOOTING

### "LM Studio connection failed"
- ❌ LM Studio server not running? Start it in LM Studio app
- ❌ Port 1234 blocked? Change `LM_STUDIO_API_URL` in `.env`
- ❌ Model not loaded? Click "Load Model" in LM Studio

### "Connection timeout"
- Increase timeout: Edit `PATCH_OpenCodeAnalyzer_LMStudio.py` line ~45, change `timeout=5.0` to `timeout=30.0`

### "Model not responding"
- Check LM Studio Local Server tab - model should show as "Loaded"
- Restart LM Studio
- Check available disk space (models need RAM)

### "API key error"
- Make sure `LM_STUDIO_API_KEY=lm-studio` in `.env`
- LM Studio doesn't actually validate keys - it's a placeholder

---

## FILES YOU HAVE

1. **lm_studio_integration.py** - Direct connector module (standalone usage)
2. **PATCH_OpenCodeAnalyzer_LMStudio.py** - Drop-in replacement for chatmodel.py
3. **.env** - Already updated with LM Studio config

---

## QUICK COMMAND REFERENCE

**Start LM Studio Server:**
- Open LM Studio → Click "Local Server" → Click "Start Server"

**Test LM Studio Gemma:**
```bash
python lm_studio_integration.py
```

**Run Your Bot with Gemma Brain:**
```bash
python chatmodel.py
```

**Talk to Gemma:**
```
You: What is Bitcoin?
AI (Gemma): [Your Gemma model responds...]
```

---

## WHY THIS MATTERS

✅ **Private** - Your data stays on your computer
✅ **Fast** - No cloud latency, instant responses
✅ **Free** - No API costs after model download
✅ **Offline** - Works without internet
✅ **Powerful** - Gemma 3.4B is a capable model

---

## NEXT STEPS

1. Start LM Studio with Gemma 3.4B loaded
2. Run the test: `python lm_studio_integration.py`
3. Verify it says "✅ LM Studio Connector Ready"
4. Replace OpenCodeAnalyzer class in chatmodel.py
5. Run: `python chatmodel.py`
6. Start trading with Gemma as your AI brain!

---

**Questions?** Check that:
- LM Studio is running (`✓ listening on http://localhost:1234`)
- Gemma model is loaded (shows in LM Studio)
- `.env` file has correct URLs
- Port 1234 isn't blocked by firewall
