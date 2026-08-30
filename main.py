from fastapi import FastAPI, Depends, Header, HTTPException, Request, Body
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
import os
import json
from sqlalchemy import func
from database import get_db, engine
from razorpay_provider import RazorpayProvider
import models, schemas

models.Base.metadata.create_all(bind=engine)

payment_service = RazorpayProvider()
app = FastAPI(title="FlyRank Billing Engine")

# Pinned config for plan limits (Required by Capstone)
PLAN_LIMITS = {
    "Free": {"api_calls": 1000, "ai_tokens": 100000},
    "Pro": {"api_calls": 10000, "ai_tokens": 5000000}
}
# Pinned config for AI token pricing (in micro-cents per token)
# 10,000 micro-cents = 1 cent
PRICING_MICRO_CENTS = {
    "input_token": 10,         
    "cached_input_token": 5,   # Rule: Cached inputs are cheaper
    "output_token": 30         # Rule: Output is more expensive
    # Rule: Reasoning tokens count as output, so we'll use the output_token rate for them
}

@app.get("/health")
def health_check():
    return {"status": "ok"}

@app.post("/v1/generate")
def generate_content(
    req: schemas.GenerateRequest,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    x_tenant_id: str = Header(..., alias="x-tenant-id"),
    db: Session = Depends(get_db)
):
    # 1. Fetch or Create Tenant (Auto-create for testing purposes)
    tenant = db.query(models.Tenant).filter(models.Tenant.id == x_tenant_id).first()
    if not tenant:
        tenant = models.Tenant(id=x_tenant_id, plan_tier="Free")
        db.add(tenant)
        db.commit()

    # 2. Check Quotas
    limits = PLAN_LIMITS.get(tenant.plan_tier, PLAN_LIMITS["Free"])
    
    # Count rows = Number of API calls
    api_calls_used = db.query(models.UsageEvent).filter(models.UsageEvent.tenant_id == x_tenant_id).count()
    
    # If API limit is hit, block it! (Boundary Honesty)
    if api_calls_used >= limits["api_calls"]:
        raise HTTPException(status_code=429, detail="API call quota exceeded. Please upgrade to Pro.")

    # 3. Simulate AI Execution
    # In a real app, you'd call OpenAI/Anthropic here. We are just simulating the token usage.
    simulated_input = len(req.prompt)
    simulated_cached = 10 if simulated_input > 20 else 0
    simulated_output = 50
    simulated_reasoning = 10

    # 4. Record Usage (The Idempotency Guard!)
    usage = models.UsageEvent(
        tenant_id=x_tenant_id,
        idempotency_key=idempotency_key,
        input_tokens=simulated_input,
        cached_input_tokens=simulated_cached,
        output_tokens=simulated_output,
        reasoning_tokens=simulated_reasoning
    )
    
    db.add(usage)
    
    try:
        db.commit()
    except IntegrityError:
        # MAGIC HAPPENS HERE: The database rejected the insert because the idempotency_key already exists!
        db.rollback()
        return {
            "status": "ok", 
            "message": "Duplicate request detected. Returning cached response safely without double-charging.",
            "data": "This is a mock AI response."
        }

    return {
        "status": "ok",
        "message": "Generated successfully",
        "data": "This is a mock AI response."
    }

@app.get("/v1/usage")
def get_usage(x_tenant_id: str = Header(..., alias="x-tenant-id"), db: Session = Depends(get_db)):
    # 1. Get the tenant
    tenant = db.query(models.Tenant).filter(models.Tenant.id == x_tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
        
    limits = PLAN_LIMITS.get(tenant.plan_tier, PLAN_LIMITS["Free"])

    # 2. Fetch all usage events for this tenant
    events = db.query(models.UsageEvent).filter(models.UsageEvent.tenant_id == x_tenant_id).all()

    # 3. Sum up the usage safely
    api_calls = len(events)
    total_input = sum(e.input_tokens for e in events)
    total_cached = sum(e.cached_input_tokens for e in events)
    total_output = sum(e.output_tokens for e in events)
    total_reasoning = sum(e.reasoning_tokens for e in events)

    # 4. Calculate the cost in micro-cents
    cost_input = total_input * PRICING_MICRO_CENTS["input_token"]
    cost_cached = total_cached * PRICING_MICRO_CENTS["cached_input_token"]
    
    # Rule: reasoning tokens count as output tokens
    cost_output = (total_output + total_reasoning) * PRICING_MICRO_CENTS["output_token"]

    total_micro_cents = cost_input + cost_cached + cost_output
    
    # Convert to cents using integer division (// drops the remainder to avoid floats)
    total_cents = total_micro_cents // 10000

    return {
        "tenant_id": tenant.id,
        "plan": tenant.plan_tier,
        "usage": {
            "api_calls": api_calls,
            "ai_tokens": {
                "input": total_input,
                "cached_input": total_cached,
                "output": total_output,
                "reasoning": total_reasoning
            }
        },
        "limits": limits,
        "billing": {
            "total_cost_cents": total_cents,
            "total_cost_micro_cents": total_micro_cents
        }
    }

@app.post("/v1/checkout")
def create_checkout(
    req: schemas.CheckoutRequest,
    x_tenant_id: str = Header(..., alias="x-tenant-id"),
    db: Session = Depends(get_db)
):
    # 1. Verify tenant exists
    tenant = db.query(models.Tenant).filter(models.Tenant.id == x_tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
        
    # 2. Generate the checkout link using our provider-agnostic service
    checkout_url = payment_service.generate_checkout_link(tenant_id=tenant.id, plan_name=req.plan_name)
    
    return {
        "status": "ok",
        "message": f"Checkout session created for {req.plan_name}",
        "checkout_url": checkout_url
    }

@app.post("/v1/webhooks/payment")
async def payment_webhook(
    request: Request, 
    payload: dict = Body(...), # This forces Swagger to send the JSON!
    db: Session = Depends(get_db)
):
    # 1. Get raw body for signature verification
    raw_body = await request.body()
    signature = request.headers.get("x-razorpay-signature", "")
    secret = os.getenv("RAZORPAY_WEBHOOK_SECRET", "placeholder_webhook_secret")

    # 2. Verify Cryptographic Signature
    is_valid = payment_service.verify_webhook(raw_body.decode(), signature, secret)
    if not is_valid:
        raise HTTPException(status_code=400, detail="Invalid webhook signature")

    # 3. Parse the JSON (FastAPI already did this for us in the 'payload' variable!)
    event_id = payload.get("id", "mock_event_123")
    event_type = payload.get("event", "payment_link.paid")

    # 4. Idempotency Check! Have we seen this event before?
    existing_event = db.query(models.WebhookEvent).filter(models.WebhookEvent.provider_event_id == event_id).first()
    if existing_event:
        return {"status": "ignored", "reason": "duplicate_event"}

    # 5. Process the Payment Success
    if event_type == "payment_link.paid":
        payment_link = payload.get("payload", {}).get("payment_link", {}).get("entity", {})
        
        # Get the raw reference (e.g., "tenant_123---1701234567")
        raw_reference = payment_link.get("reference_id", "")
        
        # Split it by "---" and take the first part ("tenant_123")
        tenant_id = raw_reference.split("---")[0] if raw_reference else None

        if tenant_id:
            tenant = db.query(models.Tenant).filter(models.Tenant.id == tenant_id).first()
            if tenant:
                # UPGRADE THE USER!
                tenant.plan_tier = "Pro"
                db.add(tenant)

    # 6. Record the event so we never process it again
    new_event = models.WebhookEvent(provider_event_id=event_id, event_type=event_type)
    db.add(new_event)
    
    db.commit()
    return {"status": "success"}