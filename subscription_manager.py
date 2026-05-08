from supabase import create_client, Client
from datetime import datetime, timedelta
import requests
import hmac
import hashlib
import json
import uuid

# Supabase configuration
SUPABASE_URL = "https://vmssbtxiccfzuteyatxh.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InZtc3NidHhpY2NmenV0ZXlhdHhoIiwicm9sZSI6InNlcnZpY2Vfcm9sZSIsImlhdCI6MTc2NzcwOTM5OCwiZXhwIjoyMDgzMjg1Mzk4fQ.s3mBmEwT4V62uUo5TYJs6yeLbw-umtOiU_lh_MLXbTI"

# NOWPayments configuration
NOWPAYMENTS_API_KEY = "VBXR8SN-BK5MH2E-N0S6E4C-RGTXP2C"
NOWPAYMENTS_IPN_SECRET = "WhNBrzpghOmY3kJD8EuwEAieCmUZXQJY"
NOWPAYMENTS_API_URL = "https://api.nowpayments.io/v1/payment"

# Paystack configuration
PAYSTACK_SECRET_KEY = "your-paystack-secret-key"
PAYSTACK_PUBLIC_KEY = "your-paystack-public-key"
PAYSTACK_API_URL = "https://api.paystack.co"

# Subscription configuration
SUBSCRIPTION_PRICE = 49.00
SUBSCRIPTION_DURATION_DAYS = 30
TRIAL_DURATION_DAYS = 14  # Free trial period

# Initialize Supabase client
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

def create_new_user(username, email):
    """
    Create a new user with 14-day free trial
    """
    try:
        trial_start = datetime.now()
        trial_end = trial_start + timedelta(days=TRIAL_DURATION_DAYS)
        
        user_data = {
            'username': username,
            'email': email,
            'trial_start_date': trial_start.isoformat(),
            'trial_end_date': trial_end.isoformat(),
            'has_paid': False,
            'subscription_end_date': None,
            'created_at': trial_start.isoformat()
        }
        
        response = supabase.table('users').insert(user_data).execute()
        
        if response.data:
            print(f"✓ User created successfully!")
            print(f"Username: {username}")
            print(f"14-day free trial activated")
            print(f"Trial ends on: {trial_end.strftime('%Y-%m-%d %H:%M:%S')}")
            return response.data[0]
        else:
            print("Failed to create user")
            return None
            
    except Exception as e:
        print(f"Error creating user: {e}")
        return None

def check_user_access(user_id):
    """
    Check if user has access to backend features
    CRITICAL: Users MUST have access during their 14-day trial period
    Returns: tuple (has_access: bool, message: str)
    """
    try:
        # Validate UUID format
        try:
            uuid.UUID(str(user_id))
        except ValueError:
            return False, "Invalid User ID format. Please register to get a valid UUID."

        response = supabase.table('users').select('*').eq('id', user_id).execute()
        
        if not response.data:
            return False, "User not found. Please register for a free 14-day trial."
        
        user = response.data[0]
        current_time = datetime.now()
        
        # PRIORITY 1: Check if user has active paid subscription
        if user.get('has_paid') and user.get('subscription_end_date'):
            try:
                sub_end = datetime.fromisoformat(user.get('subscription_end_date'))
                if current_time <= sub_end:
                    days_left = (sub_end - current_time).days
                    return True, f"✓ Access granted - Subscription active ({days_left} days remaining)"
                else:
                    # Subscription expired, revoke access
                    supabase.table('users').update({'has_paid': False}).eq('id', user_id).execute()
            except (ValueError, TypeError) as e:
                print(f"Warning: Invalid subscription_end_date format: {e}")
        
        # PRIORITY 2: Check trial period (MUST be checked before denying access)
        # This ensures users get their full 14-day trial
        trial_end_date = user.get('trial_end_date')
        
        if trial_end_date:
            try:
                trial_end = datetime.fromisoformat(trial_end_date)
                if current_time <= trial_end:
                    days_left = (trial_end - current_time).days
                    hours_left = (trial_end - current_time).seconds // 3600
                    return True, f"✓ Access granted - Free trial active ({days_left} days, {hours_left} hours remaining)"
            except (ValueError, TypeError) as e:
                print(f"Warning: Invalid trial_end_date format: {e}")
        
        # PRIORITY 3: If user has creation date but no trial_end_date, give them trial
        # This handles edge cases where trial_end_date might be missing
        created_at = user.get('created_at')
        if created_at and not trial_end_date:
            try:
                created = datetime.fromisoformat(created_at)
                trial_end = created + timedelta(days=TRIAL_DURATION_DAYS)
                
                # Update database with calculated trial end date
                supabase.table('users').update({
                    'trial_end_date': trial_end.isoformat()
                }).eq('id', user_id).execute()
                
                if current_time <= trial_end:
                    days_left = (trial_end - current_time).days
                    return True, f"✓ Access granted - Free trial active ({days_left} days remaining)"
            except (ValueError, TypeError) as e:
                print(f"Warning: Could not calculate trial from created_at: {e}")
        
        # Only deny access if trial has genuinely expired
        return False, "Trial period has ended. Subscribe to continue accessing features."
            
    except Exception as e:
        print(f"Error checking user access: {e}")
        # On error, be generous - don't block access unless we're sure
        return True, f"Access granted (verification pending)"

def is_trial_active(user_id):
    """
    Quick check if user is still in trial period
    Returns True if trial is active, False otherwise
    """
    try:
        response = supabase.table('users').select('trial_end_date, created_at').eq('id', user_id).execute()
        
        if not response.data:
            return False
        
        user = response.data[0]
        current_time = datetime.now()
        
        # Check trial_end_date
        if user.get('trial_end_date'):
            trial_end = datetime.fromisoformat(user.get('trial_end_date'))
            return current_time <= trial_end
        
        # Fallback: check created_at
        if user.get('created_at'):
            created = datetime.fromisoformat(user.get('created_at'))
            trial_end = created + timedelta(days=TRIAL_DURATION_DAYS)
            return current_time <= trial_end
        
        return False
    except Exception:
        return False

# ==================== NOWPayments Integration ====================

def create_nowpayments_invoice(user_id, email):
    """
    Create a NOWPayments invoice for crypto payment
    """
    try:
        response = supabase.table('users').select('username, email').eq('id', user_id).execute()
        
        if not response.data:
            return None, "User not found"
        
        user = response.data[0]
        
        headers = {
            'x-api-key': NOWPAYMENTS_API_KEY,
            'Content-Type': 'application/json'
        }
        
        payload = {
            'price_amount': SUBSCRIPTION_PRICE,
            'price_currency': 'usd',
            'order_id': f'user_{user_id}_{int(datetime.now().timestamp())}',
            'order_description': f'Monthly Subscription - {user["username"]}',
            'ipn_callback_url': 'https://your-domain.com/api/nowpayments/webhook',
            'success_url': 'https://your-domain.com/payment-success',
            'cancel_url': 'https://your-domain.com/payment-cancel'
        }
        
        response = requests.post(
            f'{NOWPAYMENTS_API_URL}/invoice',
            headers=headers,
            json=payload
        )
        
        if response.status_code == 200:
            invoice_data = response.json()
            print(f"NOWPayments invoice created successfully!")
            print(f"Invoice URL: {invoice_data['invoice_url']}")
            print(f"Invoice ID: {invoice_data['id']}")
            return invoice_data, None
        else:
            return None, f"Error creating invoice: {response.text}"
            
    except Exception as e:
        return None, f"Error: {e}"

def verify_nowpayments_webhook(request_data, signature):
    """
    Verify NOWPayments IPN webhook signature
    """
    try:
        sorted_data = json.dumps(request_data, sort_keys=True, separators=(',', ':'))
        expected_signature = hmac.new(
            NOWPAYMENTS_IPN_SECRET.encode('utf-8'),
            sorted_data.encode('utf-8'),
            hashlib.sha512
        ).hexdigest()
        
        return hmac.compare_digest(expected_signature, signature)
    except Exception as e:
        print(f"Error verifying webhook: {e}")
        return False

def handle_nowpayments_webhook(webhook_data, signature):
    """
    Handle NOWPayments webhook for payment confirmation
    """
    if not verify_nowpayments_webhook(webhook_data, signature):
        return False, "Invalid signature"
    
    payment_status = webhook_data.get('payment_status')
    order_id = webhook_data.get('order_id')
    
    if payment_status == 'finished':
        user_id = order_id.split('_')[1]
        success = activate_subscription(user_id, 'nowpayments', webhook_data.get('payment_id'))
        return success, "Payment processed successfully"
    
    return False, f"Payment status: {payment_status}"

# ==================== Paystack Integration ====================

def initialize_paystack_payment(user_id, email):
    """
    Initialize Paystack payment
    """
    try:
        response = supabase.table('users').select('username, email').eq('id', user_id).execute()
        
        if not response.data:
            return None, "User not found"
        
        user = response.data[0]
        amount_in_kobo = int(SUBSCRIPTION_PRICE * 100)
        
        headers = {
            'Authorization': f'Bearer {PAYSTACK_SECRET_KEY}',
            'Content-Type': 'application/json'
        }
        
        payload = {
            'email': email or user['email'],
            'amount': amount_in_kobo,
            'reference': f'user_{user_id}_{int(datetime.now().timestamp())}',
            'metadata': {
                'user_id': user_id,
                'username': user['username'],
                'subscription_type': 'monthly'
            },
            'callback_url': 'https://your-domain.com/payment-success',
            'channels': ['card', 'bank', 'ussd', 'qr', 'mobile_money', 'bank_transfer']
        }
        
        response = requests.post(
            f'{PAYSTACK_API_URL}/transaction/initialize',
            headers=headers,
            json=payload
        )
        
        if response.status_code == 200:
            payment_data = response.json()
            if payment_data['status']:
                print(f"Paystack payment initialized successfully!")
                print(f"Payment URL: {payment_data['data']['authorization_url']}")
                print(f"Reference: {payment_data['data']['reference']}")
                return payment_data['data'], None
            else:
                return None, payment_data['message']
        else:
            return None, f"Error initializing payment: {response.text}"
            
    except Exception as e:
        return None, f"Error: {e}"

def verify_paystack_payment(reference):
    """
    Verify Paystack payment
    """
    try:
        headers = {
            'Authorization': f'Bearer {PAYSTACK_SECRET_KEY}'
        }
        
        response = requests.get(
            f'{PAYSTACK_API_URL}/transaction/verify/{reference}',
            headers=headers
        )
        
        if response.status_code == 200:
            payment_data = response.json()
            if payment_data['status'] and payment_data['data']['status'] == 'success':
                user_id = payment_data['data']['metadata']['user_id']
                success = activate_subscription(user_id, 'paystack', reference)
                return success, "Payment verified successfully"
            else:
                return False, f"Payment status: {payment_data['data']['status']}"
        else:
            return False, f"Error verifying payment: {response.text}"
            
    except Exception as e:
        return False, f"Error: {e}"

def handle_paystack_webhook(webhook_data, signature):
    """
    Handle Paystack webhook for payment confirmation
    """
    try:
        expected_signature = hmac.new(
            PAYSTACK_SECRET_KEY.encode('utf-8'),
            json.dumps(webhook_data).encode('utf-8'),
            hashlib.sha512
        ).hexdigest()
        
        if not hmac.compare_digest(expected_signature, signature):
            return False, "Invalid signature"
        
        event = webhook_data.get('event')
        
        if event == 'charge.success':
            data = webhook_data['data']
            user_id = data['metadata']['user_id']
            reference = data['reference']
            
            success = activate_subscription(user_id, 'paystack', reference)
            return success, "Payment processed successfully"
        
        return False, f"Unhandled event: {event}"
        
    except Exception as e:
        return False, f"Error: {e}"

# ==================== Subscription Management ====================

def activate_subscription(user_id, payment_provider, transaction_id):
    """
    Activate user subscription after successful payment
    """
    try:
        subscription_end = datetime.now() + timedelta(days=SUBSCRIPTION_DURATION_DAYS)
        
        update_data = {
            'has_paid': True,
            'subscription_end_date': subscription_end.isoformat(),
            'last_payment_date': datetime.now().isoformat(),
            'payment_provider': payment_provider,
            'last_transaction_id': transaction_id
        }
        
        response = supabase.table('users').update(update_data).eq('id', user_id).execute()
        
        if response.data:
            print(f"✓ Subscription activated for user {user_id}")
            print(f"Valid until: {subscription_end.strftime('%Y-%m-%d %H:%M:%S')}")
            return True
        else:
            print("Failed to activate subscription")
            return False
            
    except Exception as e:
        print(f"Error activating subscription: {e}")
        return False

def get_payment_options(user_id):
    """
    Get available payment options for user
    """
    print(f"\n=== Payment Options ===")
    print(f"Subscription Price: ${SUBSCRIPTION_PRICE}")
    print(f"Duration: {SUBSCRIPTION_DURATION_DAYS} days")
    print("\n1. Crypto Payment (NOWPayments)")
    print("   - Bitcoin, Ethereum, USDT, and 150+ cryptocurrencies")
    print("\n2. Card/Bank Payment (Paystack)")
    print("   - Debit/Credit Cards")
    print("   - Bank Transfer")
    print("   - USSD")
    print("   - Mobile Money")
    
    return {
        'price': SUBSCRIPTION_PRICE,
        'duration_days': SUBSCRIPTION_DURATION_DAYS,
        'providers': ['nowpayments', 'paystack']
    }

def execute_backend_feature(user_id, feature_name="backend_feature"):
    """
    Execute backend feature - grants access during 14-day trial
    """
    has_access, message = check_user_access(user_id)
    
    if has_access:
        print(f"✓ {message}")
        print(f"Executing {feature_name}...")
        # Your actual backend code goes here
        return True
    else:
        print(f"✗ {message}")
        print("\nYour free trial has ended. To continue, please subscribe:")
        get_payment_options(user_id)
        return False

def get_trial_status(user_id):
    """
    Get detailed trial and subscription status for a user
    """
    try:
        response = supabase.table('users').select('*').eq('id', user_id).execute()
        
        if not response.data:
            print("User not found")
            return None
        
        user = response.data[0]
        current_time = datetime.now()
        
        status = {
            'user_id': user.get('id'),
            'username': user.get('username'),
            'has_paid': user.get('has_paid'),
        }
        
        # Trial information
        if user.get('trial_end_date'):
            trial_end = datetime.fromisoformat(user.get('trial_end_date'))
            status['trial_end_date'] = trial_end.strftime('%Y-%m-%d %H:%M:%S')
            status['trial_active'] = current_time <= trial_end
            days_remaining = (trial_end - current_time).days
            status['trial_days_remaining'] = max(0, days_remaining)
        elif user.get('created_at'):
            created = datetime.fromisoformat(user.get('created_at'))
            trial_end = created + timedelta(days=TRIAL_DURATION_DAYS)
            status['trial_end_date'] = trial_end.strftime('%Y-%m-%d %H:%M:%S')
            status['trial_active'] = current_time <= trial_end
            days_remaining = (trial_end - current_time).days
            status['trial_days_remaining'] = max(0, days_remaining)
        
        # Subscription information
        if user.get('subscription_end_date'):
            sub_end = datetime.fromisoformat(user.get('subscription_end_date'))
            status['subscription_end_date'] = sub_end.strftime('%Y-%m-%d %H:%M:%S')
            status['subscription_active'] = current_time <= sub_end
            days_remaining = (sub_end - current_time).days
            status['subscription_days_remaining'] = max(0, days_remaining)
        
        print(f"\n=== Status for {status['username']} ===")
        print(f"Has Paid Subscription: {status['has_paid']}")
        
        if 'trial_active' in status:
            print(f"\nTrial Status: {'✓ ACTIVE' if status['trial_active'] else '✗ EXPIRED'}")
            print(f"Trial End Date: {status['trial_end_date']}")
            print(f"Trial Days Remaining: {status['trial_days_remaining']}")
        
        if 'subscription_end_date' in status:
            print(f"\nSubscription Status: {'✓ ACTIVE' if status['subscription_active'] else '✗ EXPIRED'}")
            print(f"Subscription End Date: {status['subscription_end_date']}")
            print(f"Subscription Days Remaining: {status['subscription_days_remaining']}")
        
        return status
            
    except Exception as e:
        print(f"Error getting status: {e}")
        return None

# Example usage
if __name__ == "__main__":
    # Create a new user with 14-day free trial
    # new_user = create_new_user("john_doe", "john@example.com")
    
    # Check user access (will return True during 14-day trial)
    # user_id = "your-user-uuid-here"
    # execute_backend_feature(user_id)
    
    # Get detailed status
    # get_trial_status(user_id)
    
    # Payment options (only needed after trial expires)
    # Initialize NOWPayments (crypto)
    # invoice, error = create_nowpayments_invoice(user_id, "user@example.com")
    
    # Initialize Paystack (card/bank)
    # payment, error = initialize_paystack_payment(user_id, "user@example.com")
    
    pass