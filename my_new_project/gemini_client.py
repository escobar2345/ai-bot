import asyncio
import os
from typing import Dict, List, Optional


class GeminiClient:
    """Small wrapper around Google Gemini for sync and async project code."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY is not set.")

        self.model_name = model or os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

        try:
            import google.generativeai as genai
        except ImportError as exc:
            raise RuntimeError("Install Gemini SDK with: pip install google-generativeai") from exc

        genai.configure(api_key=self.api_key)
        self.model = genai.GenerativeModel(self.model_name)

    @staticmethod
    def _messages_to_prompt(messages: List[Dict]) -> str:
        parts = []
        for message in messages:
            role = message.get("role", "user")
            content = message.get("content", "")
            if role == "system":
                parts.append(f"System instruction:\n{content}")
            elif role == "assistant":
                parts.append(f"Assistant:\n{content}")
            else:
                parts.append(f"User:\n{content}")
        return "\n\n".join(parts)

    def generate(self, prompt: str, temperature: float = 0.7) -> str:
        response = self.model.generate_content(
            prompt,
            generation_config={"temperature": temperature},
        )
        return (getattr(response, "text", "") or "").strip()

    def generate_from_messages(self, messages: List[Dict], temperature: float = 0.7) -> str:
        return self.generate(self._messages_to_prompt(messages), temperature=temperature)

    async def agenerate(self, prompt: str, temperature: float = 0.7) -> str:
        return await asyncio.to_thread(self.generate, prompt, temperature)

    async def agenerate_from_messages(self, messages: List[Dict], temperature: float = 0.7) -> str:
        return await asyncio.to_thread(self.generate_from_messages, messages, temperature)

    def analyze_image(self, image, prompt: str, temperature: float = 0.2) -> str:
        response = self.model.generate_content(
            [prompt, image],
            generation_config={"temperature": temperature},
        )
        return (getattr(response, "text", "") or "").strip()

    async def aanalyze_image(self, image, prompt: str, temperature: float = 0.2) -> str:
        return await asyncio.to_thread(self.analyze_image, image, prompt, temperature)
