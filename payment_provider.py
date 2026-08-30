from abc import ABC, abstractmethod

class PaymentProvider(ABC):
    """
    Abstract interface for payment providers.
    This ensures our business logic is provider-agnostic.
    """
    
    @abstractmethod
    def generate_checkout_link(self, tenant_id: str, plan_name: str) -> str:
        """Generates a checkout URL for the customer to pay."""
        pass
        
    @abstractmethod
    def verify_webhook(self, payload: str, signature: str, secret: str) -> bool:
        """Verifies the cryptographic signature of incoming webhooks."""
        pass