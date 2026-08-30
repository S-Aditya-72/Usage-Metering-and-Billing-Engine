Design Document: Usage Metering & Billing Engine
Context: Built for Indian region constraints using Razorpay Test Mode behind a provider-agnostic interface.
Stack: Node.js (Express) or Python (FastAPI), PostgreSQL (Docker), Razorpay Sandbox.
1. Problem Statement
SaaS platforms require a fault-tolerant system to answer: How much has a customer used? What is their cost? Can they make this request? This service implements exactly-once metering, enforces subscription tier boundaries (Free vs. Pro) with honest HTTP status codes, calculates complex AI token pricing (including cached and reasoning tokens), and securely manages subscription state via payment provider webhooks.
2. Explicit Non-Goal
No proration, invoicing, or overage billing. If a user exceeds their tier limits, they are hard-blocked (429 or 402). We will not compute mid-cycle plan upgrades or generate PDF invoices. Payment truth lives entirely at the payment provider; our database merely mirrors subscription state via webhooks.
3. Data Model (PostgreSQL)
We will isolate tenants and strictly enforce idempotency at the database level.
tenants: id, name, current_plan_id, provider_customer_id, subscription_status (active, past_due, canceled).
plans: id, name, api_call_limit, ai_token_limit. (Pinned config in DB).
usage_events: id, tenant_id, type (api_call, ai_token), quantity, metadata (JSON for token breakdown), idempotency_key (String).
Constraint: UNIQUE(tenant_id, idempotency_key) to enforce exactly-once metering.
webhook_events: provider_event_id (String, PK), type, processed_at.
Constraint: Used to deduplicate incoming webhooks from Razorpay.
4. API Surface
Billable Path:
POST /v1/generate (Dummy Billable Endpoint)
Headers: Idempotency-Key, x-tenant-id.
Behavior: Checks quota -> records usage -> returns mock AI response.
Errors: 429 Too Many Requests (Quota exceeded), 402 Payment Required (Plan inactive/unpaid).
Read / Calculation Path:
GET /v1/usage
Headers: x-tenant-id.
Returns: { used: {...}, limits: {...}, total_cost_cents: 1540 }
Payment & Webhook Path:
POST /v1/checkout -> Initializes Razorpay subscription and returns the checkout session ID.
POST /v1/webhooks/payment -> Receives Razorpay events (e.g., subscription.charged, subscription.halted).
5. Layer Sketch & Architecture
To satisfy the provider-agnostic requirement, the architecture is strictly separated into four layers. Core logic will never import the Razorpay SDK directly.
HTTP / Boundary Layer (Controllers): Routes requests, validates JSON schema (Zod/Pydantic), and returns exact status codes.
Service Layer (Business Logic):
MeteringService: Handles Idempotency-Key deduplication.
QuotaService: Compares current month's usage vs. plans limits.
BillingService: Calculates AI costs (e.g., Cost = (fresh_input * rate) + (cached_input * rate) + ((output + reasoning) * rate)).
SubscriptionService: Updates tenant plans based on webhook events.
Payment Provider Abstraction Layer: An interface IPaymentProvider implemented by RazorpayProvider.
Data Layer (Repository/DB): Handles PostgreSQL transactions and catches UniqueViolation errors for idempotency.
6. Deep Dive: Provider-Agnostic Payment Integration
Because you are abstracting Razorpay, you will define an interface/abstract class that your SubscriptionService and WebhookController rely on.
The Interface (IPaymentProvider):
code
TypeScript
interface IPaymentProvider {
  // Creates a customer in the payment gateway
  createCustomer(tenantId: string, email: string): Promise<string>;
  
  // Generates a checkout link/session for a specific plan
  createSubscriptionCheckout(customerId: string, planId: string): Promise<string>;
  
  // Cryptographically verifies the webhook came from the provider
  verifyWebhookSignature(payload: string, signature: string, secret: string): boolean;
  
  // Normalizes provider-specific events into a standard internal format
  parseWebhookEvent(payload: string): StandardizedEvent; 
}
The Implementation (RazorpayProvider):
This is the only file in your codebase that imports razorpay. It implements the interface above. For example, parseWebhookEvent will take a Razorpay subscription.activated event and map it to a standard internal SUBSCRIPTION_ACTIVE event so your SubscriptionService doesn't need to know Razorpay's specific event naming conventions.
7. Deep Dive: Idempotency Strategy (The Hard Part)
You need two distinct idempotency guards in this system:
For API Metering (POST /v1/generate):
Client sends Idempotency-Key: req_123.
DB attempts to INSERT INTO usage_events (..., idempotency_key = 'req_123').
If a unique constraint violation occurs, the service catches the error, fetches the original response, and returns 200 OK without recording a second charge.
For Webhooks (POST /v1/webhooks/payment):
Razorpay (like Stripe) guarantees at-least-once delivery, meaning you will sometimes receive the same webhook twice.
Extract the Razorpay x-razorpay-event-id.
Attempt to INSERT INTO webhook_events (provider_event_id).
If it fails (already exists), immediately return 200 OK to Razorpay. Do not update the tenant's plan a second time.