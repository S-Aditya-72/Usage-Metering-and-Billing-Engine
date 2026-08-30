from sqlalchemy import Column, String, Integer, DateTime, UniqueConstraint
from datetime import datetime
from database import Base

class Tenant(Base):
    __tablename__ = "tenants"
    id = Column(String, primary_key=True, index=True)
    plan_tier = Column(String, default="Free") # "Free" or "Pro"

class UsageEvent(Base):
    __tablename__ = "usage_events"

    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(String, index=True, nullable=False)
    idempotency_key = Column(String, nullable=False)
    
    # Token breakdown for exact cost calculation
    input_tokens = Column(Integer, default=0)
    cached_input_tokens = Column(Integer, default=0)
    output_tokens = Column(Integer, default=0)
    reasoning_tokens = Column(Integer, default=0)
    
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_tenant_idempotency'),
    )

class WebhookEvent(Base):
    __tablename__ = "webhook_events"

    # Razorpay's unique event ID will be the primary key! 
    # This makes duplicates mathematically impossible.
    provider_event_id = Column(String, primary_key=True, index=True)
    event_type = Column(String, nullable=False)
    processed_at = Column(DateTime, default=datetime.utcnow)