# TheBus — Learning Guide (What the Agent Built)

This document is for you if you are new to Python / FastAPI. It explains:

0. **Foundations: Postgres + Docker + Neon** (read this first if those words are confusing)  
1. What changed and why  
2. Which files were created  
3. How the FastAPI backend is layered (block by block)  
4. Alembic schema  
5. Mock Razorpay  
6. Android modules and Web PWA  
7. How to run locally (**Neon + venv + load data + start API**) and **test every API in Bruno**

---

## 0. Foundations: Postgres, Docker, and Neon (read first)

These show up early (`DATABASE_URL`, `docker-compose.yml`). They are **different tools**.

### What is Postgres?

**Postgres** (PostgreSQL) is a **relational database** — software that stores data in tables (rows and columns) and lets the app query it with SQL.

Think of it as TheBus’s **long-term memory**. When the FastAPI server restarts, or a phone reconnects later, tickets and fares are still there because they live in Postgres — not only in app RAM.

| Data in Postgres | Why TheBus needs it |
|------------------|---------------------|
| Stops, routes, buses, fares | Pricing and “which bus am I on?” |
| Users, journeys, tickets | Current / Past tickets |
| Payments | Link Razorpay orders to journeys |

Apps (Android / Web) **never** talk to Postgres directly. Flow:

```text
Rider phone  →  FastAPI  →  Postgres (Neon cloud or local)
```

**Why not Excel / a JSON file?** Multiple users need the same truth at once; relations matter (ticket → journey → legs → stops).

Amounts are **integer paise** (₹25 = `2500`), never floats.

### What is Docker? (optional — may be blocked)

**Docker** is a way to run programs in a small isolated box called a **container**. Docker is **not** the database; it was only a convenient way to run Postgres on your laptop.

On many **company PCs**, Docker Desktop is **blocked by group policy**. That is OK for TheBus.

### Current approach: Neon (free cloud Postgres)

**Neon** hosts Postgres for you in the cloud (free tier). Your laptop runs only FastAPI; the DB lives on Neon.

```text
┌─ your PC ──────────────┐         ┌─ internet ─────────────┐
│  Bruno / browser       │         │                        │
│         ▼              │         │                        │
│  FastAPI :8000  ───────┼────────►│  Neon Postgres         │
│  (reads DATABASE_URL)  │         │  (stops, tickets, …)   │
└────────────────────────┘         └────────────────────────┘
```

**How to connect:** see **[NEON-SETUP.md](NEON-SETUP.md)** (create project → copy URL → change to `postgresql+psycopg://` → put in `.env`).

`docker-compose.yml` is **fully commented out** so nobody accidentally depends on Docker while it is blocked.

| Piece | Role |
|-------|------|
| Neon | The actual database (cloud) |
| `.env` → `DATABASE_URL` | Password/address so FastAPI can reach Neon |
| `settings.py` / `db.py` | Load URL and open DB sessions |
| `docker-compose.yml` | Disabled (commented) until IT allows Docker |

### If Docker is allowed later

Uncomment `docker-compose.yml`, run `docker compose up -d db`, and point `DATABASE_URL` at `localhost:5432`. Same app code — only the URL changes.

---

## 1. Big picture (what is TheBus?)

**Problem:** Bus tickets are slow with paper.  
**Product:** Phone app → enter bus code (or NFC) → pick destination → pay → get a QR ticket in under ~2 seconds.

| Layer | Tech | Folder |
|-------|------|--------|
| API server | Python + FastAPI + Postgres | `backend/` |
| Seed data | CSV files for Bengaluru demo | `config/bengaluru/` |
| Import script | Loads CSV → DB | `scripts/import_transit.py` |
| Android app | Kotlin + Jetpack Compose | `android/` |
| Website | Vite + React PWA | `web/` |
| Specs | Vision, LLD, ADO stories | `docs/` |

**Money rule:** amounts are stored as **integer paise** (₹25 = `2500`), never floats.

```text
Rider phone  →  /api/v1/...  →  FastAPI services  →  Postgres
                     ↑
              Android / Web / Bruno
```

---

## 2. What the agent changed (summary)

Before: mostly **docs** and empty folder stubs.  
After: a **working local prototype**:

| Area | What was delivered |
|------|--------------------|
| Backend | FastAPI app, SQLAlchemy models, repositories, services, routers, Alembic migration, unit tests |
| Config | Real Bengaluru sample CSVs + import CLI |
| Payments | Razorpay client that **mocks** when secret is `replace_me` |
| Planner (Phase 2) | `POST /journeys/plan` with mock Google TRANSIT steps for local use |
| Android | Multi-module Compose app (Home / Plan / Tickets / Account) |
| Web | PWA with same booking + plan + tickets flows |
| CI | GitHub Actions: ruff + pytest on `backend/` |
| Docs | Demo script, Phase 1 exit gate checklist, this learning guide |

Repo copies: local `c:\TheBus` and GitHub `https://github.com/flashbad3/TheBus.git`.

---

## 3. File map — what was created and why

### 3.1 Root / ops

| File | Why it exists |
|------|----------------|
| `docker-compose.yml` | **Commented out** (Docker blocked) — use Neon instead; see [NEON-SETUP.md](NEON-SETUP.md) |
| `.env.example` | Template for secrets — copy to `.env` + `backend/.env` (never commit `.env`) |
| `.gitignore` | Keeps secrets, `node_modules`, `.venv`, `.tools` out of git |
| `.github/workflows/backend-ci.yml` | Auto-runs lint + tests on push/PR |

### 3.2 Backend core (`backend/app/core/`)

| File | Why |
|------|-----|
| `settings.py` | Reads env vars (DB URL, Razorpay keys, JWT, etc.) into one Settings object |
| `db.py` | SQLAlchemy engine + `SessionLocal` + `get_db()` dependency for FastAPI |
| `security.py` | JWT stub auth; if no Bearer token, uses a demo user |

### 3.3 Models (`backend/app/models/`)

These are **Python classes that map to DB tables** (SQLAlchemy ORM).

| File | Table(s) | Purpose |
|------|----------|---------|
| `user.py` | `users` | Rider identity (phone) |
| `stop.py` | `stops` | Bus stops with lat/lng |
| `route.py` | `routes`, `route_stops`, `route_aliases` | Lines + stop order + Google name mapping |
| `bus.py` | `buses` | Physical bus / NFC `bus_code` |
| `fare.py` | `fares` | Price from stop A → B on a route (paise) |
| `journey.py` | `journeys`, `journey_legs` | Trip + one or many legs (BUS / WALK) |
| `payment.py` | `payments` | One Razorpay order per journey |
| `ticket.py` | `tickets` | One QR ticket per journey |
| `config_import.py` | `config_imports` | Audit log of CSV imports |
| `planner_cache.py` | `planner_cache` | Cache plan JSON (Phase 2) |
| `enums.py` | — | Status strings: PENDING_PAYMENT, PAID, ISSUED, etc. |

### 3.4 Repositories (`backend/app/repositories/`)

| File | Why |
|------|-----|
| `users.py` | Create/find users |
| `transit.py` | Buses, stops, fares, nearest stop (Haversine) |
| `journeys.py` | Journeys, payments, tickets queries |

**Rule:** routers/services should not write raw SQL. Repositories own DB access so you can swap Neon/Postgres later.

### 3.5 Services (`backend/app/services/`)

| File | Why |
|------|-----|
| `transit.py` | Build bus **context** (boarding stop + destinations + fares) |
| `config_import.py` | Validate CSV all-or-nothing and upsert into DB |
| `journey.py` | Create journey, confirm payment, issue ticket |
| `razorpay_client.py` | Create order + verify signature (real or **mock**) |
| `planner.py` | Google Routes client (or mock) + match stops/fares |

### 3.6 Schemas (`backend/app/schemas/`)

Pydantic models = **request/response JSON shapes** (validation + OpenAPI docs).

| File | Used for |
|------|----------|
| `transit.py` | Bus context response |
| `journey.py` | Create journey / confirm payment bodies |
| `ticket.py` | Ticket + `legs[]` |
| `planner.py` | Plan request/response |

### 3.7 Routers (`backend/app/routers/`)

HTTP endpoints. Thin: parse input → call service → return schema.

| File | Paths |
|------|-------|
| `auth.py` | `POST /api/v1/auth/token` |
| `buses.py` | `GET /api/v1/buses/{bus_code}/context` |
| `journeys.py` | `POST /api/v1/journeys`, `POST /api/v1/journeys/plan` |
| `payments.py` | `POST /api/v1/payments/confirm`, `POST /api/v1/payments/webhook` |
| `tickets.py` | `GET /api/v1/tickets`, `GET /api/v1/tickets/{id}` |
| `admin.py` | `POST /api/v1/admin/config/import` |

### 3.8 App entry + migrations + tests

| File | Why |
|------|-----|
| `backend/app/main.py` | Creates FastAPI app, CORS, mounts routers |
| `backend/alembic.ini` + `alembic/` | Database migration tool config + versions |
| `backend/alembic/versions/0001_initial.py` | Creates all tables once |
| `backend/tests/conftest.py` | Test fixtures (in-memory SQLite, TestClient) |
| `backend/tests/test_phase1_api.py` | Happy-path API tests |
| `backend/tests/test_phase1_gate.py` | Exit-gate style tests (SLA, security, CSV) |

### 3.9 Config / scripts / clients

| Path | Why |
|------|-----|
| `config/bengaluru/*.csv` | Demo route 335E, bus `DEMO001`, fares |
| `scripts/import_transit.py` | CLI to load CSVs |
| `android/**` | Rider app modules |
| `web/**` | Browser PWA |
| `docs/demo-phase1.md` | Manual demo steps |
| `docs/phase1-exit-gate.md` | QA checklist |

---

## 4. How FastAPI was built (layers, for beginners)

Think of four floors in a building:

```text
HTTP request
    ↓
Router   (URL + JSON in/out)     ← app/routers/
    ↓
Service  (business rules)        ← app/services/
    ↓
Repository (DB queries)          ← app/repositories/
    ↓
Model / Postgres table           ← app/models/ + Alembic
```

### 4.1 Entry point — `main.py` (block by block)

```python
app = FastAPI(title="TheBus API", version="0.1.0")
```
Creates the web application object.

```python
app.add_middleware(CORSMiddleware, ...)
```
Allows the web app on `localhost:5173` to call the API (browsers block cross-origin otherwise).

```python
@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
```
Simple “is the server up?” check — use this first in Bruno.

```python
app.include_router(buses.router, prefix="/api/v1")
```
Attaches all bus routes under `/api/v1/...`. Same for journeys, payments, tickets, etc.

### 4.2 Settings — `core/settings.py`

```python
class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://..."
    razorpay_key_secret: str = "replace_me"
    ...
```

- Reads from environment / `.env`
- One place for config so code does not hardcode secrets

### 4.3 Database session — `core/db.py`

```python
engine = create_engine(...)
SessionLocal = sessionmaker(bind=engine, ...)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

FastAPI injects `db` into route functions with `Depends(get_db)`. Each request gets a session and closes it after.

### 4.4 Example route — bus context

**URL:** `GET /api/v1/buses/DEMO001/context?lat=12.9767&lng=77.5713`

Flow:

1. Router reads `bus_code`, `lat`, `lng`
2. `TransitService.bus_context(...)` loads the bus → route → stops
3. Finds boarding stop (nearest GPS within 200 m, else first stop)
4. Lists only later stops that have a fare row
5. Returns JSON with boarding + destinations + `amount_paise`

### 4.5 Example booking flow (the money path)

```text
1. GET  /buses/{code}/context     → pick from_stop + to_stop
2. POST /journeys                 → server looks up fare (ignores client price)
                                  → creates journey + 1 BUS leg
                                  → creates Razorpay order (or mock order_id)
3. Client “pays” (real SDK or mock)
4. POST /payments/confirm         → verify HMAC signature
                                  → mark payment PAID
                                  → create ticket + QR payload
                                  → return full ticket JSON (includes legs[])
5. GET  /tickets?scope=current    → list active tickets
```

**Important:** amount always comes from the **`fares` table**, not from the client body. That stops price tampering.

---

## 5. What is Alembic schema?

### 5.1 Plain English

- Your **models** describe tables in Python.
- **Alembic** is a tool that turns those table definitions into **versioned SQL migrations**.
- File `backend/alembic/versions/0001_initial.py` is migration **revision `0001_initial`**.
- Running `alembic upgrade head` executes `upgrade()` → creates tables in Postgres.

Without Alembic you would manually run SQL and teammates’ databases would drift. With Alembic, everyone applies the same history.

### 5.2 Commands (from `backend/`)

```bash
# Apply all migrations (create tables)
alembic upgrade head

# Show current revision
alembic current

# Roll back one step (careful on real data)
alembic downgrade -1
```

### 5.3 What `0001_initial` creates

| Table | Role |
|-------|------|
| `users` | Riders |
| `stops` | Stops + lat/lng |
| `routes` | Bus lines + `config_version` |
| `route_stops` | Ordered stops on a route |
| `route_aliases` | Google line name → our route code |
| `buses` | `bus_code` (NFC payload) |
| `fares` | Unique (route, from, to) → `amount_paise` |
| `journeys` | Trip header + total paise + status |
| `journey_legs` | BUS/WALK legs (P1 uses 1; P2 uses many) |
| `payments` | One payment row per journey |
| `tickets` | One ticket per journey + QR |
| `config_imports` | Import history |
| `planner_cache` | Cached plans |

`journey_legs` already has nullable `walk_meters`, `walk_seconds`, `polyline` so Phase 2 does not need a rewrite.

---

## 6. Mock Razorpay (why and how)

### 6.1 Why mock?

Real Razorpay needs live/test keys and a phone checkout UI. For **local learning and unit tests**, the backend pretends to be Razorpay when:

```text
RAZORPAY_KEY_SECRET=replace_me
```

(see `.env.example`)

### 6.2 What mock does (`razorpay_client.py`)

| Method | Mock behavior |
|--------|----------------|
| `create_order` | Returns `order_mock_<random>` — no network call |
| `verify_payment_signature` | Expects HMAC-SHA256 of `order_id\|payment_id` with key bytes `replace_me` |
| `verify_webhook_signature` | Same idea for webhook body |

Helper used in tests / Bruno:

```text
signature = HMAC_SHA256(key="replace_me", message="{order_id}|{payment_id}")
```

Android and Web prototypes compute this same mock signature so confirm works offline.

### 6.3 When you go live later

1. Put real `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET` in `.env`  
2. Mock mode turns off (`_mock = False`)  
3. Use Razorpay Checkout SDK on Android / Checkout.js on web  
4. Confirm still calls the same `POST /payments/confirm`

---

## 7. Android modules (what each one does)

Multi-module = smaller pieces instead of one giant app.

| Module | Responsibility |
|--------|----------------|
| `app` | `MainActivity`, bottom nav (Home / Plan / Tickets / Account) |
| `core-network` | Retrofit client → `/api/v1` DTOs |
| `core-nfc` | Parse NFC / deep link `https://thebus.app/b/{bus_code}` |
| `core-location` | GPS via Fused Location |
| `core-payments` | Checkout order helper — **no secret keys in APK** |
| `feature-booking` | Enter bus code → stop list → create journey |
| `feature-ticket` | Current / Past tabs + ticket detail |
| `feature-plan` | Phase 2 plan UI (coords → `/journeys/plan`) |

Emulator API base URL default: `http://10.0.2.2:8000/api/v1/`  
(`10.0.2.2` is the special Android emulator address for your PC’s localhost.)

---

## 8. Web PWA (`web/`)

| Piece | Role |
|-------|------|
| Vite + React | Fast frontend tooling |
| `vite-plugin-pwa` | Service worker / installable shell |
| `src/api.ts` | `fetch` wrappers + mock HMAC confirm |
| `src/App.tsx` | Routes: `/`, `/plan`, `/tickets`, `/ticket` |
| Deep link | `/plan?from=lat,lng&to=lat,lng` |

```bash
cd web
npm install
npm run dev
# open http://localhost:5173
# needs API running on :8000
```

Env override: `VITE_API_BASE=http://127.0.0.1:8000/api/v1`

---

## 9. How to run the API locally (Neon + Bruno cheat sheet)

Use this section every day. Extra Neon account detail: [NEON-SETUP.md](NEON-SETUP.md).

### 9.1 Prerequisites

- Neon project created; `DATABASE_URL` set in `.env` (see §9.2)
- Python installed (3.12+ preferred; 3.14 works with binary wheels)
- Bruno app installed
- Docker is **not** required (`docker-compose.yml` is commented out)

### 9.2 One-time: connect Neon to the code (`.env`)

1. In Neon Dashboard, copy the connection string, e.g.  
   `postgresql://neondb_owner:...@ep-xxxx....neon.tech/neondb?sslmode=require`
2. Change the start to **`postgresql+psycopg://`** (keep `?sslmode=require`)
3. Save it locally (never commit `.env`):

```powershell
cd c:\TheBus
copy .env.example .env
copy .env backend\.env
# Edit BOTH files — set:
# DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST/neondb?sslmode=require
```

How the code uses it:

```text
.env DATABASE_URL  →  settings.py  →  db.py (SQLAlchemy)  →  Neon
```

### 9.3 Activate the Python environment

```powershell
cd c:\TheBus\backend

# First time only — create venv + install packages
python -m venv .venv
.\.venv\Scripts\activate
pip install -U pip
pip install -r requirements.txt

# Every later session — only activate:
cd c:\TheBus\backend
.\.venv\Scripts\activate
```

You should see `(.venv)` at the start of the PowerShell prompt.

**Python 3.14 note (company PC):** if `pip install -r requirements.txt` fails building `pydantic-core`, use:

```powershell
pip install --only-binary=:all: "fastapi>=0.115" "uvicorn[standard]>=0.34" "sqlalchemy>=2.0.36" "alembic>=1.14" "psycopg[binary]>=3.2.3" "pydantic>=2.11" "pydantic-settings>=2.6" "python-jose[cryptography]>=3.3.0" "httpx>=0.28" "razorpay>=1.4.2" "python-multipart>=0.0.20" "pytest>=8.3" "pytest-asyncio>=0.24" "aiosqlite>=0.20" "greenlet>=3.2"
```

### 9.4 Load tables into Neon (Alembic)

Creates empty tables (`stops`, `buses`, `journeys`, `tickets`, …) on Neon:

```powershell
cd c:\TheBus\backend
.\.venv\Scripts\activate
alembic upgrade head
```

Expect: `Running upgrade -> 0001_initial`.  
Re-run only after a **new/empty** Neon database or new migrations.

### 9.5 Load demo data into Neon (CSV import)

Fills tables from `config\bengaluru\*.csv` (bus `DEMO001`, stops, fares):

```powershell
cd c:\TheBus
.\backend\.venv\Scripts\activate
$env:PYTHONPATH="c:\TheBus\backend"
python scripts\import_transit.py --dir config\bengaluru
```

Expect something like:

```text
{'config_version': 1, 'row_counts': {'stops': 3, 'routes': 1, 'buses': 1, 'fares': 3, ...}}
```

### 9.6 Start the API server

```powershell
cd c:\TheBus\backend
.\.venv\Scripts\activate
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Leave this window open. Ready when you see `Uvicorn running on http://127.0.0.1:8000`.

| Check | URL |
|-------|-----|
| Health | http://127.0.0.1:8000/health → `{"status":"ok"}` |
| Swagger docs | http://127.0.0.1:8000/docs |

### 9.7 Daily shortcut (after one-time setup)

```powershell
cd c:\TheBus\backend
.\.venv\Scripts\activate
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Only re-run `alembic` / `import_transit` if you wiped Neon or changed CSVs.

### 9.8 Automated tests (no Bruno / no Neon needed)

```powershell
cd c:\TheBus\backend
.\.venv\Scripts\activate
pytest -q
```

Tests use **in-memory SQLite** and mock Razorpay.

---

## 10. Testing the API in Bruno (step by step)

[Bruno](https://www.usebruno.com/) is like Postman: you send HTTP requests and inspect JSON.

**Before Bruno:** API must be running (§9.6). Auth can stay **No Auth** (API auto-uses the `demo` user).

### 10.0 Quick Bruno checklist

| # | Method | URL | Expect |
|---|--------|-----|--------|
| 0 | GET | `http://127.0.0.1:8000/health` | `{"status":"ok"}` |
| 1 | GET | `http://127.0.0.1:8000/api/v1/buses/DEMO001/context?lat=12.9767&lng=77.5713` | boarding + destinations from Neon |
| 2 | POST | `http://127.0.0.1:8000/api/v1/journeys` | journey + Razorpay order (mock) |
| 3 | POST | `http://127.0.0.1:8000/api/v1/payments/confirm` | ticket issued |
| 4 | GET | `http://127.0.0.1:8000/api/v1/tickets?scope=current` | current tickets |

If you see `connect ECONNREFUSED 127.0.0.1:8000` → start uvicorn (§9.6). That is not a Neon or Auth problem.

### 10.1 Create a collection

1. Open Bruno → **Create Collection** → name it `TheBus Local`
2. Set collection variable:
   - `baseUrl` = `http://127.0.0.1:8000`
3. Auth tab: **No Auth**
4. Optional vars you will fill during the flow:
   - `busCode` = `DEMO001`
   - `fromStopId` = *(paste later)*
   - `toStopId` = *(paste later)*
   - `journeyId` = *(paste later)*
   - `orderId` = *(paste later)*
   - `paymentId` = `pay_bruno_1`
   - `signature` = *(compute — see below)*

### 10.2 Request 0 — Health

| Field | Value |
|-------|-------|
| Method | GET |
| URL | `{{baseUrl}}/health` |
| Auth | No Auth |

Expect: `200` and `{"status":"ok"}`.

### 10.3 Request 1 — Bus context (reads Neon)

| Field | Value |
|-------|-------|
| Method | GET |
| URL | `{{baseUrl}}/api/v1/buses/{{busCode}}/context?lat=12.9767&lng=77.5713` |
| Auth | No Auth |

Expect JSON like:

```json
{
  "bus_code": "DEMO001",
  "boarding_stop": { "id": "...", "code": "MAJESTIC", "name": "..." },
  "destinations": [
    { "stop": { "id": "...", "code": "SILK" }, "amount_paise": 1500, "amount_display": "₹15" },
    { "stop": { "id": "...", "code": "ECITY" }, "amount_paise": 2500, "amount_display": "₹25" }
  ]
}
```

**Copy:**

- `boarding_stop.id` → `fromStopId`
- last destination `stop.id` → `toStopId` (Electronic City = ₹25)

This proves: **Bruno → FastAPI → Neon** is working.

### 10.4 Request 2 — Create journey (starts payment)

| Field | Value |
|-------|-------|
| Method | POST |
| URL | `{{baseUrl}}/api/v1/journeys` |
| Headers | `Content-Type: application/json` |
| Body (JSON) | see below |

```json
{
  "bus_code": "DEMO001",
  "from_stop_id": "{{fromStopId}}",
  "to_stop_id": "{{toStopId}}"
}
```

Expect:

```json
{
  "journey_id": "...",
  "order_id": "order_mock_........",
  "amount_paise": 2500,
  "razorpay_key_id": "rzp_test_xxxxx",
  "status": "PENDING_PAYMENT"
}
```

Copy `journey_id` → `journeyId`, `order_id` → `orderId`.

Auth note: no Bearer token needed for prototype — server auto-uses demo user. Optional: `POST /api/v1/auth/token` with `{"phone":"demo"}` and send `Authorization: Bearer <token>`.

### 10.5 Compute mock signature (for confirm)

You need:

```text
HMAC-SHA256(key = "replace_me", message = "{orderId}|{paymentId}")
```

as a **hex** string.

**Easy options:**

1. **Python one-liner** (with API stopped or in another terminal):

```powershell
python -c "import hmac,hashlib; o='PASTE_ORDER_ID'; p='pay_bruno_1'; print(hmac.new(b'replace_me', f'{o}|{p}'.encode(), hashlib.sha256).hexdigest())"
```

2. Bruno pre-request script (if your Bruno version supports crypto) — otherwise paste the Python result into `signature`.

Set collection var `signature` to that hex string. Keep `paymentId` = `pay_bruno_1`.

### 10.6 Request 3 — Confirm payment (issues ticket)

| Field | Value |
|-------|-------|
| Method | POST |
| URL | `{{baseUrl}}/api/v1/payments/confirm` |
| Headers | `Content-Type: application/json` |

```json
{
  "journey_id": "{{journeyId}}",
  "razorpay_order_id": "{{orderId}}",
  "razorpay_payment_id": "{{paymentId}}",
  "razorpay_signature": "{{signature}}"
}
```

Expect: `200` ticket JSON with `ticket_number`, `qr_payload`, `legs` array.  
Header `X-TheBus-Confirm-Ms` shows how many milliseconds confirm took (target &lt; 2000 on warm path).

Send the **same confirm again** — should return the **same ticket** (idempotent).

### 10.7 Request 4 — List current tickets

| Field | Value |
|-------|-------|
| Method | GET |
| URL | `{{baseUrl}}/api/v1/tickets?scope=current` |

Try `scope=past` after a ticket expires (or in tests that force `valid_until` into the past).

### 10.8 Request 5 — Plan multi-leg (Phase 2)

| Field | Value |
|-------|-------|
| Method | POST |
| URL | `{{baseUrl}}/api/v1/journeys/plan` |

```json
{
  "origin": { "lat": 12.9767, "lng": 77.5713 },
  "destination": { "lat": 12.8452, "lng": 77.66 }
}
```

Expect legs (BUS + WALK + BUS), `payable: true`, cumulative `total_amount_paise`.

Then create with:

```json
{
  "source": "plan",
  "total_amount_paise": 4500,
  "legs": [ /* paste legs mapped with stop ids from plan response */ ]
}
```

to `POST /api/v1/journeys`, then confirm like before.

### 10.9 Request 6 — Unknown bus (error case)

`GET {{baseUrl}}/api/v1/buses/NOPE/context` → expect **404**.

### 10.10 Request 7 — Bad signature (security)

Confirm with `"razorpay_signature": "deadbeef"` → expect **400**.

### 10.11 Suggested Bruno folder layout

```text
TheBus Local/
  00 Health
  01 Bus Context
  02 Create Journey
  03 Confirm Payment
  04 List Current Tickets
  05 Plan Journey
  06 Negative - Unknown Bus
  07 Negative - Bad Signature
```

---

## 11. Seed data cheat sheet

Bus code for demos: **`DEMO001`** (route **335E**).

| From | To | Fare |
|------|----|------|
| Majestic | Silk Board | ₹15 |
| Majestic | Electronic City | ₹25 |
| Silk Board | Electronic City | ₹20 |

GPS near Majestic: `lat=12.9767`, `lng=77.5713`  
GPS near Silk Board: `lat=12.9177`, `lng=77.6238`

---

## 12. Mental model — one journey, one payment, one ticket

```text
Journey
  ├── leg 1 BUS (always in Phase 1)
  ├── leg 2 WALK (Phase 2)
  ├── leg 3 BUS (Phase 2)
  ├── Payment  (exactly one)
  └── Ticket   (exactly one QR for the whole journey)
```

That is why ticket responses always include `legs[]` even when length is 1.

---

## 13. Where to read next in this repo

| Doc | Topic |
|-----|-------|
| [01-vision-and-scope.md](01-vision-and-scope.md) | Product principles |
| [03-lld-phase1.md](03-lld-phase1.md) | Schema + NFC + payment LLD |
| [03-lld-phase2.md](03-lld-phase2.md) | Google plan + multi-leg |
| [04-api-contract.md](04-api-contract.md) | Endpoint list |
| [05-security-payments.md](05-security-payments.md) | Payment security |
| [demo-phase1.md](demo-phase1.md) | Manual demo script |
| [ado-user-stories.md](ado-user-stories.md) | Day-by-day user stories |

---

## 14. Common beginner mistakes

| Mistake | Fix |
|---------|-----|
| API 500 / DB connection error | Check `DATABASE_URL` in `.env` (Neon URL + `postgresql+psycopg://` + `sslmode=require`); see [NEON-SETUP.md](NEON-SETUP.md) |
| Empty destinations | Run CSV import; use bus `DEMO001` |
| Confirm 400 bad signature | Recompute HMAC with exact `order_id` and `payment_id` and key `replace_me` |
| Web blocked by CORS | API must allow `http://localhost:5173` (already in `.env.example`) |
| Android cannot reach API | Use `10.0.2.2` on emulator, not `127.0.0.1` |
| Editing models but DB unchanged | Run a new Alembic migration / `alembic upgrade head` |

---

## 15. One-sentence recap

The agent built a **local FastAPI ticketing backend** (configurable fares, mock payments, journey-ready schema), plus **Android** and **Web** clients that call the same `/api/v1` — and you can walk the full pay→ticket path in **Bruno** using bus `DEMO001` and the mock HMAC signature.
