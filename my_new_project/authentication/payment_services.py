import requests
import hmac
import hashlib
from typing import Dict, Optional
from datetime import datetime
import secrets
from config import (
    FLUTTERWAVE_SECRET_KEY,
    FLUTTERWAVE_PUBLIC_KEY,
    NOWPAYMENTS_API_KEY,
    NOWPAYMENTS_IPN_SECRET,
    SUBSCRIPTION_PRICES
)


class FlutterwaveService:
    """Handle Flutterwave payment integration (Naira payments)"""
    
    def __init__(self):
        self.secret_key = FLUTTERWAVE_SECRET_KEY
        self.public_key = FLUTTERWAVE_PUBLIC_KEY
        self.base_url = "https://api.flutterwave.com/v3"
        self.headers = {
            "Authorization": f"Bearer {self.secret_key}",
            "Content-Type": "application/json"
        }
    
    def initialize_payment(
        self,
        email: str,
        amount: float,
        plan: str,
        user_id: int,
        currency: str = "NGN"
    ) -> Dict:
        """
        Initialize Flutterwave payment
        
        Returns payment link for user
        """
        url = f"{self.base_url}/payments"
        
        # Generate unique transaction reference
        tx_ref = f"FLW_SUB_{user_id}_{secrets.token_urlsafe(8)}"
        
        payload = {
            "tx_ref": tx_ref,
            "amount": amount,
            "currency": currency,
            "redirect_url": "http://yourwebsite.com/payment/callback",  # Change this!
            "payment_options": "card,banktransfer,ussd,mobilemoney",
            "customer": {
                "email": email,
                "name": f"User {user_id}"
            },
            "customizations": {
                "title": "Subscription Payment",
                "description": f"{plan.title()} Subscription",
                "logo": "http://yourwebsite.com/logo.png"
            },
            "meta": {
                "user_id": user_id,
                "plan": plan
            }
        }
        
        try:
            response = requests.post(url, json=payload, headers=self.headers)
            response.raise_for_status()
            data = response.json()
            
            if data["status"] == "success":
                return {
                    "success": True,
                    "payment_link": data["data"]["link"],
                    "tx_ref": tx_ref
                }
            else:
                return {
                    "success": False,
                    "message": data.get("message", "Payment initialization failed")
                }
                
        except requests.exceptions.RequestException as e:
            return {
                "success": False,
                "message": f"Network error: {str(e)}"
            }
    
    def verify_payment(self, transaction_id: str) -> Dict:
        """
        Verify Flutterwave payment
        """
        url = f"{self.base_url}/transactions/{transaction_id}/verify"
        
        try:
            response = requests.get(url, headers=self.headers)
            response.raise_for_status()
            data = response.json()
            
            if data["status"] == "success":
                transaction = data["data"]
                return {
                    "success": True,
                    "status": transaction["status"],  # "successful", "failed"
                    "amount": transaction["amount"],
                    "currency": transaction["currency"],
                    "customer_email": transaction["customer"]["email"],
                    "tx_ref": transaction["tx_ref"],
                    "metadata": transaction.get("meta", {})
                }
            else:
                return {
                    "success": False,
                    "message": "Verification failed"
                }
                
        except requests.exceptions.RequestException as e:
            return {
                "success": False,
                "message": f"Network error: {str(e)}"
            }


class NOWPaymentsService:
    """Handle NOWPayments integration (Cryptocurrency payments)"""
    
    def __init__(self):
        self.api_key = NOWPAYMENTS_API_KEY
        self.base_url = "https://api.nowpayments.io/v1"
        self.headers = {
            "x-api-key": self.api_key,
            "Content-Type": "application/json"
        }
    
    def get_available_currencies(self) -> Dict:
        """Get list of available cryptocurrencies"""
        url = f"{self.base_url}/currencies"
        
        try:
            response = requests.get(url, headers=self.headers)
            response.raise_for_status()
            data = response.json()
            return {
                "success": True,
                "currencies": data.get("currencies", [])
            }
        except Exception as e:
            return {
                "success": False,
                "message": str(e)
            }
    
    def create_payment(
        self,
        price_amount: float,
        price_currency: str,
        pay_currency: str,
        order_id: str,
        user_id: int,
        plan: str
    ) -> Dict:
        """
        Create cryptocurrency payment
        
        Args:
            price_amount: Amount in USD
            price_currency: "USD"
            pay_currency: Cryptocurrency (e.g., "USDTTRC20", "BTC", "ETH")
            order_id: Unique order reference
            user_id: User ID
            plan: Subscription plan
        """
        url = f"{self.base_url}/payment"
        
        payload = {
            "price_amount": price_amount,
            "price_currency": price_currency,
            "pay_currency": pay_currency,
            "ipn_callback_url": "http://yourwebsite.com/payment/nowpayments-webhook",
            "order_id": order_id,
            "order_description": f"{plan.title()} Subscription",
            "is_fixed_rate": True,
            "is_fee_paid_by_user": True
        }
        
        try:
            response = requests.post(url, json=payload, headers=self.headers)
            response.raise_for_status()
            data = response.json()
            
            return {
                "success": True,
                "payment_id": data["payment_id"],
                "payment_status": data["payment_status"],
                "pay_address": data["pay_address"],
                "pay_amount": data["pay_amount"],
                "pay_currency": data["pay_currency"],
                "price_amount": data["price_amount"],
                "price_currency": data["price_currency"],
                "order_id": data["order_id"],
                "payment_url": data.get("invoice_url")  # Optional invoice page
            }
                
        except requests.exceptions.RequestException as e:
            return {
                "success": False,
                "message": f"Network error: {str(e)}"
            }
    
    def get_payment_status(self, payment_id: str) -> Dict:
        """Check status of cryptocurrency payment"""
        url = f"{self.base_url}/payment/{payment_id}"
        
        try:
            response = requests.get(url, headers=self.headers)
            response.raise_for_status()
            data = response.json()
            
            return {
                "success": True,
                "payment_status": data["payment_status"],  # "waiting", "confirming", "confirmed", "finished", "failed"
                "pay_amount": data.get("pay_amount"),
                "actually_paid": data.get("actually_paid"),
                "outcome_amount": data.get("outcome_amount"),
                "order_id": data.get("order_id")
            }
                
        except requests.exceptions.RequestException as e:
            return {
                "success": False,
                "message": f"Network error: {str(e)}"
            }
    
    def verify_ipn(self, request_data: str, signature: str) -> bool:
        """Verify IPN webhook signature from NOWPayments"""
        sorted_data = dict(sorted(request_data.items()))
        json_data = str(sorted_data).replace("'", '"').replace(" ", "")
        
        expected_signature = hmac.new(
            NOWPAYMENTS_IPN_SECRET.encode(),
            json_data.encode(),
            hashlib.sha512
        ).hexdigest()
        
        return hmac.compare_digest(signature, expected_signature)


# Create global instances
flutterwave = FlutterwaveService()
nowpayments = NOWPaymentsService()