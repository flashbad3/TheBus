# TheBus — API Contract (`/api/v1`)

Client-agnostic: Android (P1) and Web (P2) use the same API.

## Auth

`Authorization: Bearer <jwt>`  
Prototype may use a stub token issuing endpoint.

## Phase 1

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/buses/{bus_code}/context?lat=&lng=` | Boarding + destinations + fares |
| POST | `/journeys` | Create 1-leg journey + Razorpay order |
| POST | `/payments/confirm` | Signature verify + issue ticket (<2s) |
| POST | `/payments/webhook` | Razorpay backup |
| GET | `/tickets?scope=current\|past` | Lists |
| GET | `/tickets/{id}` | Detail + `legs[]` |
| POST | `/admin/config/import` | Optional CSV zip (API key) |

## Phase 2 (additive)

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/journeys/plan` | Google TRANSIT → legs + cumulative total |
| POST | `/journeys` | Extended body `source=plan` + multi-leg snapshot |

Payment confirm **unchanged**. Ticket always one per journey; `legs[]` grows.

## Errors

| Code | Meaning |
|------|---------|
| 404 | Unknown bus / ticket |
| 409 | Fare missing / not payable |
| 400 | Bad signature / validation |
| 503 | Planner upstream failure |

Details: [03-lld-phase1.md](03-lld-phase1.md), [03-lld-phase2.md](03-lld-phase2.md).
