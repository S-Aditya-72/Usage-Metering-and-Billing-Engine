from fastapi import FastAPI, Depends, Header, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from sqlalchemy import func
from database import get_db, engine
import models, schemas

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="FlyRank Billing Engine")

# Pinned config for plan limits (Required by Capstone)
PLAN_LIMITS = {
    "Free": {"api_calls": 1000, "ai_tokens": 100000},
    "Pro": {"api_calls": 10000, "ai_tokens": 5000000}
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