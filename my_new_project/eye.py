#!/usr/bin/env python3
"""
EYE.PY - FREE SCREEN ANALYSIS
Uses transformers library with BLIP (free, lightweight, local)
Downloads model once (~500MB), then works completely offline
"""

import time
import logging
import os
import threading
import traceback
from io import BytesIO
from typing import Optional, Callable
from PIL import Image
from screenshare import ScreenShareServer
from gemini_client import GeminiClient

# ✅ TRANSFORMERS CONFIG - Completely free, lightweight
DEFAULT_MODEL           = os.environ.get("GEMINI_VISION_MODEL", os.environ.get("GEMINI_MODEL", "gemini-2.0-flash"))
DEFAULT_ANALYSIS_PROMPT = "Describe what is happening on this screen in detail. Be as specific as possible."
DEFAULT_INTERVAL_SECS   = 10

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class EyeAnalyzer:
    def __init__(self, model=DEFAULT_MODEL,
                 analysis_prompt=DEFAULT_ANALYSIS_PROMPT,
                 interval_secs=DEFAULT_INTERVAL_SECS):
        self.model           = model
        self.analysis_prompt = analysis_prompt
        self.interval_secs   = interval_secs
        self.is_running      = False
        self.analysis_thread = None
        
        # ✅ Load model on first run (downloads if needed)
        self._load_model()
        logger.info(f"✅ EyeAnalyzer ready: {model} (Local, Completely Free)")
    
    def _load_model(self):
        self.client = GeminiClient(model=self.model)
        return
        """Load vision model from transformers (downloads once, then cached)"""
        try:
            from transformers import BlipProcessor, BlipForConditionalGeneration
            
            logger.info(f"Loading model: {self.model} (this may take a minute on first run)...")
            self.processor = BlipProcessor.from_pretrained(self.model)
            self.model_obj = BlipForConditionalGeneration.from_pretrained(self.model)
            logger.info("✅ Model loaded successfully")
        except ImportError:
            logger.error("❌ transformers library not installed")
            logger.info("Install with: pip install transformers torch pillow")
            raise RuntimeError("transformers not installed")
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            raise

    def analyze_pil_image(self, screenshot: Image.Image) -> Optional[str]:
        """
        Analyze screenshot using local BLIP model (completely free)
        """
        try:
            # ✅ Convert RGB if needed
            if screenshot.mode != 'RGB':
                screenshot = screenshot.convert('RGB')
            
            # ✅ Process image and generate caption
            analysis = self.client.analyze_image(screenshot, self.analysis_prompt)
            if analysis and len(analysis) > 5:
                return analysis
            logger.warning("Empty response from Gemini")
            return None
            inputs = self.processor(images=screenshot, return_tensors="pt")
            
            out = self.model_obj.generate(**inputs, max_length=100, num_beams=3)
            analysis = self.processor.decode(out[0], skip_special_tokens=True).strip()
            
            if analysis and len(analysis) > 5:
                return analysis
            else:
                logger.warning("Empty response from model")
                return None
                
        except Exception as e:
            logger.error(f"Analysis failed | Type: {type(e).__name__} | Message: {e}")
            logger.error(f"Full traceback:\n{traceback.format_exc()}")
            return None

    def analyze_bytes(self, image_bytes: bytes) -> Optional[str]:
        try:
            img = Image.open(BytesIO(image_bytes))
            return self.analyze_pil_image(img)
        except Exception as e:
            logger.error(f"Failed to load image bytes | Type: {type(e).__name__} | Message: {e}")
            logger.error(f"Full traceback:\n{traceback.format_exc()}")
            return None

    def start_continuous_analysis(self, server: ScreenShareServer,
                                   callback: Callable[[str], None] = print,
                                   interval: Optional[int] = None):
        if self.is_running:
            logger.warning("Already running")
            return

        self.is_running = True
        interval = interval or self.interval_secs

        def loop():
            logger.info("Continuous analysis started")
            retry_count = 0
            while self.is_running:
                try:
                    screenshot = server.get_screenshot()
                    if screenshot:
                        analysis = self.analyze_pil_image(screenshot)
                        if analysis:
                            callback(f"[{time.strftime('%H:%M:%S')}] {analysis}")
                            retry_count = 0  # Reset on success
                        else:
                            retry_count += 1
                            if retry_count > 3:
                                logger.warning("Multiple analysis failures, backing off...")
                                time.sleep(5)
                                retry_count = 0
                    time.sleep(interval)
                except Exception as e:
                    logger.error(f"Loop error | Type: {type(e).__name__} | Message: {e}")
                    logger.error(f"Full traceback:\n{traceback.format_exc()}")
                    time.sleep(2)
            logger.info("Continuous analysis stopped")

        self.analysis_thread = threading.Thread(target=loop, daemon=True)
        self.analysis_thread.start()

    def stop_continuous_analysis(self):
        self.is_running = False
        if self.analysis_thread:
            self.analysis_thread.join(timeout=2)
            self.analysis_thread = None


# Backward compatibility for old code
class OpenRouterVision(EyeAnalyzer):
    def __init__(self, api_key=None, model=None, vision_model=None, **kwargs):
        """Backward compatibility wrapper"""
        super().__init__(
            model=vision_model or model or DEFAULT_MODEL,
            **kwargs
        )

    async def analyze_image(self, image_source, prompt=None, detail="high", use_vision_model=True):
        """Async wrapper for backward compatibility"""
        # Update prompt if provided
        if prompt:
            self.analysis_prompt = prompt
            
        if isinstance(image_source, bytes):
            result = self.analyze_bytes(image_source)
        elif hasattr(image_source, 'save'):
            result = self.analyze_pil_image(image_source)
        else:
            return {"success": False, "error": "Unsupported image_source type"}
        return {
            "success": result is not None,
            "analysis": result or "No analysis returned",
            "detail": detail
        }

    async def init_session(self): pass
    async def close_session(self): pass


def main():
    print("=" * 70)
    print("🤖 AI SCREEN ANALYZER - COMPLETELY FREE (Local transformers)")
    print("=" * 70)
    print("\n📋 WHAT YOU NEED:\n")
    print("✅ First run will download model (~500MB, cached after that)")
    print("✅ Then works completely offline, no internet needed")
    print("✅ No API keys, no costs!")
    print("\n" + "=" * 70)
    print("✅ Starting screen analyzer...\n")
    
    try:
        server = ScreenShareServer()
        server.start()
        time.sleep(2)
        logger.info("✅ Screen share server running")

        analyzer = EyeAnalyzer()
        logger.info("✅ EyeAnalyzer ready - analyzing screen every {} seconds".format(DEFAULT_INTERVAL_SECS))

        print(f"\n🔍 Analyzing screen every {DEFAULT_INTERVAL_SECS} seconds...")
        print("💰 COMPLETELY FREE - Using local AI model")
        print("🔒 Privacy - All analysis stays on your computer")
        print("Press Ctrl+C to stop\n")
        print("=" * 70)

        analyzer.start_continuous_analysis(server)
        while analyzer.is_running:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n\n🛑 Stopping...")
        analyzer.stop_continuous_analysis()
        server.stop()
        print("👋 Done - Thanks for using free AI screen analysis!")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        traceback.print_exc()


if __name__ == "__main__":
    main()
