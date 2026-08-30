# FlyRank Capstone: Usage Metering & Billing Engine

A fault-tolerant backend service that handles SaaS usage metering, AI token cost calculation, quota enforcement, and payment provider integrations (Razorpay). 

Built for the **FlyRank Internship - Backend Track**.

## Architecture Overview
The system is built with a 4-layer architecture, strictly separating the HTTP boundary, business logic, payment provider abstraction, and the database layer.

```text
Client -> POST /v1/generate (Idempotency Key) -> db.usage_events
Client -> GET /v1/usage -> Rollup Calculation
Razorpay -> POST /v1/webhooks/payment -> Signature Verify -> Deduplicate -> Plan Upgrade
Features
Exactly-Once Metering: Database-level unique constraints (tenant_id, idempotency_key) prevent duplicate charges.
Boundary Honesty: Accurately returns 429 Too Many Requests when limits are hit.
Provider-Agnostic Payments: The core business logic depends on an IPaymentProvider interface, currently implemented via Razorpay Test Mode.
Safe Webhook Handling: Cryptographic signature verification and event deduplication prevent replay attacks and duplicate upgrades.

Setup & Run (Local)

Start the database:
code
Bash
docker-compose up -d
Install dependencies:
code

Bash

python -m venv venv
source venv/bin/activate  # (On Windows use: venv\Scripts\activate)
pip install -r requirements.txt

Seed the database:

code
Bash
python seed.py
Run the server:
code
Bash
uvicorn main:app --reload

Limitations

Mid-cycle plan prorations and automated PDF invoicing are excluded from this core build.
The AI endpoint (/v1/generate) uses simulated token counts rather than a live LLM API for predictable cost testing.