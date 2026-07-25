# TheBus — Security & Payments

## Rules

1. Never store card/UPI credentials (Razorpay PCI scope).  
2. Server creates Order; client only receives `order_id` + public key id.  
3. Charge amount always from DB (`journey.total_amount_paise`), never from client.  
4. Primary issue path: `POST /payments/confirm` with HMAC verification (local, fast).  
5. Webhook is idempotent backup.  
6. Secrets only in server env; never in APK or public JS (use restricted browser keys for Maps).  

## Sub-2s ticket

After Razorpay success callback → confirm → one DB transaction (payment PAID + ticket ISSUED) → return ticket JSON.  
No waiting on webhook for UI. Prefetch order on Confirm screen.

## Multi-leg (Phase 2)

One order = sum of BUS leg fares. WALK = 0. One ticket for the journey.

## QR

Signed payload over `ticket_id` + `journey_id` + expiry. Conductor can verify later without payment APIs.
