import os
import razorpay
from payment_provider import PaymentProvider

class RazorpayProvider(PaymentProvider):
    def __init__(self):
        # Load keys from .env
        self.key_id = os.getenv("RAZORPAY_KEY_ID")
        self.key_secret = os.getenv("RAZORPAY_KEY_SECRET")
        
        
        
        if self.key_id and self.key_secret and "placeholder" not in self.key_id:
            self.client = razorpay.Client(auth=(self.key_id, self.key_secret))
        else:
            self.client = None

    def generate_checkout_link(self, tenant_id: str, plan_name: str) -> str:
        if not self.client:
            return f"http://mock-razorpay.test/checkout/{tenant_id}"

        # Create a Razorpay Payment Link simulating a Pro Plan upgrade
        # We use reference_id to securely attach the tenant_id to the payment!
        try:
            payment_link = self.client.payment_link.create({
                "amount": 100000, # 1000 INR (in paise)
                "currency": "INR",
                "accept_partial": False,
                "description": f"Upgrade to {plan_name} Plan",
                "reference_id": tenant_id, # Crucial: links webhook back to this tenant
                "notify": {"sms": False, "email": False},
                "reminder_enable": False
            })
            return payment_link["short_url"]
        except Exception as e:
            print(f"Razorpay Error: {e}")
            raise e

    def verify_webhook(self, payload: str, signature: str, secret: str) -> bool:
        if not self.client:
            return True # Allow mock webhooks for testing if no keys are set
            
        try:
            self.client.utility.verify_webhook_signature(payload, signature, secret)
            return True
        except Exception:
            return False