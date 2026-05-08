"""
Gemini integration module.

Kept under the old filename so existing imports continue to work, but all
model calls now go to Google Gemini Cloud.
"""

from typing import Dict, List
from gemini_client import GeminiClient


class LMStudioConnector:
    """Backward-compatible connector name backed by Google Gemini."""

    def __init__(self, api_url: str = None, api_key: str = None, model: str = None):
        self.client = GeminiClient(api_key=api_key, model=model)
        self.model = self.client.model_name
        print(f"Gemini Connector Ready - Using {self.model}")

    async def chat(self, messages: List[Dict], max_tokens: int = 1000, temperature: float = 0.7) -> str:
        return await self.client.agenerate_from_messages(messages, temperature=temperature)

    async def generate(self, prompt: str, max_tokens: int = 500) -> str:
        return await self.client.agenerate(prompt)

    async def stream_chat(self, messages: List[Dict], max_tokens: int = 1000):
        yield await self.chat(messages, max_tokens=max_tokens)


def get_lm_studio_client() -> GeminiClient:
    return GeminiClient()


async def test_lm_studio():
    connector = LMStudioConnector()
    response = await connector.generate("What is 2 + 2?")
    print(f"AI Response: {response}")


if __name__ == "__main__":
    import asyncio
    asyncio.run(test_lm_studio())
