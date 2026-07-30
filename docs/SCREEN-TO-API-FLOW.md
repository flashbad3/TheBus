# TheBus — Screen → API → Python flow

**Where to read Python file explanations:** [LEARNING-GUIDE.md](LEARNING-GUIDE.md) **§3.10** (every `.py`) and **§3.11** (this flow, also embedded there).

This page is the **start screen → end screen** map: which UI fires which API and which Python modules run.

## URLs

| Screen | URL |
|--------|-----|
| Login (start) | http://127.0.0.1:5173/login |
| Home (book) | http://127.0.0.1:5173/ |
| Ticket QR | http://127.0.0.1:5173/ticket |
| My Tickets | http://127.0.0.1:5173/tickets |
| Profile | http://127.0.0.1:5173/profile |
| Plan (optional) | http://127.0.0.1:5173/plan |

Credentials are rows in Neon `users`, seeded from `config/demo_users.csv` (`scripts/seed_users.py` / Alembic `0003`).

---

## Before the first screen (Python CLIs)

| Order | Command | Scripts |
|-------|---------|---------|
| 1 | `alembic upgrade head` | `alembic/env.py`, `0001_initial`, `0002_user_auth_profile`, `0003_seed_demo_users` |
| 2 | `python scripts/seed_users.py` | `scripts/seed_users.py` → `app/services/user_seed.py` → `app/core/passwords.py` |
| 3 | `python scripts/import_transit.py --dir config/bengaluru` | `scripts/import_transit.py` → `app/services/config_import.py` |
| 4 | `uvicorn app.main:app --reload --host 127.0.0.1 --port 8000` | `app/main.py` |
| 5 | `npm run dev` (web) | `web/src/*` (TypeScript) |

---

## Happy-path diagram

```text
Login ──POST /auth/login──► auth.py → passwords.verify_password → JWT
  │
  ▼
Home ──GET /buses──► buses.py → transit.list_buses
  │  ──GET /buses/{code}/stops──► transit.bus_stops
  │  ──GET /buses/{code}/context──► transit.bus_context
  │  ──POST /journeys──► journey.create_single_leg + razorpay_client + Payment(user_id)
  │  ──POST /payments/confirm──► PaymentService.confirm → TicketService.issue
  ▼
Ticket QR screen (data from confirm)
  │
  ├── Tickets ──GET /tickets?scope=──► TicketService.list_tickets (by user_id)
  └── Profile ──GET /auth/me──► UserRepository.get
```

---

## Screen → API → Python

### 1. Login (`/login`)

| | |
|--|--|
| **Web** | `App.tsx` `Login` → `api.login` → `api.me` → save JWT → go `/` |
| **APIs** | `POST /api/v1/auth/login` · `GET /api/v1/auth/me` |
| **Python** | `routers/auth.py` (`login`, `me`) · `repositories/users.py` · `core/passwords.py` · `core/security.py` |

### 2. Home (`/`) — bus → From → To → pay

| Action | API | Python |
|--------|-----|--------|
| Load dropdown | `GET /api/v1/buses` | `routers/buses.py` → `services/transit.py` `list_buses` |
| Load route | `GET /api/v1/buses/{code}/stops` | `transit.bus_stops` |
| Pick From | `GET /api/v1/buses/{code}/context?boarding_stop_id=` | `transit.bus_context` |
| Tap To | `POST /api/v1/journeys` | `routers/journeys.py` → `JourneyService.create_single_leg` → `razorpay_client.create_order` → writes `journeys` + `payments.user_id` |
| Pay (mock/real) | `POST /api/v1/payments/confirm` | `routers/payments.py` → `PaymentService.confirm` → `TicketService.issue` |
| Optional poll | `GET /api/v1/journeys/{id}` | `JourneyService.get_status` |

Then navigate to **Ticket** with the confirm JSON.

### 3. Ticket (`/ticket`)

Shows QR from `qr_payload`. Optional: `GET /api/v1/tickets/{id}` → `TicketService.get_ticket`.

### 4. My Tickets (`/tickets`)

| Tab | API | Python |
|-----|-----|--------|
| Current | `GET /api/v1/tickets?scope=current` | Latest ticket only (`booked_at` desc, limit 1) |
| Past | `GET /api/v1/tickets?scope=past` | All tickets for this user; UI stamps `booked_at` |

### 5. Profile (`/profile`)

`GET /api/v1/auth/me` → `auth.py` → `UserRepository.get`. Logout clears JWT only.

### 6. Plan multi-leg (`/plan`) — Google or internal DB

| Action | UI trigger | `api.ts` | HTTP | Python |
|--------|------------|----------|------|--------|
| Deep link plan | `PlanPage` `useEffect` (`?from=&to=`) | `plan(origin, dest)` | `POST /api/v1/journeys/plan` | `journeys.plan_journey` → `PlannerService.plan` → Google **or** `InternalPlanner` (cheapest fare) |
| Plan Majestic→EC | button `runDefault` | same | same | same |
| Approve & pay | button `approveAndPay` | `createPlanJourney` + `confirm` | `POST /journeys` + `POST /payments/confirm` | `create_from_plan` (reprice) → `PaymentService.confirm` → `TicketService.issue` |

**Feasibility OD (internal, no Google):** Yelahanka → Electronic City → expect **3–4 BUS legs** via Hebbal/Silk. Banashankari → EC → **2 legs**. Majestic → EC → **1 leg** (`335E`).

Detail: [LEARNING-GUIDE.md](LEARNING-GUIDE.md) §19 · seed: [`config/bengaluru/SAMPLE-DATA.md`](../config/bengaluru/SAMPLE-DATA.md).

---

## Request stack (every API call)

```text
web/src/App.tsx + api.ts
    → HTTP /api/v1/...
        → app/main.py
            → app/routers/*.py
                → app/services/*.py
                    → app/repositories/*.py
                        → app/models/*.py → Neon
```

---

## Full Python catalog

See [LEARNING-GUIDE.md](LEARNING-GUIDE.md) **§3.10** for every module and function.  
API request/response shapes: [04-api-contract.md](04-api-contract.md) and LEARNING-GUIDE **§11**.
