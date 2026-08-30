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
    event_type = Column(String, nullable=False) # e.g., 'api_call', 'ai_token'
    quantity = Column(Integer, nullable=False)
    idempotency_key = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # THE MAGIC: Prevents the exact same request from being charged twice
    __table_args__ = (
        UniqueConstraint('tenant_id', 'idempotency_key', name='uq_tenant_idempotency'),
    )