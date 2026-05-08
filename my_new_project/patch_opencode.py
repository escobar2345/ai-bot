#!/usr/bin/env python3
"""Patch chatmodel.py to use local OpenCode AI instead of OpenRouter"""

import os
import sys

# Handle encoding on Windows
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

filepath = os.path.join(os.path.dirname(__file__), 'chatmodel.py')

with open(filepath, 'r', encoding='utf-8') as f:
    content = f.read()

# Replace class name
content = content.replace('class OpenRouterAnalyzer:', 'class OpenCodeAnalyzer:')

# Replace __init__ method
old_init = '''    def __init__(self, api_key: str, model: str = "opencode/trinity-large-preview"):
        self.api_key = api_key
        self.client = AsyncOpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=api_key,
        )
        self.model = model
        self.chat_histories: Dict[str, List[Dict]] = {}
        self.max_history_length = 10  # NEW: Limit history to last 10 messages'''

new_init = '''    def __init__(self, api_key: str = None, model: str = None, api_url: str = None):
        # Load from .env if not provided
        if api_url is None:
            api_url = os.getenv("OPENCODE_API_URL", "http://localhost:8000/v1")
        if api_key is None:
            api_key = os.getenv("OPENCODE_API_KEY", "sk-local")
        if model is None:
            model = os.getenv("OPENCODE_MODEL", "opencode/trinity-large-preview")
        
        self.api_key = api_key
        self.api_url = api_url
        self.model = model
        
        print(f"Connecting to OpenCode AI at {api_url}")
        
        self.client = AsyncOpenAI(
            base_url=api_url,
            api_key=api_key,
        )
        self.chat_histories: Dict[str, List[Dict]] = {}
        self.max_history_length = 10  # Limit history to last 10 messages'''

content = content.replace(old_init, new_init)

# Replace TradingAssistant __init__
old_ta = '''        self.ai = OpenRouterAnalyzer(openrouter_api_key)'''
new_ta = '''        # Initialize AI - try OpenCode first, fallback to OpenRouter
        try:
            print("Initializing OpenCode AI as primary brain...")
            self.ai = OpenCodeAnalyzer(
                api_key=openrouter_api_key or os.getenv("OPENCODE_API_KEY"),
                api_url=os.getenv("OPENCODE_API_URL"),
                model=os.getenv("OPENCODE_MODEL")
            )
            print("OpenCode AI brain activated!")
        except Exception as e:
            print(f"OpenCode AI unavailable: {e}")
            print("Falling back to OpenRouter...")
            self.ai = OpenCodeAnalyzer(api_key=openrouter_api_key, 
                                      api_url="https://openrouter.ai/api/v1",
                                      model="opencode/trinity-large-preview")
            print("Using OpenRouter as fallback")'''

content = content.replace(old_ta, new_ta)

# Add backward compatibility alias before main
if 'OpenRouterAnalyzer = OpenCodeAnalyzer' not in content:
    old_main = '''# --- Main Execution Block ---'''
    new_main = '''# Backward compatibility alias
OpenRouterAnalyzer = OpenCodeAnalyzer

# --- Main Execution Block ---'''
    content = content.replace(old_main, new_main)

with open(filepath, 'w', encoding='utf-8') as f:
    f.write(content)

print("SUCCESS: chatmodel.py patched!")
print("BRAIN: OpenCode AI is now primary")
print("FALLBACK: OpenRouter if local unavailable")
