"""
WhatsApp Integration Module
Handles WhatsApp messaging through external WhatsApp API services
"""

import asyncio
import os
import json
import logging
from typing import Optional, Dict, List, Any
from datetime import datetime
import httpx

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class WhatsAppClient:
    """
    WhatsApp API Client for sending and receiving messages.
    Supports multiple providers: Twilio, MessageBird, or custom WhatsApp Business API.
    """
    
    def __init__(self, provider: str = "twilio", api_key: Optional[str] = None, phone_number: Optional[str] = None):
        """
        Initialize WhatsApp client.
        
        Args:
            provider: 'twilio', 'messagebird', or 'custom'
            api_key: API key for the provider
            phone_number: Your WhatsApp business phone number
        """
        self.provider = provider.lower()
        self.api_key = api_key or os.getenv(f"WHATSAPP_{provider.upper()}_API_KEY")
        self.phone_number = phone_number or os.getenv("WHATSAPP_PHONE_NUMBER")
        
        if not self.api_key:
            logger.warning(f"WhatsApp API key not configured for provider: {provider}")
        if not self.phone_number:
            logger.warning("WhatsApp phone number not configured")
        
        self.base_urls = {
            "twilio": "https://api.twilio.com",
            "messagebird": "https://api.messagebird.com",
            "custom": os.getenv("WHATSAPP_CUSTOM_BASE_URL", "http://localhost:9000")
        }
        
        self.client = httpx.AsyncClient(timeout=30.0)
        self.message_history: List[Dict[str, Any]] = []

    async def send_message(self, phone_number: str, message: str, media_url: Optional[str] = None) -> Dict[str, Any]:
        """
        Send a WhatsApp message.
        
        Args:
            phone_number: Recipient phone number (with country code, e.g., +1234567890)
            message: Message text
            media_url: Optional media URL (image, video, document)
        
        Returns:
            Response from WhatsApp API
        """
        try:
            if self.provider == "twilio":
                return await self._send_twilio(phone_number, message, media_url)
            elif self.provider == "messagebird":
                return await self._send_messagebird(phone_number, message, media_url)
            elif self.provider == "custom":
                return await self._send_custom(phone_number, message, media_url)
            else:
                raise ValueError(f"Unknown provider: {self.provider}")
        except Exception as e:
            logger.error(f"Failed to send WhatsApp message: {e}")
            return {"success": False, "error": str(e)}

    async def _send_twilio(self, phone_number: str, message: str, media_url: Optional[str] = None) -> Dict[str, Any]:
        """Send via Twilio WhatsApp API."""
        url = f"{self.base_urls['twilio']}/2010-04-01/Accounts/{self.api_key}/Messages.json"
        
        data = {
            "From": f"whatsapp:{self.phone_number}",
            "To": f"whatsapp:{phone_number}",
            "Body": message
        }
        
        if media_url:
            data["MediaUrl"] = media_url
        
        headers = {"Authorization": f"Bearer {self.api_key}"}
        
        try:
            response = await self.client.post(url, data=data, headers=headers)
            result = response.json()
            
            self.message_history.append({
                "timestamp": datetime.now().isoformat(),
                "to": phone_number,
                "message": message,
                "status": "sent" if response.status_code == 201 else "failed"
            })
            
            logger.info(f"Message sent to {phone_number}: {result}")
            return {"success": response.status_code == 201, "data": result}
        except Exception as e:
            logger.error(f"Twilio send error: {e}")
            return {"success": False, "error": str(e)}

    async def _send_messagebird(self, phone_number: str, message: str, media_url: Optional[str] = None) -> Dict[str, Any]:
        """Send via MessageBird WhatsApp API."""
        url = f"{self.base_urls['messagebird']}/messages"
        
        data = {
            "to": phone_number,
            "originator": self.phone_number,
            "body": message,
            "type": "flash" if not media_url else "media"
        }
        
        if media_url:
            data["mediaUrl"] = media_url
        
        headers = {
            "Authorization": f"AccessKey {self.api_key}",
            "Content-Type": "application/json"
        }
        
        try:
            response = await self.client.post(url, json=data, headers=headers)
            result = response.json()
            
            self.message_history.append({
                "timestamp": datetime.now().isoformat(),
                "to": phone_number,
                "message": message,
                "status": "sent" if response.status_code == 201 else "failed"
            })
            
            logger.info(f"Message sent to {phone_number}: {result}")
            return {"success": response.status_code == 201, "data": result}
        except Exception as e:
            logger.error(f"MessageBird send error: {e}")
            return {"success": False, "error": str(e)}

    async def _send_custom(self, phone_number: str, message: str, media_url: Optional[str] = None) -> Dict[str, Any]:
        """Send via custom WhatsApp Business API."""
        url = f"{self.base_urls['custom']}/v1/messages/send"
        
        data = {
            "to": phone_number,
            "message": message,
            "from": self.phone_number
        }
        
        if media_url:
            data["media_url"] = media_url
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        try:
            response = await self.client.post(url, json=data, headers=headers)
            result = response.json()
            
            self.message_history.append({
                "timestamp": datetime.now().isoformat(),
                "to": phone_number,
                "message": message,
                "status": "sent" if response.status_code in [200, 201] else "failed"
            })
            
            logger.info(f"Message sent to {phone_number}: {result}")
            return {"success": response.status_code in [200, 201], "data": result}
        except Exception as e:
            logger.error(f"Custom WhatsApp API send error: {e}")
            return {"success": False, "error": str(e)}

    async def receive_message(self, webhook_payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process incoming WhatsApp message from webhook.
        
        Args:
            webhook_payload: Webhook payload from WhatsApp provider
        
        Returns:
            Parsed message data
        """
        try:
            if self.provider == "twilio":
                return self._parse_twilio_webhook(webhook_payload)
            elif self.provider == "messagebird":
                return self._parse_messagebird_webhook(webhook_payload)
            elif self.provider == "custom":
                return self._parse_custom_webhook(webhook_payload)
        except Exception as e:
            logger.error(f"Error processing incoming message: {e}")
            return {"success": False, "error": str(e)}

    def _parse_twilio_webhook(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Parse Twilio webhook payload."""
        return {
            "from": payload.get("From", "").replace("whatsapp:", ""),
            "to": payload.get("To", "").replace("whatsapp:", ""),
            "message": payload.get("Body", ""),
            "message_id": payload.get("MessageSid"),
            "timestamp": datetime.now().isoformat(),
            "provider": "twilio"
        }

    def _parse_messagebird_webhook(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Parse MessageBird webhook payload."""
        return {
            "from": payload.get("originator"),
            "to": payload.get("recipient"),
            "message": payload.get("body"),
            "message_id": payload.get("id"),
            "timestamp": payload.get("createdDatetime"),
            "provider": "messagebird"
        }

    def _parse_custom_webhook(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Parse custom WhatsApp API webhook payload."""
        return {
            "from": payload.get("from"),
            "to": payload.get("to"),
            "message": payload.get("message"),
            "message_id": payload.get("message_id"),
            "timestamp": payload.get("timestamp"),
            "provider": "custom"
        }

    async def get_message_history(self, phone_number: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get message history, optionally filtered by phone number."""
        if phone_number:
            return [msg for msg in self.message_history if msg.get("to") == phone_number]
        return self.message_history

    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()


# Singleton instance
_whatsapp_client: Optional[WhatsAppClient] = None


async def get_whatsapp_client(provider: str = "twilio") -> WhatsAppClient:
    """Get or create WhatsApp client singleton."""
    global _whatsapp_client
    if _whatsapp_client is None:
        _whatsapp_client = WhatsAppClient(provider=provider)
    return _whatsapp_client
