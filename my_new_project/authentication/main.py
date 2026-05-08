from fastapi import FastAPI, Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import secrets

from database import get_db, init_db
from models import User, SubscriptionStatus
from schemas import (
    UserCreate, 
    UserResponse, 
    Token, 
    SubscriptionStatusResponse,
    PaymentInitiate,
    PaymentVerify,
    PaymentResponse
)
from auth import (
    hash_password,
    authenticate_user,
    create_access_token,
    get_current_user,
    require_active_subscription,
    check_subscription_status
)
from config import TRIAL_PERIOD_DAYS, SUBSCRIPTION_PRICES
from payment_services import flutterwave, nowpayments

app = FastAPI(title="FastAPI Auth with Free Trial & Payments")

# Initialize database on startup
@app.on_event("startup")
def startup_event():
    init_db()
    print("Database tables created successfully!")

@app.get("/")
def root():
    return {"message": "Welcome to FastAPI Auth API with Free Trial and Payment Integration!"}

# ==================== AUTH ENDPOINTS ====================

@app.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(user: UserCreate, db: Session = Depends(get_db)):
    """Register a new user with automatic free trial"""
    
    # Check if email exists
    if db.query(User).filter(User.email == user.email).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Check if username exists
    if db.query(User).filter(User.username == user.username).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already taken"
        )
    
    # Create user with free trial
    trial_end = datetime.utcnow() + timedelta(days=TRIAL_PERIOD_DAYS)
    
    db_user = User(
        username=user.username,
        email=user.email,
        hashed_password=hash_password(user.password),
        trial_ends_at=trial_end,
        subscription_status=SubscriptionStatus.TRIAL
    )
    
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    
    return db_user

@app.post("/token", response_model=Token)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    """Login and get access token"""
    user = authenticate_user(db, form_data.username, form_data.password)
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token = create_access_token(data={"sub": user.username})
    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/me", response_model=UserResponse)
def read_users_me(current_user: User = Depends(get_current_user)):
    """Get current user information"""
    return current_user

# ==================== SUBSCRIPTION ENDPOINTS ====================

@app.get("/subscription-status", response_model=SubscriptionStatusResponse)
def get_subscription_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Check subscription status"""
    has_access = check_subscription_status(current_user, db)
    
    response = {
        "status": current_user.subscription_status.value,
        "has_access": has_access,
        "days_remaining": None,
        "trial_ends_at": None,
        "subscription_ends_at": None
    }
    
    if current_user.subscription_status == SubscriptionStatus.TRIAL:
        if current_user.trial_ends_at:
            days_left = (current_user.trial_ends_at - datetime.utcnow()).days
            response["days_remaining"] = max(0, days_left)
            response["trial_ends_at"] = current_user.trial_ends_at
    
    if current_user.subscription_status == SubscriptionStatus.ACTIVE:
        response["subscription_ends_at"] = current_user.subscription_ends_at
    
    return response

# ==================== PAYMENT ENDPOINTS ====================

@app.post("/payment/initialize", response_model=PaymentResponse)
def initialize_payment(
    payment: PaymentInitiate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Initialize payment with either Flutterwave (Naira) or NOWPayments (Crypto)
    
    Example request body:
    {
        "plan": "monthly",
        "payment_method": "flutterwave"
    }
    
    OR for crypto:
    {
        "plan": "monthly",
        "payment_method": "crypto",
        "crypto_currency": "USDTTRC20"
    }
    """
    # Validate plan
    if payment.plan not in ["monthly", "quarterly", "yearly"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid plan. Choose: monthly, quarterly, or yearly"
        )
    
    if payment.payment_method == "flutterwave":
        # Flutterwave payment (Naira)
        amount = SUBSCRIPTION_PRICES["naira"][payment.plan]
        
        result = flutterwave.initialize_payment(
            email=current_user.email,
            amount=amount,
            plan=payment.plan,
            user_id=current_user.id,
            currency="NGN"
        )
        
        if not result["success"]:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=result.get("message", "Payment initialization failed")
            )
        
        return {
            "payment_url": result["payment_link"],
            "reference": result["tx_ref"],
            "payment_method": "flutterwave",
            "amount": amount,
            "currency": "NGN"
        }
    
    elif payment.payment_method == "crypto":
        # NOWPayments (Cryptocurrency)
        amount_usd = SUBSCRIPTION_PRICES["usd"][payment.plan]
        order_id = f"NOW_SUB_{current_user.id}_{secrets.token_urlsafe(8)}"
        
        result = nowpayments.create_payment(
            price_amount=amount_usd,
            price_currency="USD",
            pay_currency=payment.crypto_currency,
            order_id=order_id,
            user_id=current_user.id,
            plan=payment.plan
        )
        
        if not result["success"]:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=result.get("message", "Crypto payment initialization failed")
            )
        
        return {
            "payment_url": result.get("payment_url", ""),
            "reference": result["payment_id"],
            "payment_method": "crypto",
            "amount": amount_usd,
            "currency": "USD",
            "pay_address": result.get("pay_address"),
            "pay_amount": result.get("pay_amount"),
            "pay_currency": result.get("pay_currency")
        }
    
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid payment method. Choose 'flutterwave' or 'crypto'"
        )

@app.post("/payment/verify")
def verify_payment(
    payment: PaymentVerify,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Verify payment and activate subscription
    
    Example request body:
    {
        "transaction_id": "FLW_SUB_123_xxxxx",
        "payment_method": "flutterwave"
    }
    """
    if payment.payment_method == "flutterwave":
        # Verify Flutterwave payment
        result = flutterwave.verify_payment(payment.transaction_id)
        
        if not result["success"] or result["status"] != "successful":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Payment verification failed or payment not successful"
            )
        
        metadata = result.get("metadata", {})
        plan = metadata.get("plan", "monthly")
        
    elif payment.payment_method == "crypto":
        # Check NOWPayments status
        result = nowpayments.get_payment_status(payment.transaction_id)
        
        if not result["success"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Payment verification failed"
            )
        
        # Check if payment is confirmed
        payment_status = result.get("payment_status", "")
        if payment_status not in ["finished", "confirmed"]:
            return {
                "message": f"Payment not yet confirmed. Current status: {payment_status}",
                "status": payment_status,
                "note": "Please wait for blockchain confirmation. This usually takes a few minutes."
            }
        
        # Default plan (you might want to store this in the order_id)
        plan = "monthly"
    
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid payment method"
        )
    
    # Activate subscription
    duration_map = {
        "monthly": 30,
        "quarterly": 90,
        "yearly": 365
    }
    
    days = duration_map.get(plan, 30)
    
    current_user.subscription_status = SubscriptionStatus.ACTIVE
    current_user.subscription_ends_at = datetime.utcnow() + timedelta(days=days)
    
    db.commit()
    db.refresh(current_user)
    
    return {
        "message": "Payment successful! Subscription activated.",
        "plan": plan,
        "subscription_ends_at": current_user.subscription_ends_at,
        "status": current_user.subscription_status.value
    }

@app.get("/payment/crypto-currencies")
def get_crypto_currencies(current_user: User = Depends(get_current_user)):
    """
    Get list of available cryptocurrencies for payment
    """
    result = nowpayments.get_available_currencies()
    
    if not result["success"]:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch available cryptocurrencies"
        )
    
    # Popular cryptocurrencies
    popular = ["USDTTRC20", "BTC", "ETH", "USDTERC20", "LTC", "TRX", "BNB"]
    all_currencies = result["currencies"]
    
    return {
        "popular": [c for c in popular if c in all_currencies],
        "all": all_currencies[:50]  # Limit to first 50 for readability
    }

@app.get("/payment/crypto-status")
def check_crypto_payment_status(
    payment_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    Check status of cryptocurrency payment
    
    Usage: GET /payment/crypto-status?payment_id=12345678
    """
    result = nowpayments.get_payment_status(payment_id)
    
    if not result["success"]:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to check payment status"
        )
    
    return {
        "payment_id": payment_id,
        "status": result.get("payment_status"),
        "pay_amount": result.get("pay_amount"),
        "actually_paid": result.get("actually_paid"),
        "message": "Payment confirmed!" if result.get("payment_status") == "finished" else "Waiting for confirmation..."
    }

@app.get("/payment/pricing")
def get_pricing():
    """
    Get subscription pricing for all plans
    """
    return {
        "naira": {
            "monthly": {
                "price": SUBSCRIPTION_PRICES["naira"]["monthly"],
                "currency": "NGN",
                "duration": "30 days",
                "per_month": SUBSCRIPTION_PRICES["naira"]["monthly"]
            },
            "quarterly": {
                "price": SUBSCRIPTION_PRICES["naira"]["quarterly"],
                "currency": "NGN",
                "duration": "90 days",
                "per_month": SUBSCRIPTION_PRICES["naira"]["quarterly"] / 3,
                "savings": "20%"
            },
            "yearly": {
                "price": SUBSCRIPTION_PRICES["naira"]["yearly"],
                "currency": "NGN",
                "duration": "365 days",
                "per_month": SUBSCRIPTION_PRICES["naira"]["yearly"] / 12,
                "savings": "33%"
            }
        },
        "usd": {
            "monthly": {
                "price": SUBSCRIPTION_PRICES["usd"]["monthly"],
                "currency": "USD",
                "duration": "30 days",
                "per_month": SUBSCRIPTION_PRICES["usd"]["monthly"]
            },
            "quarterly": {
                "price": SUBSCRIPTION_PRICES["usd"]["quarterly"],
                "currency": "USD",
                "duration": "90 days",
                "per_month": SUBSCRIPTION_PRICES["usd"]["quarterly"] / 3,
                "savings": "20%"
            },
            "yearly": {
                "price": SUBSCRIPTION_PRICES["usd"]["yearly"],
                "currency": "USD",
                "duration": "365 days",
                "per_month": SUBSCRIPTION_PRICES["usd"]["yearly"] / 12,
                "savings": "33%"
            }
        }
    }

# ==================== WEBHOOK ENDPOINTS ====================

@app.post("/payment/flutterwave-webhook")
async def flutterwave_webhook(request: Request, db: Session = Depends(get_db)):
    """
    Webhook endpoint for Flutterwave payment notifications
    Flutterwave will call this URL when payment status changes
    """
    try:
        body = await request.json()
        
        # TODO: Verify webhook signature for security
        # signature = request.headers.get("verif-hash")
        # if signature != FLUTTERWAVE_WEBHOOK_SECRET:
        #     raise HTTPException(status_code=401, detail="Invalid signature")
        
        if body.get("event") == "charge.completed":
            data = body.get("data", {})
            
            if data.get("status") == "successful":
                # Extract metadata
                metadata = data.get("meta", {})
                user_id = metadata.get("user_id")
                plan = metadata.get("plan", "monthly")
                
                if user_id:
                    # Activate user subscription
                    user = db.query(User).filter(User.id == user_id).first()
                    if user:
                        duration_map = {"monthly": 30, "quarterly": 90, "yearly": 365}
                        days = duration_map.get(plan, 30)
                        
                        user.subscription_status = SubscriptionStatus.ACTIVE
                        user.subscription_ends_at = datetime.utcnow() + timedelta(days=days)
                        db.commit()
                        
                        print(f"✅ Webhook: Activated subscription for user {user_id}")
        
        return {"status": "received"}
    
    except Exception as e:
        print(f"❌ Webhook error: {e}")
        return {"status": "error", "message": str(e)}

@app.post("/payment/nowpayments-webhook")
async def nowpayments_webhook(request: Request, db: Session = Depends(get_db)):
    """
    Webhook endpoint for NOWPayments (IPN) notifications
    NOWPayments will call this URL when crypto payment is confirmed
    """
    try:
        body = await request.json()
        signature = request.headers.get("x-nowpayments-sig", "")
        
        # Verify signature
        if not nowpayments.verify_ipn(body, signature):
            raise HTTPException(status_code=401, detail="Invalid signature")
        
        if body.get("payment_status") == "finished":
            # Payment confirmed!
            order_id = body.get("order_id", "")
            
            # Extract user_id from order_id (format: NOW_SUB_{user_id}_{token})
            try:
                parts = order_id.split("_")
                if len(parts) >= 3 and parts[0] == "NOW" and parts[1] == "SUB":
                    user_id = int(parts[2])
                    
                    user = db.query(User).filter(User.id == user_id).first()
                    if user:
                        # Default to monthly (you can enhance this by storing plan in order_id)
                        plan = "monthly"
                        duration_map = {"monthly": 30, "quarterly": 90, "yearly": 365}
                        days = duration_map.get(plan, 30)
                        
                        user.subscription_status = SubscriptionStatus.ACTIVE
                        user.subscription_ends_at = datetime.utcnow() + timedelta(days=days)
                        db.commit()
                        
                        print(f"✅ Webhook: Activated crypto subscription for user {user_id}")
            except:
                pass
        
        return {"status": "received"}
    
    except Exception as e:
        print(f"❌ Webhook error: {e}")
        return {"status": "error", "message": str(e)}

# ==================== PROTECTED ENDPOINTS ====================

@app.get("/premium-content")
def get_premium_content(current_user: User = Depends(require_active_subscription)):
    """Example of a premium feature that requires active subscription"""
    return {
        "message": f"Hello {current_user.username}! Welcome to premium content.",
        "content": "This is exclusive content only available to subscribers."
    }

@app.get("/dashboard")
def dashboard(current_user: User = Depends(require_active_subscription)):
    """Protected dashboard endpoint"""
    return {
        "message": "Welcome to your dashboard!",
        "user": current_user.username,
        "subscription": current_user.subscription_status.value
    }

# Run the app
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)