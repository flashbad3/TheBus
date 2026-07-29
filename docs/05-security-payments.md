# TheBus — Security & Payments

## Rules

1. Never store card/UPI credentials (Razorpay PCI scope).  
2. Server creates Order; client only receives `order_id` + public `razorpay_key_id`.  
3. Charge amount always from DB (`journey.total_amount_paise`), never from client.  
4. Primary issue path: `POST /payments/confirm` with signature verification (mock HMAC or Razorpay).  
5. Webhook `POST /payments/webhook` (`payment.captured`) is idempotent backup — issues ticket if confirm never ran.  
6. Secrets only in server `.env`; never in APK or public JS.  
7. Poll `GET /journeys/{id}` after pay QR if UI needs to wait for webhook.

## Mock vs real

| `RAZORPAY_KEY_SECRET` | `payment_mode` | Client |
|------------------------|----------------|--------|
| `replace_me` / empty | `mock` | Local HMAC confirm |
| Test/Live secret | `razorpay` | Checkout (UPI QR / card) → confirm |

## Sub-2s ticket

After Checkout success → confirm → one DB transaction (payment PAID + ticket ISSUED) → return ticket JSON with **ticket QR** payload.  
Do not wait on webhook for the happy path; webhook covers dropped confirms.

## Multi-leg (Phase 2)

One order = sum of BUS leg fares. WALK = 0. One ticket for the journey.

## QR types

| QR | When | Purpose |
|----|------|---------|
| Payment (Checkout UPI QR) | After `POST /journeys` with real keys | Customer pays |
| Ticket QR | After confirm/webhook | Conductor validates ride |

Ticket QR is a signed payload: `ticket_id|journey_id|expiry|hmac`.

## Live activation (summary)

KYC on Razorpay → Live keys in `.env` → public HTTPS webhook → bank settlement. Full steps: [LEARNING-GUIDE.md](LEARNING-GUIDE.md) §12.
