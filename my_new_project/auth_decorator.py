from functools import wraps
from fastapi import HTTPException
from subscription_manager import check_user_access, get_payment_options, initialize_paystack_payment

def require_subscription(func):
    """
    Decorator to protect backend functions
    Only allows access if user has active trial or paid subscription
    """
    @wraps(func)
    async def wrapper(user_id: str, *args, **kwargs):
        # Check if user has access
        has_access, message = check_user_access(user_id)
        
        if has_access:
            print(f"✓ Access granted: {message}")
            # User has access - run the function
            return await func(user_id, *args, **kwargs)
        else:
            print(f"✗ Access denied: {message}")
            # Return 402 Payment Required
            raise HTTPException(
                status_code=402,
                detail={
                    "error": "subscription_required",
                    "message": message,
                    "subscription_info": {
                        "price": 10.00,
                        "currency": "USD",
                        "duration": "30 days"
                    }
                }
            )
    
    return wrapper