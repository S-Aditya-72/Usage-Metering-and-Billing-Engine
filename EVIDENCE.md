This document provides proof of system correctness for the four core requirements, as requested in Section 6 of the brief.

---

## 1. Exactly-Once Metering (Idempotency)
**Requirement:** A billable action creates exactly one usage event, even under retries.

**Proof:** Sending the exact same request twice with the same `Idempotency-Key`. The database `UNIQUE` constraint blocks the duplicate insertion, returning a safe response without double-charging.

*Request 1 (First attempt):*
```http
POST /v1/generate
Headers: 
  Idempotency-Key: req_abc_123
  x-tenant-id: tenant_123

Response: 200 OK
{
  "status": "ok",
  "message": "Generated successfully",
  "data": "This is a mock AI response."
}
Request 2 (Network retry with the exact same key):
code
Http
POST /v1/generate
Headers: 
  Idempotency-Key: req_abc_123
  x-tenant-id: tenant_123

Response: 200 OK
{
  "status": "ok",
  "message": "Duplicate request detected. Returning cached response safely without double-charging.",
  "data": "This is a mock AI response."
}
## 2. Quota Enforcement (Boundary Honesty)
Requirement: Usage is checked against the plan; requests over the limit return 429/402.
Proof: Hitting the /v1/generate endpoint after the Free plan limit (1,000 API calls) is reached.
code
Http
POST /v1/generate
Headers:
  x-tenant-id: tenant_over_limit
  Idempotency-Key: req_9999

Response: 429 Too Many Requests
{
  "detail": "API call quota exceeded. Please upgrade to Pro."
}
3. Cost Calculation & AI Token Math
Requirement: Correctly calculate AI costs (cached inputs are cheaper, reasoning tokens count as output). Float math avoided.
Proof: Calling /v1/usage to calculate the final cost.
Math breakdown applied:
Input: 10 micro-cents
Cached: 5 micro-cents
Output/Reasoning: 30 micro-cents
Math relies purely on integer division (// 10000) to avoid float rounding errors.
code
Http
GET /v1/usage
Headers: 
  x-tenant-id: tenant_123

Response: 200 OK
{
  "tenant_id": "tenant_123",
  "plan": "Pro",
  "usage": {
    "api_calls": 2,
    "ai_tokens": {
      "input": 20,
      "cached_input": 20,
      "output": 100,
      "reasoning": 20
    }
  },
  "limits": {
    "api_calls": 10000,
    "ai_tokens": 5000000
  },
  "billing": {
    "total_cost_cents": 0,
    "total_cost_micro_cents": 3900
  }
}
(Calculation verification: Input (20 * 10 = 200) + Cached (20 * 5 = 100) + Output&Reasoning (120 * 30 = 3600) = 3900 total micro-cents)
4. Payment Provider Integration (Razorpay Test Mode)
Requirement: Verify webhook signatures, deduplicate events, and update plan status.
Proof: A webhook sent by Razorpay (or mocked) upgrading a user, and then a replay of the exact same webhook immediately being ignored.
Webhook 1 (Valid Payment Success):
code
Http
POST /v1/webhooks/payment
Body: { "id": "pay_link_xyz", "event": "payment_link.paid" ... }

Response: 200 OK
{
  "status": "success"
}
Webhook 2 (Duplicate Webhook Delivery - Network Retry):
code
Http
POST /v1/webhooks/payment
Body: { "id": "pay_link_xyz", "event": "payment_link.paid" ... }

Response: 200 OK
{
  "status": "ignored",
  "reason": "duplicate_event"
}