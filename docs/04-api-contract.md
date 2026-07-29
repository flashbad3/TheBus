# TheBus — API Contract (`/api/v1`)

Client-agnostic: Android and Web use the same API.

**Local base:** `http://127.0.0.1:8000`  
**Web UI (“login” page):** http://127.0.0.1:5173 — no password; demo user is auto-provisioned.  
**Swagger:** http://127.0.0.1:8000/docs  

Full beginner walkthrough: [LEARNING-GUIDE.md](LEARNING-GUIDE.md) §11.

## Auth

`Authorization: Bearer <jwt>` — web login stores this in `localStorage`.  
`POST /api/v1/auth/login` with username/password from the `users` table (seeded via `config/demo_users.csv`).  
`GET /api/v1/auth/me` returns the profile. Bearer JWT required for journeys/tickets.

## User → payment → ticket mapping

```text
users.id
  → journeys.user_id
      → payments.user_id + payments.journey_id
      → tickets.journey_id
  → GET /tickets?scope=current|past  (JOIN tickets → journeys WHERE user_id = me)
```

## Processing layers

```text
routers/*.py  →  services/*.py  →  repositories/*.py  →  Postgres (Neon)
```

| Layer | Path |
|-------|------|
| Entry + CORS + health | `backend/app/main.py` |
| Settings | `backend/app/core/settings.py` |
| Routers | `backend/app/routers/` |
| Services | `backend/app/services/` |
| Schemas | `backend/app/schemas/` |

## Endpoint → Python owner

| Method | Path | Router | Service / processing |
|--------|------|--------|----------------------|
| GET | `/health` | `main.py` | inline |
| POST | `/api/v1/auth/token` | `routers/auth.py` | `repositories/users.py` + `core/security.create_access_token` |
| GET | `/api/v1/buses` | `routers/buses.py` | `services/transit.TransitService.list_buses` |
| GET | `/api/v1/buses/{bus_code}/stops` | `routers/buses.py` | `TransitService.bus_stops` |
| GET | `/api/v1/buses/{bus_code}/context` | `routers/buses.py` | `TransitService.bus_context` |
| POST | `/api/v1/journeys/plan` | `routers/journeys.py` | `services/planner.PlannerService.plan` |
| POST | `/api/v1/journeys` | `routers/journeys.py` | `services/journey.JourneyService` + `razorpay_client.RazorpayClient` |
| GET | `/api/v1/journeys/{journey_id}` | `routers/journeys.py` | `JourneyService.get_status` |
| POST | `/api/v1/payments/confirm` | `routers/payments.py` | `PaymentService.confirm` |
| POST | `/api/v1/payments/webhook` | `routers/payments.py` | `PaymentService.handle_webhook` |
| GET | `/api/v1/tickets?scope=` | `routers/tickets.py` | `TicketService.list_tickets` |
| GET | `/api/v1/tickets/{ticket_id}` | `routers/tickets.py` | `TicketService.get_ticket` |
| POST | `/api/v1/admin/config/import` | `routers/admin.py` | `services/config_import.ConfigImportService.import_dir` |

CSV CLI (same import service): `scripts/import_transit.py`.

---

## Request / response detail

### `GET /health`

**Response:** `{ "status": "ok" }`

### `POST /api/v1/auth/token`

**Body:** `{ "phone": "demo" }`  
**Response:** `{ "access_token", "token_type": "bearer", "user_id" }`

### `GET /api/v1/buses`

**Params:** none  
**Response:**

```json
{
  "buses": [
    { "bus_code": "DEMO001", "route": { "code": "335E", "name": "Majestic - Electronic City" } }
  ]
}
```

Schema: `schemas/transit.py` → `BusListResponse`.

### `GET /api/v1/buses/{bus_code}/stops`

**Path:** `bus_code`  
**Response:** `{ "bus_code", "route", "stops": [ StopBrief ], "config_version" }`  
Schema: `BusStopsResponse`.

### `GET /api/v1/buses/{bus_code}/context`

**Query:** `boarding_stop_id` (UUID, preferred) · or `lat` & `lng`  
**Response:** `{ "bus_code", "route", "boarding_stop", "destinations": [ { "stop", "amount_paise", "amount_display" } ], "route_stops", "config_version", "distance_to_boarding_m?" }`  
Schema: `BusContextResponse`.

### `POST /api/v1/journeys/plan`

**Body:** `{ "origin": { "lat", "lng" }, "destination": { "lat", "lng" }, "departure_time?": string }`  
**Response:** `{ "planner_engine", "legs", "total_amount_paise", "amount_display", "payable" }`  
Schema: `schemas/planner.py`.

### `POST /api/v1/journeys`

**Body (single-leg / NFC):**

```json
{
  "source": "nfc",
  "bus_code": "DEMO001",
  "from_stop_id": "<uuid>",
  "to_stop_id": "<uuid>"
}
```

**Body (plan):** `{ "source": "plan", "legs": [...], "total_amount_paise": 2500 }`  
**Response:** `{ "journey_id", "order_id", "amount_paise", "razorpay_key_id", "status", "payment_mode": "mock"|"razorpay" }`  
Schema: `CreateJourneyResponse` in `schemas/journey.py`.

### `GET /api/v1/journeys/{journey_id}`

**Response:** `{ "journey_id", "status", "amount_paise", "order_id?", "payment_status?", "ticket_id?", "ticket?" }`  
Schema: `JourneyStatusResponse`.

### `POST /api/v1/payments/confirm`

**Body:** `{ "journey_id", "razorpay_order_id", "razorpay_payment_id", "razorpay_signature" }`  
**Response:** `TicketOut` (`schemas/ticket.py`) — includes `qr_payload`, `legs[]`  
**Header:** `X-TheBus-Confirm-Ms`

### `POST /api/v1/payments/webhook`

**Header:** `X-Razorpay-Signature`  
**Body:** raw Razorpay event JSON  
**Response:** `{ "status": "issued"|"ok"|… }`

### `GET /api/v1/tickets?scope=current|past`

**Query:** `scope` required  
- `current` — only the user's **most recently purchased** ticket (0 or 1 item)  
- `past` — **all** tickets purchased by that user  

**Response:** `TicketOut[]` with `booked_at` (purchase timestamp), `valid_until`, `qr_payload`, `legs[]`

### `GET /api/v1/tickets/{ticket_id}`

**Response:** one `TicketOut`

### `POST /api/v1/admin/config/import`

**Header:** `X-Admin-Key`  
**Body:** `{ "directory": "config/bengaluru" }`  
**Response:** `{ "config_version", "row_counts": { … } }`

---

## Errors

| Code | Meaning |
|------|---------|
| 404 | Unknown bus / ticket / journey |
| 409 | Fare missing / not payable |
| 400 | Bad signature / validation / CORS preflight reject |
| 401 | Bad admin key / invalid JWT |
| 503 | Planner upstream failure |

## Phase notes

- Phase 1: bus list → stops → context → journey → confirm → tickets  
- Phase 2 additive: `POST /journeys/plan` + `POST /journeys` with `source=plan`  
- Payment confirm path unchanged; one ticket per journey (`legs[]` grows)

Details: [03-lld-phase1.md](03-lld-phase1.md), [03-lld-phase2.md](03-lld-phase2.md), [LEARNING-GUIDE.md](LEARNING-GUIDE.md).
