# TheBus — Low Level Design: Phase 1

**Duration:** 5–7 calendar days (+ agile testing during development)  
**Goal:** Rider on a bus books a digital ticket via NFC or bus code, pays, gets one QR ticket in under 2 seconds. Current / Past tickets work.

Phase 1 ships a **Journey-ready** schema so Phase 2 adds legs without rewriting payment or ticket models.

---

## 1. Scope

| In | Out (Phase 2+) |
|----|----------------|
| NFC / manual bus code | Google multi-leg planner |
| One BUS leg per journey | WALK legs, cumulative multi-bus ticket UI expansion |
| Android app | Website PWA |
| Stop list UI (no heavy map) | Google Maps planning UI |
| Razorpay Test + confirm API | Live KYC only when ready |
| CSV import for config | Full admin UI |

---

## 2. Modules

### 2.1 Backend (`backend/`)

| Package | Responsibility |
|---------|----------------|
| `app.models` | SQLAlchemy entities |
| `app.repositories` | DB access only (swap Neon later) |
| `app.services.transit` | Bus context, nearest stop, fare lookup |
| `app.services.journey` | Create journey + 1 leg |
| `app.services.payment` | Razorpay order + confirm + webhook idempotent |
| `app.services.ticket` | Issue one ticket per journey |
| `app.services.config_import` | CSV validate + upsert |
| `app.routers` | `/api/v1/*` |
| `app.core` | settings, security, JWT |

### 2.2 Android (`android/`)

| Module | Responsibility |
|--------|----------------|
| `app` | Nav, theme, DI |
| `core-nfc` | NDEF + deep link `bus_code` |
| `core-location` | Fused location → nearest stop |
| `core-network` | Retrofit → `/api/v1` |
| `core-payments` | Razorpay SDK (order from server) |
| `feature-booking` | Home → stops → confirm → pay |
| `feature-ticket` | Ticket screen + Current / Past |

---

## 3. Database schema (Phase 1 implement; Phase 2 columns reserved)

Money always **integer paise**. Never float.

### 3.1 Tables to create in Phase 1

#### `users`
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| phone | VARCHAR unique | Prototype may stub auth |
| created_at | TIMESTAMPTZ | |

#### `stops`
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| code | VARCHAR unique | e.g. `MAJESTIC` |
| name | VARCHAR | |
| lat | DOUBLE | **Required for P2 matching** |
| lng | DOUBLE | |

#### `routes`
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| code | VARCHAR unique | e.g. `335E` |
| name | VARCHAR | |
| active | BOOLEAN | |
| config_version | INT | Bumped on import |

#### `route_stops`
| Column | Type | Notes |
|--------|------|-------|
| route_id | FK | |
| stop_id | FK | |
| sequence | INT | Order along route |
| PK | (route_id, stop_id) | |

#### `buses`
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| bus_code | VARCHAR unique | NFC payload |
| route_id | FK | |
| active | BOOLEAN | |

#### `fares`
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| route_id | FK | |
| from_stop_id | FK | |
| to_stop_id | FK | |
| amount_paise | INT | Exact charge |
| UNIQUE | (route_id, from_stop_id, to_stop_id) | |

#### `journeys`
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| user_id | FK | |
| origin_stop_id | FK | |
| destination_stop_id | FK | |
| total_amount_paise | INT | P1 = single leg fare |
| status | ENUM | DRAFT, PENDING_PAYMENT, PAID, CANCELLED |
| created_at | TIMESTAMPTZ | |

#### `journey_legs`
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| journey_id | FK | |
| sequence | INT | P1 always `1` |
| leg_type | VARCHAR | P1 always `BUS`; allow `WALK` in schema |
| route_id | FK nullable | Null if WALK |
| bus_id | FK nullable | Set when known |
| from_stop_id | FK | |
| to_stop_id | FK | |
| amount_paise | INT | 0 if WALK |
| walk_meters | INT nullable | P2 |
| walk_seconds | INT nullable | P2 |
| polyline | TEXT nullable | P2 |
| instructions | TEXT | |

#### `payments`
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| journey_id | FK unique | One payment per journey |
| razorpay_order_id | VARCHAR | |
| razorpay_payment_id | VARCHAR nullable | |
| amount_paise | INT | |
| status | ENUM | CREATED, PAID, FAILED |
| signature_ok | BOOLEAN | |

#### `tickets`
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| journey_id | FK unique | **One ticket per journey** |
| ticket_number | VARCHAR unique | Human readable |
| total_amount_paise | INT | |
| qr_payload | TEXT | Signed token |
| status | ENUM | ISSUED, USED, EXPIRED |
| booked_at | TIMESTAMPTZ | |
| valid_until | TIMESTAMPTZ | Current vs Past |

#### `config_imports`
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| source | VARCHAR | filename / zip |
| config_version | INT | |
| imported_at | TIMESTAMPTZ | |
| row_counts | JSONB | |

### 3.2 Indexes (Phase 1)

- `buses(bus_code)` unique  
- `fares(route_id, from_stop_id, to_stop_id)` unique  
- `payments(razorpay_order_id)`  
- `tickets(user via journey)`, `tickets(status, valid_until)` for Current/Past  

### 3.3 Repository rule

All SQL only inside `repositories/*`. Services never use engine directly. Enables Neon → other Postgres later.

---

## 4. API contract (Phase 1)

Base: `/api/v1`  
Auth: Bearer JWT (stub OK for prototype: device/phone claim).

### 4.1 Bus context

`GET /buses/{bus_code}/context?lat=&lng=`

**Response:**
```json
{
  "bus_code": "KA01AB1234",
  "route": { "code": "335E", "name": "Majestic - Electronic City" },
  "boarding_stop": { "id": "...", "code": "SILK", "name": "Silk Board", "sequence": 5 },
  "destinations": [
    {
      "stop": { "id": "...", "code": "ECITY", "name": "Electronic City", "sequence": 12 },
      "amount_paise": 2000,
      "amount_display": "₹20"
    }
  ],
  "config_version": 3
}
```

Rules: only stops with `sequence > boarding.sequence` and a fare row. No Pay without fare.

### 4.2 Create journey (single leg)

`POST /journeys`

```json
{
  "bus_code": "KA01AB1234",
  "from_stop_id": "...",
  "to_stop_id": "..."
}
```

Creates `journey` + one `journey_leg` (BUS) + Razorpay order. Status `PENDING_PAYMENT`.

**Response:** journey_id, order_id, amount_paise, razorpay_key_id (public).

### 4.3 Payment confirm (sub-2s path)

`POST /payments/confirm`

```json
{
  "journey_id": "...",
  "razorpay_order_id": "...",
  "razorpay_payment_id": "...",
  "razorpay_signature": "..."
}
```

Server: HMAC verify locally → mark payment PAID → issue **one ticket** → return ticket JSON with `legs[]` (length 1).

Idempotent on `razorpay_payment_id`.

### 4.4 Webhook (backup)

`POST /payments/webhook` — Razorpay signature header; same issue function; no-op if ticket exists.

### 4.5 Tickets

- `GET /tickets?scope=current`  
- `GET /tickets?scope=past`  
- `GET /tickets/{id}` — includes `legs[]`

**Current:** status ISSUED and `valid_until > now`  
**Past:** USED, EXPIRED, or past valid_until  

### 4.6 Admin config (minimal)

`POST /admin/config/import` (API key) or CLI only in first days.

---

## 5. NFC design

Tag NDEF:

1. URI: `https://thebus.app/b/{bus_code}` (or custom scheme)  
2. Android Application Record (AAR) for package  

Manifest: `NDEF_DISCOVERED` filter. Payload = **bus_code only**. Route/fares from API.

---

## 6. Location → boarding stop

1. Read GPS  
2. Among route stops, pick nearest within R meters (default 200)  
3. Fallback: user picks boarding stop manually  

---

## 7. Payment LLD (Phase 1)

```
Confirm fare → POST /journeys (order created)
→ Razorpay SDK checkout
→ success → POST /payments/confirm
→ HMAC + single DB txn (payment + ticket)
→ Ticket screen (< 2s)
```

Security:

- Key secret only on server  
- Never trust client amount; re-read journey.total_amount_paise  
- QR = HMAC/JWT of ticket_id + journey_id + exp  

Prefetch: create order while user is on Confirm screen so checkout opens instantly.

---

## 8. Android UI (Phase 1)

Bottom nav: **Home | My Tickets | Account**

| Screen | Behavior |
|--------|----------|
| Home | Tap NFC / Enter bus code |
| Bus stops | List destinations + fare; tap one |
| Confirm | From → To, ₹, Pay |
| Issuing | Spinner ≤ 2s |
| Ticket | QR, time, from, to, amount; legs list (1 item) |
| My Tickets | Tabs Current / Past |

No map on booking path (speed).

---

## 9. Config import (Phase 1)

Folder `config/bengaluru/`:

- `stops.csv` — code,name,lat,lng  
- `routes.csv` — code,name  
- `route_stops.csv` — route_code,stop_code,sequence  
- `buses.csv` — bus_code,route_code,active  
- `fares.csv` — route_code,from_stop_code,to_stop_code,amount_rupees  

CLI: `python -m scripts.import_transit --dir config/bengaluru`  
Validate all-or-nothing; bump `config_version`.

---

## 10. Coding standards (Phase 1)

- Python: type hints, Ruff, Alembic migrations only  
- Kotlin: feature modules, no secrets in APK  
- OpenAPI generated from FastAPI = Android contract  
- Every response that will grow in P2 already returns `legs[]`  

---

## 11. Phase 1 exit criteria

- [ ] Seed CSVs import successfully  
- [ ] NFC or code → destinations with fares  
- [ ] Test Razorpay → ticket in < 2s on warm API  
- [ ] Current / Past lists work  
- [ ] Schema has journey_legs.leg_type and walk columns (nullable)  
- [ ] API is client-agnostic (web can call later)  

---

## 12. Explicit handoff to Phase 2

Do **not** change these contracts in a breaking way:

- One ticket per journey  
- Payment on journey_id  
- `legs[]` on ticket payload  
- Stops have lat/lng  
- Fares keyed by route + from + to  
