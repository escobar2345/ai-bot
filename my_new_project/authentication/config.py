import os
from dotenv import load_dotenv

load_dotenv()

# Database configuration
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:your_password@localhost:5432/fastapi_auth_db"
)

# Security configuration
SECRET_KEY = os.getenv("SECRET_KEY", "your-secret-key-change-this-in-production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

# Trial configuration
TRIAL_PERIOD_DAYS = 14

# ==================== PAYMENT CONFIGURATIONS (NEW) ====================

# Flutterwave
FLUTTERWAVE_SECRET_KEY = os.getenv("FLUTTERWAVE_SECRET_KEY", "FLWSECK_TEST-your-key")
FLUTTERWAVE_PUBLIC_KEY = os.getenv("FLUTTERWAVE_PUBLIC_KEY", "FLWPUBK_TEST-your-key")

# NOWPayments
NOWPAYMENTS_API_KEY = os.getenv("NOWPAYMENTS_API_KEY", "your-nowpayments-api-key")
NOWPAYMENTS_IPN_SECRET = os.getenv("NOWPAYMENTS_IPN_SECRET", "your-ipn-secret")

# Subscription pricing
SUBSCRIPTION_PRICES = {
    "naira": {
        "monthly": 5000,
        "quarterly": 12000,
        "yearly": 40000
    },
    "usd": {
        "monthly": 10,
        "quarterly": 25,
        "yearly": 80
    }
}