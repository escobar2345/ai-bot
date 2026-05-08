from pydantic import BaseModel, EmailStr
from datetime import datetime
from typing import Optional, Literal

# ==================== EXISTING SCHEMAS (FROM BEFORE) ====================

class UserCreate(BaseModel):
    username: str
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    subscription_status: str
    trial_ends_at: Optional[datetime]
    subscription_ends_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    username: Optional[str] = None

class SubscriptionStatusResponse(BaseModel):
    status: str
    has_access: bool
    days_remaining: Optional[int] = None
    trial_ends_at: Optional[datetime] = None
    subscription_ends_at: Optional[datetime] = None

# ==================== NEW PAYMENT SCHEMAS ====================

class PaymentInitiate(BaseModel):
    plan: Literal["monthly", "quarterly", "yearly"]
    payment_method: Literal["flutterwave", "crypto"]
    crypto_currency: Optional[str] = "USDTTRC20"

class PaymentVerify(BaseModel):
    transaction_id: str
    payment_method: Literal["flutterwave", "crypto"]

class PaymentResponse(BaseModel):
    payment_url: str
    reference: str
    payment_method: str
    amount: float
    currency: str
    pay_address: Optional[str] = None
    pay_amount: Optional[float] = None
    pay_currency: Optional[str] = None