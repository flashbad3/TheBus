# TheBus — Learning Guide (What the Agent Built)

This document is for you if you are new to Python / FastAPI. It explains:

0. **Foundations: Postgres + Docker + Neon** (read this first if those words are confusing)  
1. What changed and why  
2. Which files were created (**§3.10 = every Python file / function**)  
2b. **§3.11 = full UI flow: screen → API → Python scripts** (login → ticket)  
3. How the FastAPI backend is layered (block by block)  
4. Alembic schema  
5. Mock Razorpay  
6. Android modules and Web PWA  
6b. **§8 Webpage development** — each page, button click → `api.ts` → HTTP API (line-by-line)  
7. How to run locally (**Neon + CSV import + restart server**) and **test every API in Bruno**  
8. **Complete API catalog** (params, responses, owning Python files)  
9. **Activate Razorpay** (test → live, pay QR → ticket QR)  

### Open the web page (bookmark this)

| What | URL |
|------|-----|
| **Login page** | **http://127.0.0.1:5173/login** |
| After login (home) | http://127.0.0.1:5173/ |
| Profile | http://127.0.0.1:5173/profile |
| Alternate host | http://localhost:5173/login |
| API health check | http://127.0.0.1:8000/health |
| Interactive API docs (Swagger) | http://127.0.0.1:8000/docs |

**Login:** http://127.0.0.1:5173/login  
Credentials live in Neon `users` (seeded from `config/demo_users.csv`). The API never hardcodes a password — `POST /auth/login` loads `username` + `password_hash` from the DB and verifies the hash.

**Commands to run before opening the website** (PowerShell, two terminals):

```powershell
# --- Terminal 1: API (+ seed users into Neon) ---
cd c:\TheBus\backend
.\.venv\Scripts\activate
alembic upgrade head
# or: cd c:\TheBus; $env:PYTHONPATH="c:\TheBus\backend"; python scripts\seed_users.py
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# --- Terminal 2: Web ---
cd c:\TheBus\web
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

Then open **http://127.0.0.1:5173/login**.

One-time setup (Neon, venv, CSV import) is in **§9** below. Full API request/response + which `.py` file handles each call is in **§11** and [04-api-contract.md](04-api-contract.md).  

**Where Python scripts are explained:** **§3.10** · **§3.11** (screen → API → Python) · [SCREEN-TO-API-FLOW.md](SCREEN-TO-API-FLOW.md).  

**Beginner deep dive (line-by-line Python + FastAPI + DB + UI):** [BEGINNER-PYTHON-FASTAPI-GUIDE.md](BEGINNER-PYTHON-FASTAPI-GUIDE.md).  

**Where website code is explained (button → API):** **§8 Webpage development** · [WEBPAGE-DEVELOPMENT.md](WEBPAGE-DEVELOPMENT.md).

**Phase 2 Google Transit (plan → price → approve pay):** **§19** below · [GOOGLE-ROUTES-API-INTEGRATION.md](GOOGLE-ROUTES-API-INTEGRATION.md) · [03-lld-phase2.md](03-lld-phase2.md).

**All docs + reading order:** [README.md](README.md) (documentation index).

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
| Planner (Phase 2) | `POST /journeys/plan` → **real Google Routes TRANSIT** when `GOOGLE_ROUTES_API_KEY` is set; price BUS legs from Neon; Approve & pay |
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
| `planner.py` | Google Routes client (live TRANSIT) + match stops/fares; mock path **commented** for learning |
| `internal_planner.py` | Neon multi-leg fallback: common stops, **cheapest total fare** wins |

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
| `auth.py` | `POST /login`, `POST /token`, `GET /me` |
| `buses.py` | `GET /api/v1/buses`, `GET .../buses/{code}/stops`, `GET .../context` |
| `journeys.py` | `POST /api/v1/journeys`, `GET /api/v1/journeys/{id}`, `POST .../plan` |
| `payments.py` | `POST /api/v1/payments/confirm`, `POST /api/v1/payments/webhook` |
| `tickets.py` | `GET /api/v1/tickets`, `GET /api/v1/tickets/{id}` |
| `admin.py` | `POST /api/v1/admin/config/import` |

### 3.8 App entry + migrations + tests

| File | Why |
|------|-----|
| `backend/app/main.py` | Creates FastAPI app, CORS, mounts routers, seeds dummy user on startup |
| `backend/alembic.ini` + `alembic/` | Database migration tool config + versions |
| `backend/alembic/versions/0001_initial.py` | Creates all tables once |
| `backend/alembic/versions/0002_user_auth_profile.py` | Username/password profile + `payments.user_id` |
| `backend/tests/conftest.py` | Test fixtures (in-memory SQLite, TestClient) |
| `backend/tests/test_phase1_api.py` | Happy-path API tests |
| `backend/tests/test_phase1_gate.py` | Exit-gate style tests (SLA, security, CSV) |

### 3.9 Config / scripts / clients

| Path | Why |
|------|-----|
| `config/bengaluru/*.csv` | Demo buses DEMO001–DEMO005, routes 335E + 201A |
| `config/demo_users.csv` | **Source of login accounts** (plain password here → hashed into DB) |
| `scripts/import_transit.py` | CLI to load transit CSVs |
| `scripts/seed_users.py` | CLI to insert users from `demo_users.csv` into Neon |
| `android/**` | Rider app modules |
| `web/**` | Browser PWA + **login page** |
| `docs/demo-phase1.md` | Manual demo steps |
| `docs/phase1-exit-gate.md` | QA checklist |

### 3.10 Python scripts explained (every important `.py` file)

How data links to **your login**:

```text
config/demo_users.csv
        │  scripts/seed_users.py  OR  alembic 0003
        ▼
users (username + password_hash)   ← login checks THIS, never hardcoded passwords
   └── journeys.user_id
         ├── payments.user_id  (+ payments.journey_id)
         └── tickets.journey_id
               └── GET /tickets?scope=current|past  filters by journey.user_id
```

---

#### A) CLI scripts (`scripts/`)

##### `scripts/import_transit.py` — load bus/stop/fare CSVs

| Function / block | What it does (line by line idea) |
|------------------|----------------------------------|
| `ROOT` / `BACKEND` | Locate repo root; put `backend/` on `sys.path` so `from app...` works |
| `main()` | Parse `--dir` (default `config/bengaluru`) |
| | Open `SessionLocal()` DB session |
| | Call `ConfigImportService(db).import_dir(Path)` |
| | `print(result)` row counts; return exit code 0/1 |
| `if __name__ == "__main__"` | Run when you execute `python scripts\import_transit.py` |

```powershell
cd c:\TheBus
$env:PYTHONPATH="c:\TheBus\backend"
python scripts\import_transit.py --dir config\bengaluru
```

##### `scripts/seed_users.py` — insert login users into `users` table

**Does not hardcode credentials.** It reads `config/demo_users.csv` and inserts hashed passwords.

| Function / block | What it does |
|------------------|--------------|
| Docstring | Documents how to run the CLI |
| `ROOT` / `BACKEND` | Same path bootstrap as import script |
| `main()` | Parse `--file` (default `config/demo_users.csv`) |
| | Open DB session |
| | Call `seed_users_from_csv(db, Path)` from `user_seed.py` |
| | Print `{ created, skipped, source }` |
| Exception path | Rollback + exit 1 |
| `finally` | Always `db.close()` |

```powershell
cd c:\TheBus
$env:PYTHONPATH="c:\TheBus\backend"
python scripts\seed_users.py --file config\demo_users.csv
```

CSV columns: `username,password,phone,display_name,email,bio`

---

#### B) App entry — `backend/app/main.py`

| Piece | What it does |
|-------|--------------|
| `get_settings()` | Load env once |
| `FastAPI(...)` | Create the app (no lifespan seed — users come from CSV/Alembic) |
| `CORSMiddleware` | Allow web origins in `CORS_ORIGINS` |
| `GET /health` | `{ "status": "ok" }` |
| `include_router(...)` | Mount auth, buses, journeys, payments, tickets, admin under `/api/v1` |

---

#### C) Core — `backend/app/core/`

##### `settings.py`

| Piece | Role |
|-------|------|
| `Settings(BaseSettings)` | Fields: `database_url`, JWT, Razorpay, `admin_api_key`, `cors_origins`, … |
| `model_config` | Reads `.env` and `../.env` |
| `cors_origin_list` | Split comma string → list for CORS |
| `get_settings()` | `@lru_cache` singleton |

##### `db.py`

| Piece | Role |
|-------|------|
| `Base` | SQLAlchemy declarative base for models |
| `engine` / `SessionLocal` | Connect to Neon via `DATABASE_URL` |
| `get_db()` | FastAPI dependency: yield one session per request, then close |

##### `passwords.py` (stdlib PBKDF2 — no bcrypt package)

| Function | Line-by-line |
|----------|--------------|
| `_PBKDF2_ITERS = 120_000` | Work factor for hashing |
| `hash_password(password)` | Make random `salt` → PBKDF2-SHA256 digest → store `pbkdf2_sha256$iters$salt$hex` |
| `verify_password(password, password_hash)` | Split stored string → re-hash with same salt/iters → `compare_digest` (timing-safe). Returns `False` if hash missing/malformed |

**Login never compares plain text to a constant** — only to `users.password_hash`.

##### `security.py`

| Function | Role |
|----------|------|
| `create_access_token(subject)` | JWT with `sub` = user UUID string + expiry |
| `decode_token(token)` | Parse/verify JWT with `JWT_SECRET` |
| `get_current_user_id(...)` | **Requires** `Authorization: Bearer <jwt>` → decode → load user from DB → return `user.id`. Missing/invalid token → **401 Login required** |

---

#### D) Models — `backend/app/models/` (tables)

| File | Table | Important columns |
|------|-------|-------------------|
| `user.py` | `users` | `id`, `phone`, `username`, `password_hash`, `display_name`, `email`, `bio` |
| `journey.py` | `journeys`, `journey_legs` | `user_id` FK → owner of booking |
| `payment.py` | `payments` | `journey_id`, **`user_id`**, Razorpay ids, `amount_paise`, `status` |
| `ticket.py` | `tickets` | `journey_id`, QR payload, `valid_until` |
| `bus.py` / `stop.py` / `route.py` / `fare.py` | transit | From Bengaluru CSVs |
| `config_import.py` | `config_imports` | Import audit |
| `planner_cache.py` | cache | Plan responses |
| `enums.py` | — | Status string constants |
| `__init__.py` | — | Imports all models so Alembic sees them |

---

#### E) Repositories — `backend/app/repositories/`

##### `users.py` — `UserRepository`

| Method | What it does |
|--------|--------------|
| `get(user_id)` | `db.get(User, id)` |
| `get_by_phone(phone)` | Lookup by unique phone |
| `get_by_username(username)` | Lookup used by **login** |
| `get_or_create_by_phone(phone)` | Bruno helper only — **does not set password** |

##### `transit.py` — buses, route stops, fares, nearest stop (haversine)

##### `journeys.py`

| Class | Methods |
|-------|---------|
| `JourneyRepository` | `add`, `get` (with legs/payment/ticket), `add_leg` |
| `PaymentRepository` | `add`, `get_by_journey`, `get_by_order_id`, … |
| `TicketRepository` | `add`, `get`, `get_by_journey`, **`list_for_user(user_id, scope)`** — JOIN ticket→journey WHERE `journey.user_id` |

---

#### F) Services — `backend/app/services/`

##### `user_seed.py` — `seed_users_from_csv(db, csv_path, commit=True)`

| Step | Behavior |
|------|----------|
| 1 | Open CSV with `DictReader` |
| 2 | Skip empty username/password rows |
| 3 | If `username` already in DB → `skipped++` |
| 4 | Else hash password with `hash_password` |
| 5 | Insert new `User` **or** upgrade existing phone-only row |
| 6 | `flush` / optional `commit` |
| 7 | Return `{ created, skipped, source }` |

Used by: `scripts/seed_users.py`, Alembic `0003_seed_demo_users.py`, tests.

##### `transit.py` — `TransitService`

| Method | Role |
|--------|------|
| `list_buses()` | Active buses for dropdown |
| `bus_stops(code)` | Ordered stops for From picker |
| `bus_context(...)` | Boarding + destinations + fares (`boarding_stop_id` or lat/lng) |

##### `journey.py`

| Class / method | Role |
|----------------|------|
| `JourneyService.create_single_leg(user_id, …)` | Journey + leg + **Payment(user_id=…)** + Razorpay/mock order |
| `create_from_plan(user_id, …)` | Multi-leg same pattern |
| `get_status(user_id, journey_id)` | Poll; 404 if not owner |
| `PaymentService.confirm` | Verify signature → PAID → issue ticket |
| `PaymentService.handle_webhook` | Razorpay `payment.captured` backup |
| `TicketService.list_tickets(user_id, scope)` | Current / past for **that user only** |
| `TicketService.get_ticket` / `issue` / `_sign_qr` | Detail + QR HMAC |

##### `razorpay_client.py` — `RazorpayClient`

| Method | Role |
|--------|------|
| `__init__` | Mock mode if secret is `replace_me` |
| `create_order` | Mock `order_mock_…` or real Razorpay order |
| `verify_payment_signature` | HMAC check |
| `verify_webhook_signature` | Webhook HMAC |
| `mock_signature` / `mock_webhook_signature` | Local tests / web mock pay |

##### `planner.py` — `PlannerService.plan` (+ live Google Routes TRANSIT)

| Piece | What it does |
|-------|--------------|
| `GoogleRoutesClient.compute_transit_route` | `POST` Routes API with BUS preference + FieldMask; **503** if key missing |
| `_mock_steps` | **Commented out** — old offline Majestic corridor (see code comments) |
| `PlannerService.plan` | Parse steps → match route/stops → fare each BUS → `total` + `unpriced_bus_legs` |
| Cache | `planner_cache` 15 minutes |

Deep dive: [GOOGLE-ROUTES-API-INTEGRATION.md](GOOGLE-ROUTES-API-INTEGRATION.md).

##### `config_import.py` — `ConfigImportService.import_dir` — validate + upsert transit CSVs

---

#### G) Routers — `backend/app/routers/` (HTTP → service)

##### `auth.py`

| Endpoint / function | What it does |
|---------------------|--------------|
| `LoginRequest` / `TokenResponse` / `ProfileResponse` | Pydantic shapes |
| `_token_for_user(user)` | `create_access_token(str(user.id))` + return user fields |
| `POST /auth/token` → `issue_token` | Phone get-or-create (Bruno); prefer login for web |
| `POST /auth/login` → `login` | `get_by_username` → must have `password_hash` → `verify_password` → JWT. **No hardcoded password.** |
| `GET /auth/me` → `me` | Load profile row for Bearer user id |

##### Other routers (thin)

| File | Endpoints | Service |
|------|-----------|---------|
| `buses.py` | `GET ""`, `/{code}/stops`, `/{code}/context` | `TransitService` |
| `journeys.py` | `POST ""`, `GET /{id}`, `POST /plan` | `JourneyService` / `PlannerService` (+ Bearer user id) |
| `payments.py` | `POST /confirm`, `POST /webhook` | `PaymentService` |
| `tickets.py` | `GET ?scope=`, `GET /{id}` | `TicketService` (+ Bearer) |
| `admin.py` | `POST /config/import` | `ConfigImportService` + admin key |

---

#### H) Schemas — `backend/app/schemas/`

| File | Purpose |
|------|---------|
| `transit.py` | Bus list / stops / context responses |
| `journey.py` | Create journey, confirm payment, journey status |
| `ticket.py` | `TicketOut` + legs |
| `planner.py` | Plan request/response |

---

#### I) Alembic — `backend/alembic/`

| File | Role |
|------|------|
| `env.py` | Wire `DATABASE_URL` + `Base.metadata`; run online/offline migrations |
| `versions/0001_initial.py` | Create all base tables |
| `versions/0002_user_auth_profile.py` | Add `users.username/password_hash/…` + `payments.user_id` + backfill |
| `versions/0003_seed_demo_users.py` | Call `seed_users_from_csv(..., commit=False)` so demo account lands in Neon |

```powershell
cd c:\TheBus\backend
.\.venv\Scripts\activate
alembic upgrade head
```

---

#### J) Tests — `backend/tests/`

| File | Role |
|------|------|
| `conftest.py` | In-memory SQLite; `seeded` imports transit + **`seed_users_from_csv`**; `auth_headers` logs in using username/password **read from the same CSV** (not hardcoded in test asserts for the secret path) |
| `test_phase1_api.py` | Buses, journey/pay/ticket, login scoped to user |
| `test_phase1_gate.py` | SLA, current/past, CSV validation |

### 3.11 End-to-end flow: screen → API → Python (start to finish)

This section answers: **which screen am I on, which HTTP API fires, which Python files run.**  
Web UI code lives in `web/src/App.tsx` + `web/src/api.ts`. Backend always enters via `backend/app/main.py` → a **router** → a **service** → a **repository** → Neon.

#### Before any screen (one-time / daily setup — Python CLIs)

| Step | What you run | Python that runs | Result in DB |
|------|--------------|------------------|--------------|
| 1 | `alembic upgrade head` | `alembic/env.py` → `0001` / `0002` / `0003` | Tables + seed user from CSV |
| 2 | `python scripts/seed_users.py` (optional if 0003 already ran) | `scripts/seed_users.py` → `services/user_seed.py` → `passwords.hash_password` | Row in `users` with `password_hash` |
| 3 | `python scripts/import_transit.py --dir config/bengaluru` | `scripts/import_transit.py` → `services/config_import.py` | Stops, routes, buses, fares |
| 4 | `uvicorn app.main:app …` | `main.py` loads routers | API listening on `:8000` |
| 5 | `npm run dev` (Vite) | *(TypeScript, not Python)* | Web on `:5173` |

Open: **http://127.0.0.1:5173/login**

#### Master diagram (happy path)

```text
[Login screen] ─────────────────────────────────────────────► POST /auth/login
       │                                                         └─ auth.py → passwords.verify_password
       │                                                              → security.create_access_token
       ▼
[Home] load buses ──────────────────────────────────────────► GET /buses
       │                                                         └─ buses.py → transit.list_buses
       │  Load route ─────────────────────────────────────────► GET /buses/{code}/stops
       │                                                         └─ transit.bus_stops
       │  From change / auto context ─────────────────────────► GET /buses/{code}/context?boarding_stop_id=
       │                                                         └─ transit.bus_context
       │  Tap To (pay) ───────────────────────────────────────► POST /journeys
       │                                                         └─ journeys.py → JourneyService.create_single_leg
       │                                                              → razorpay_client.create_order
       │                                                              → Payment(user_id, journey_id)
       │         mock pay ────────────────────────────────────► POST /payments/confirm
       │         OR Razorpay Checkout then confirm                 └─ PaymentService.confirm → TicketService.issue
       ▼
[Ticket screen]  (ticket JSON from confirm; QR from qr_payload)
       │
       ├─ [My Tickets] Current / Past ────────────────────────► GET /tickets?scope=current|past
       │                                                         └─ tickets.py → TicketService.list_tickets
       └─ [Profile] ──────────────────────────────────────────► GET /auth/me
                                                                 └─ auth.py → UserRepository.get
```

#### Screen-by-screen detail

##### Screen 0 — Browser opens `/login` (`RequireAuth` redirect)

| | |
|--|--|
| **Web** | `App.tsx` → `<Login />` if no JWT in `localStorage` |
| **API** | none yet |
| **Python** | none yet |

##### Screen 1 — Login (`/login`)

| User action | Web (`api.ts`) | HTTP API | Python chain |
|-------------|----------------|----------|--------------|
| Click **Sign in** | `api.login(username, password)` | `POST /api/v1/auth/login` `{ username, password }` | `routers/auth.py` → `login()` → `UserRepository.get_by_username` → `passwords.verify_password(plain, user.password_hash)` → `security.create_access_token` |
| After token saved | `api.me()` | `GET /api/v1/auth/me` + `Authorization: Bearer` | `auth.py` → `me()` → `get_current_user_id` (`security.py`) → `UserRepository.get` |
| Success | `nav("/")` | — | — |

JWT is stored in `localStorage` (`thebus_access_token`). Every later booking/ticket call sends `Authorization: Bearer …`.

##### Screen 2 — Home booking (`/`)

| User action | Web | HTTP API | Python chain |
|-------------|-----|----------|--------------|
| Page load | `api.listBuses()` | `GET /api/v1/buses` | `routers/buses.py` → `TransitService.list_buses` → `repositories/transit.py` |
| Select bus / **Load route** | `api.busStops(code)` | `GET /api/v1/buses/{bus_code}/stops` | `buses.py` → `TransitService.bus_stops` |
| Auto / change **From** | `api.busContext(code, { boardingStopId })` | `GET /api/v1/buses/{bus_code}/context?boarding_stop_id=` | `buses.py` → `TransitService.bus_context` (fares via transit repo) |
| Tap a **To** fare | `api.createJourney({ bus_code, from_stop_id, to_stop_id })` | `POST /api/v1/journeys` | `routers/journeys.py` → `get_current_user_id` → `JourneyService.create_single_leg` → creates `Journey(user_id=…)` + `JourneyLeg` + `Payment(user_id=…, journey_id=…)` via `RazorpayClient.create_order` |
| Mock pay (`payment_mode=mock`) | `api.confirm(journey_id, order_id)` (client HMAC) | `POST /api/v1/payments/confirm` | `routers/payments.py` → `PaymentService.confirm` → `RazorpayClient.verify_payment_signature` → mark PAID → `TicketService.issue` (`_sign_qr`) |
| Real Razorpay | `openRazorpayCheckout` then `api.confirm(…, signature)` | same confirm | same `PaymentService.confirm` |
| Optional poll | `api.journeyStatus(id)` | `GET /api/v1/journeys/{id}` | `JourneyService.get_status` (owner check) |
| Success | `nav("/ticket", { state: ticket })` | — | — |

##### Screen 3 — Ticket QR (`/ticket`)

| | |
|--|--|
| **Web** | Shows `ticket_number`, amount, QR image from `qr_payload` (no new API required; data came from confirm) |
| **API** | Optional refresh: `GET /tickets/{id}` |
| **Python** | `tickets.py` → `TicketService.get_ticket` |

##### Screen 4 — My Tickets (`/tickets`)

| User action | Web | HTTP API | Python chain |
|-------------|-----|----------|--------------|
| Tab **Current** | `api.tickets("current")` | `GET /api/v1/tickets?scope=current` | `tickets.py` → `list_for_user` → **only the latest** ticket by `booked_at` |
| Tab **Past** | `api.tickets("past")` | `GET /api/v1/tickets?scope=past` | same list → **all** tickets for this user (purchase history), each with `booked_at` stamp |

##### Screen 5 — Profile (`/profile`)

| User action | Web | HTTP API | Python chain |
|-------------|-----|----------|--------------|
| Page load | `api.me()` | `GET /api/v1/auth/me` | `auth.py` → `UserRepository.get` |
| **Log out** | `clearSession()` → `/login` | none | none |

##### Optional — Plan trip (`/plan`)

| User action | Web | HTTP API | Python chain |
|-------------|-----|----------|--------------|
| Plan | `api.plan(origin, destination)` | `POST /api/v1/journeys/plan` | `journeys.py` → `PlannerService.plan` (`services/planner.py`) |
| Pay cumulative | `api.createPlanJourney` then `api.confirm` | `POST /journeys` (`source=plan`) + `POST /payments/confirm` | `JourneyService.create_from_plan` → same payment/ticket path |

#### Quick lookup table (UI event → API → primary `.py`)

| UI event | Method + path | Router | Service | Models touched |
|----------|---------------|--------|---------|----------------|
| Sign in | `POST /auth/login` | `auth.py` | `passwords` + `security` | `users` (read) |
| Profile | `GET /auth/me` | `auth.py` | — | `users` (read) |
| Bus dropdown | `GET /buses` | `buses.py` | `transit.py` | `buses`, `routes` |
| From list | `GET /buses/{code}/stops` | `buses.py` | `transit.py` | `route_stops`, `stops` |
| To + fares | `GET /buses/{code}/context` | `buses.py` | `transit.py` | `fares`, `stops` |
| Start pay | `POST /journeys` | `journeys.py` | `journey.py` + `razorpay_client.py` | `journeys`, `journey_legs`, `payments` |
| Finish pay | `POST /payments/confirm` | `payments.py` | `journey.PaymentService` | `payments`, `tickets`, `journeys.status` |
| Poll pay | `GET /journeys/{id}` | `journeys.py` | `journey.JourneyService` | `journeys`, `payments`, `tickets` |
| Ticket lists | `GET /tickets?scope=` | `tickets.py` | `journey.TicketService` | `tickets`⋈`journeys` |
| Plan | `POST /journeys/plan` | `journeys.py` | `planner.py` (+ `internal_planner.py` if Google fails) | Neon fares |

#### Same stack, one request (mental model)

```text
Browser (App.tsx)
   → fetch  http://127.0.0.1:8000/api/v1/...
      → main.py (CORS + router mount)
         → routers/*.py
            → services/*.py
               → repositories/*.py
                  → models/*.py  →  Neon Postgres
```

More API JSON shapes: **§11** · [04-api-contract.md](04-api-contract.md) · standalone copy of this flow: [SCREEN-TO-API-FLOW.md](SCREEN-TO-API-FLOW.md).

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
Allows the web app on `localhost:5173` **and** `127.0.0.1:5173` to call the API (browsers treat those as different origins — both must be in `CORS_ORIGINS`).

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

## 8. Webpage development (`web/`) — click → API (line by line)

This topic explains **how the website is built** and **exactly how a button click becomes an API call**.  
Companion copy: [WEBPAGE-DEVELOPMENT.md](WEBPAGE-DEVELOPMENT.md). Screen↔Python map: [SCREEN-TO-API-FLOW.md](SCREEN-TO-API-FLOW.md).

### 8.0 File map (what each web file does)

| File | Role |
|------|------|
| `web/index.html` | Shell page with empty `<div id="root">`; loads `/src/main.tsx` |
| `web/src/main.tsx` | Boots React, wraps app in `BrowserRouter`, imports CSS |
| `web/src/App.tsx` | **All pages** (Login, Home, Plan, Tickets, Ticket, Profile) + routes + bottom nav |
| `web/src/api.ts` | **All HTTP calls** — `fetch` to FastAPI; attaches JWT; exports `api.*` helpers |
| `web/src/styles.css` | Colors, layout, buttons, ticket stamp |
| `web/vite.config.ts` | Dev server port 5173 + PWA plugin |
| `web/package.json` | React, React Router, Vite scripts |

```powershell
cd c:\TheBus\web
npm install
npm run dev -- --host 127.0.0.1 --port 5173
# open http://127.0.0.1:5173/login   (API must be on :8000)
```

### 8.1 How a click becomes an API call (the golden path)

```text
User clicks a <button> / submits a <form>
        │
        ▼
App.tsx handler  e.g. onClick={() => pay(stopId)}  or  onSubmit={onSubmit}
        │
        ▼
await api.someMethod(...)     ← defined in api.ts
        │
        ▼
req("/path", { method, body })   ← private helper in api.ts
        │
        ▼
fetch("http://127.0.0.1:8000/api/v1" + path, {
        headers: { Content-Type, Authorization: Bearer <token> },
        ...
      })
        │
        ▼
FastAPI (Python) router → service → Neon
        │
        ▼
JSON response → App.tsx setState / navigate to next page
```

**There is no magic:** React event → your function → `api.ts` → browser `fetch` → Python.

### 8.2 Boot: `index.html` + `main.tsx`

**`index.html`**
- Creates `<div id="root"></div>` — React will paint inside this box.
- `<script type="module" src="/src/main.tsx">` starts the app (Vite serves it).

**`main.tsx` (conceptually line by line)**

| Line idea | Meaning |
|-----------|---------|
| `import { BrowserRouter }` | Enables URLs like `/login`, `/tickets` without full page reload |
| `import { App } from "./App"` | The real UI |
| `import "./styles.css"` | Global styles |
| `createRoot(...).render(...)` | Mount React into `#root` |
| `<BrowserRouter><App /></BrowserRouter>` | App can use `useNavigate`, `<Route>`, `<NavLink>` |

### 8.3 Shared HTTP layer: `api.ts` (read this first)

#### Base URL + session keys

```ts
const API = import.meta.env.VITE_API_BASE ?? "http://127.0.0.1:8000/api/v1";
const TOKEN_KEY = "thebus_access_token";
const PROFILE_KEY = "thebus_profile";
```

- Every request goes to `API + path` (e.g. `/buses` → `http://127.0.0.1:8000/api/v1/buses`).
- After login, JWT is saved in `localStorage` under `TOKEN_KEY`.

#### Session helpers

| Function | What it does |
|----------|--------------|
| `getAccessToken()` | Read JWT from `localStorage` |
| `setSession(token, profile)` | Save JWT + profile JSON |
| `clearSession()` | Logout (remove both keys) |
| `isLoggedIn()` | `true` if a token exists |

#### The one real network function: `req`

```ts
async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getAccessToken();
  const headers = { "Content-Type": "application/json", ... };
  if (token) headers.Authorization = `Bearer ${token}`;   // ← how login “sticks”
  const res = await fetch(`${API}${path}`, { ...init, headers });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}
```

| Step | Meaning |
|------|---------|
| Build headers | Always JSON; add Bearer if logged in |
| `fetch(...)` | Browser HTTP to FastAPI |
| `!res.ok` | 4xx/5xx → throw (App shows error) |
| `res.json()` | Parse body into TypeScript type `T` |

#### Public `api` object (what pages call)

| `api` method | HTTP | Triggered from |
|--------------|------|----------------|
| `login(user, pass)` | `POST /auth/login` | Login **Sign in** |
| `me()` | `GET /auth/me` | Login after success; Profile load |
| `listBuses()` | `GET /buses` | Home page load (`useEffect`) |
| `busStops(code)` | `GET /buses/{code}/stops` | **Load route** / bus change |
| `busContext(code, opts)` | `GET /buses/{code}/context?...` | After From chosen |
| `createJourney(body)` | `POST /journeys` | Tap a **To** fare button |
| `confirm(journey, order, …)` | `POST /payments/confirm` | Right after createJourney (mock or Razorpay) |
| `tickets(scope)` | `GET /tickets?scope=` | My Tickets tabs |
| `plan(...)` | `POST /journeys/plan` | Plan page button / deep link |
| `createPlanJourney(...)` | `POST /journeys` (source=plan) | Plan **Pay cumulative** |

`confirm` also builds a **mock HMAC** when Razorpay is not configured (`mockSignature` using Web Crypto), then POSTs that signature to the API.

### 8.4 Router shell: `App()` at bottom of `App.tsx`

| Piece | Meaning |
|-------|---------|
| `isLoggedIn()` | Decide whether to show bottom nav |
| `<Routes>` | URL → page component |
| `/login` → `<Login />` | Public |
| `/`, `/plan`, `/tickets`, `/ticket`, `/profile` | Wrapped in `<RequireAuth>` |
| `RequireAuth` | If no token → `<Navigate to="/login" />` |
| `<nav>` with `<NavLink>` | Bottom bar links (Home / Plan / Tickets / Profile) |

**NavLink does not call the API** — it only changes the URL; the page’s `useEffect` or buttons call `api.*`.

---

### 8.5 Page: Login (`/login`)

**UI:** username + password inputs, **Sign in** button (form submit).

| Code | What happens |
|------|----------------|
| `useState("")` for username/password | Controlled inputs — typing updates React state |
| `onChange={(e) => setUsername(e.target.value)}` | Every keystroke updates state |
| `<form onSubmit={onSubmit}>` | **Sign in** (`type="submit"`) fires `onSubmit` |
| `e.preventDefault()` | Stop browser full-page form POST |
| `await api.login(username, password)` | → `POST /api/v1/auth/login` → saves JWT |
| `await api.me()` | → `GET /api/v1/auth/me` with Bearer |
| `setSession(...)` | Refresh stored profile |
| `nav("/", { replace: true })` | Go to Home |

**Click chain:** Sign in → `onSubmit` → `api.login` → `req("/auth/login", { method:"POST", body })` → `fetch` → Python `auth.py`.

---

### 8.6 Page: Home (`/`) — book a ticket

**State variables**

| State | Purpose |
|-------|---------|
| `buses` | Dropdown options from API |
| `code` | Selected bus code |
| `stops` / `fromId` | From-stop picker |
| `ctx` | Context JSON (destinations + fares) |
| `loading` / `err` / `payHint` | UI feedback |

**A) Page load (no button) — `useEffect(() => { ... }, [])`**

```ts
api.listBuses().then((r) => { setBuses(r.buses); setCode(...); })
```

→ `GET /api/v1/buses` as soon as Home mounts.

**B) Bus dropdown / Load route button**

```tsx
<select onChange={(e) => { setCode(e.target.value); void loadBus(e.target.value); }}>
<button onClick={() => loadBus()}>Load route</button>
```

`loadBus` does:

1. `api.busStops(busCode)` → `GET /buses/{code}/stops`
2. `setStops(...)`
3. `api.busContext(busCode, { boardingStopId: first })` → `GET /buses/{code}/context?boarding_stop_id=`
4. `setCtx(...)` so **To** buttons appear

**C) From dropdown**

```tsx
<select onChange={(e) => void onFromChange(e.target.value)}>
```

`onFromChange` → `api.busContext(code, { boardingStopId: id })` again (new destinations).

**D) Tap a To fare (the pay button)**

```tsx
<button onClick={() => void pay(d.stop.id)}>
  <span>{d.stop.name}</span><span>{d.amount_display}</span>
</button>
```

`pay(toId)` line-by-line:

| Step | Code | API |
|------|------|-----|
| 1 | `api.createJourney({ bus_code, from_stop_id, to_stop_id })` | `POST /journeys` |
| 2a | if `payment_mode === "razorpay"` → `openRazorpayCheckout(...)` | (Checkout.js UI) |
| 2b | then `api.confirm(journey_id, orderId, { paymentId, signature })` | `POST /payments/confirm` |
| 3 | else mock: `api.confirm(journey_id, order_id)` | `POST /payments/confirm` (mock HMAC) |
| 4 | `nav("/ticket", { state: t })` | no API — pass ticket JSON to next page |

---

### 8.7 Page: Ticket QR (`/ticket`)

| Piece | Meaning |
|-------|---------|
| `useLocation().state` | Ticket object passed from `pay()` / Plan checkout |
| `sessionStorage` | Backup if you refresh |
| `ticketQrImageUrl(qr_payload)` | Builds QR image URL (external QR server) |
| `formatPurchasedAt(booked_at)` | Purchase date/time stamp |
| **No button API** | Data already arrived from confirm |

---

### 8.8 Page: My Tickets (`/tickets`)

| Code | What happens |
|------|----------------|
| `useState("current" \| "past")` | Which tab |
| `useEffect(..., [tab])` | When tab changes → fetch |
| `api.tickets(tab)` | `GET /tickets?scope=current` or `past` |
| Current / Past buttons | `onClick={() => setTab("current")}` — **only changes state**; `useEffect` triggers the API |
| Render cards | `ticket_number`, amount, status, **Purchased** stamp |

**Current** = latest purchase only · **Past** = all purchases (backend rule).

---

### 8.9 Page: Profile (`/profile`)

| Code | API |
|------|-----|
| `useEffect` → `api.me()` | `GET /auth/me` |
| **Log out** `onClick={logout}` | **No API** — `clearSession()` + `nav("/login")` |

---

### 8.10 Page: Plan (`/plan`)

| Code | API |
|------|-----|
| Deep link `?from=lat,lng&to=lat,lng` in `useEffect` | `POST /journeys/plan` via `api.plan` |
| Button **Plan Majestic → Electronic City** → `runDefault()` | same `api.plan` |
| **Pay cumulative** → `checkout()` | `api.createPlanJourney` → `POST /journeys` then `api.confirm` → `POST /payments/confirm` → navigate `/ticket` |

---

### 8.11 Cheat sheet: button / event → API

| Page | User action | Handler in `App.tsx` | `api.ts` call | HTTP |
|------|-------------|----------------------|---------------|------|
| Login | Sign in | `onSubmit` | `login` + `me` | `POST /auth/login`, `GET /auth/me` |
| Home | (auto) open page | `useEffect` | `listBuses` | `GET /buses` |
| Home | Load route / change bus | `loadBus` | `busStops` + `busContext` | `GET .../stops`, `GET .../context` |
| Home | Change From | `onFromChange` | `busContext` | `GET .../context` |
| Home | Tap To fare | `pay` | `createJourney` + `confirm` | `POST /journeys`, `POST /payments/confirm` |
| Tickets | Current / Past | `setTab` → `useEffect` | `tickets(scope)` | `GET /tickets?scope=` |
| Profile | (auto) open | `useEffect` | `me` | `GET /auth/me` |
| Profile | Log out | `logout` | — | — |
| Plan | Plan button | `runDefault` | `plan` | `POST /journeys/plan` |
| Plan | Pay cumulative | `checkout` | `createPlanJourney` + `confirm` | `POST /journeys`, `POST /payments/confirm` |

### 8.12 Styles (`styles.css`)

Not APIs — visual only: green theme, `.shell` width, `.nav` bottom bar, `.card`, `.fare-btn`, `.ticket-stamp`, `.ticket-qr`.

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

### 9.5 Load / refresh demo data into Neon (CSV import)

After editing files under `config\bengaluru\` (multi-bus demo: DEMO001–DEMO005, routes `335E` + `201A`), push them into Neon:

```powershell
cd c:\TheBus
.\backend\.venv\Scripts\activate
$env:PYTHONPATH="c:\TheBus\backend"
python scripts\import_transit.py --dir config\bengaluru
```

Expect something like:

```text
{'config_version': N, 'row_counts': {'stops': 10, 'routes': 2, 'route_stops': 15, 'buses': 5, 'fares': 55, 'route_aliases': 4}}
```

Re-run anytime you change CSVs. Tables must already exist (`alembic upgrade head`).

Prototype booking UI: **bus code dropdown → From → To** (no GPS). Lat/lng stay in the DB for future Maps.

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
| Route stops | http://127.0.0.1:8000/api/v1/buses/DEMO001/stops |

### 9.7 Daily shortcut (after one-time setup)

```powershell
cd c:\TheBus\backend
.\.venv\Scripts\activate
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Only re-run `alembic` / `import_transit` if you wiped Neon or changed CSVs.

### 9.8 Run the Web UI (open / “login” URL)

API must already be on `:8000`.

```powershell
cd c:\TheBus\web
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

| Step | Action |
|------|--------|
| Open | **http://127.0.0.1:5173** (or http://localhost:5173) |
| Auth | No password — demo user is auto-created by the API |
| Book | Bus dropdown → From → To → Pay → ticket QR |

Optional: `$env:VITE_API_BASE="http://127.0.0.1:8000/api/v1"` before `npm run dev`.

If the bus list shows `Failed to fetch`, check CORS (`CORS_ORIGINS` must include both localhost and 127.0.0.1) and restart uvicorn — see §14.

### 9.9 Run the Android UI

API must be on `:8000`. Emulator reaches the host via `10.0.2.2`.

```powershell
cd c:\TheBus\android
# First time: copy local.properties.example → local.properties (set sdk.dir)
.\gradlew :app:installDebug
# Or open the android/ folder in Android Studio → Run
```

- Emulator: `BuildConfig.API_BASE_URL` is already `http://10.0.2.2:8000/api/v1/`
- Physical phone: change `API_BASE_URL` in `android/app/build.gradle.kts` to your PC’s LAN IP (e.g. `http://192.168.1.10:8000/api/v1/`) and ensure same Wi‑Fi

Same flow as Web: bus code → From dropdown → To fare → mock pay.

### 9.10 Automated tests (no Bruno / no Neon needed)

```powershell
cd c:\TheBus\backend
.\.venv\Scripts\activate
pytest -q
```

Tests use **in-memory SQLite** and mock Razorpay.

### 9.11 Razorpay — mock vs real test-mode payments

| Mode | When | What happens |
|------|------|----------------|
| **Mock (default)** | `RAZORPAY_KEY_SECRET=replace_me` in `.env` | Orders like `order_mock_…`; Web/Android compute HMAC locally; no Razorpay account needed |
| **Razorpay Test** | Real `rzp_test_…` key id + secret in `.env` | Server creates real test orders; use Checkout.js / Android SDK; pay with Razorpay test cards/UPI |

**Stay on mock** until From/To booking works. Then for gateway testing:

1. Razorpay Dashboard → **Test mode** → API Keys → copy Key Id + Key Secret  
2. Put in `.env` and `backend\.env`:

```env
RAZORPAY_KEY_ID=rzp_test_xxxxxxxx
RAZORPAY_KEY_SECRET=your_test_secret_not_replace_me
RAZORPAY_WEBHOOK_SECRET=whsec_optional_for_webhooks
```

3. Restart `uvicorn`  
4. Wire Checkout (follow-up coding slice):
   - **Web:** Razorpay Checkout.js with `order_id` + `razorpay_key_id` from `POST /journeys`, then `POST /payments/confirm` with the callback signature  
   - **Android:** Razorpay Android SDK, same confirm call  
5. Amount always comes from DB (`journey.total_amount_paise`), never from the client  
6. Do **not** put live (`rzp_live_`) keys in the prototype

Until Checkout is wired in your env, Bruno can still confirm with the mock HMAC helper from §10.

---

## 11. Complete API catalog (params, responses, Python owners)

Base URL (local): `http://127.0.0.1:8000`  
API prefix: `/api/v1` (except `GET /health`)  
Auth: `Authorization: Bearer <jwt>` optional. If omitted, `get_current_user_id` in `backend/app/core/security.py` auto-provisions phone=`demo`.

### Layer map (how a request is processed)

```text
HTTP → routers/*.py  →  services/*.py  →  repositories/*.py  →  Neon Postgres
              ↑                    ↑
         schemas/*.py         models/*.py
```

| Layer | Folder | Job |
|-------|--------|-----|
| Router | `backend/app/routers/` | Path, query/body validation, call service |
| Schema | `backend/app/schemas/` | Request/response Pydantic shapes |
| Service | `backend/app/services/` | Business logic (fares, pay, ticket) |
| Repository | `backend/app/repositories/` | SQLAlchemy queries |
| Settings | `backend/app/core/settings.py` | Env vars (`DATABASE_URL`, Razorpay, CORS) |
| Entry | `backend/app/main.py` | Mounts routers + CORS |

### Ops cheat sheet

**Load / refresh CSVs into Neon**

```powershell
cd c:\TheBus
.\backend\.venv\Scripts\activate
$env:PYTHONPATH="c:\TheBus\backend"
python scripts\import_transit.py --dir config\bengaluru
```

**Restart API server**

```powershell
cd c:\TheBus\backend
.\.venv\Scripts\activate
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**Open web after API is up:** http://127.0.0.1:5173

---

### Endpoint index

| Method | Path | Router file | Service (processing) | Schema |
|--------|------|-------------|----------------------|--------|
| GET | `/health` | `main.py` | inline | — |
| POST | `/api/v1/auth/token` | `routers/auth.py` | `repositories/users.py` + `core/security.py` | inline in auth.py |
| POST | `/api/v1/auth/login` | `routers/auth.py` | DB `users.password_hash` via `verify_password` | `LoginRequest` |
| GET | `/api/v1/auth/me` | `routers/auth.py` | `UserRepository.get` | `ProfileResponse` |
| GET | `/api/v1/buses` | `routers/buses.py` | `services/transit.py` → `TransitService.list_buses` | `schemas/transit.py` |
| GET | `/api/v1/buses/{bus_code}/stops` | `routers/buses.py` | `TransitService.bus_stops` | `schemas/transit.py` |
| GET | `/api/v1/buses/{bus_code}/context` | `routers/buses.py` | `TransitService.bus_context` | `schemas/transit.py` |
| POST | `/api/v1/journeys/plan` | `routers/journeys.py` | `services/planner.py` → `PlannerService.plan` | `schemas/planner.py` |
| POST | `/api/v1/journeys` | `routers/journeys.py` | `services/journey.py` → `JourneyService` (+ `razorpay_client.py`) | `schemas/journey.py` |
| GET | `/api/v1/journeys/{journey_id}` | `routers/journeys.py` | `JourneyService.get_status` | `schemas/journey.py` |
| POST | `/api/v1/payments/confirm` | `routers/payments.py` | `PaymentService.confirm` | `schemas/journey.py` + `schemas/ticket.py` |
| POST | `/api/v1/payments/webhook` | `routers/payments.py` | `PaymentService.handle_webhook` | raw JSON |
| GET | `/api/v1/tickets` | `routers/tickets.py` | `TicketService.list_tickets` | `schemas/ticket.py` |
| GET | `/api/v1/tickets/{ticket_id}` | `routers/tickets.py` | `TicketService.get_ticket` | `schemas/ticket.py` |
| POST | `/api/v1/admin/config/import` | `routers/admin.py` | `services/config_import.py` → `ConfigImportService.import_dir` | inline |

CLI import (same service, no HTTP): `scripts/import_transit.py` → `ConfigImportService`.

---

### 11.1 `GET /health`

| | |
|--|--|
| **File** | `backend/app/main.py` → `health()` |
| **Params** | none |
| **Response** | `{ "status": "ok" }` |

---

### 11.2 `POST /api/v1/auth/token`

| | |
|--|--|
| **Router** | `backend/app/routers/auth.py` → `issue_token` |
| **Processing** | `UserRepository.get_or_create_by_phone` (`repositories/users.py`); JWT via `create_access_token` (`core/security.py`) |
| **Body** | `{ "phone": "demo" }` (`phone` optional, default `"demo"`) |
| **Response** | `{ "access_token": "<jwt>", "token_type": "bearer", "user_id": "<uuid>", "username?", "display_name?" }` |

### 11.2b `POST /api/v1/auth/login` (web login page)

| | |
|--|--|
| **Router** | `routers/auth.py` → `login` |
| **Processing** | `get_by_username` → `verify_password(password, user.password_hash)` from DB → JWT |
| **Body** | `{ "username": "<from users table>", "password": "<plain>" }` |
| **Seed** | `config/demo_users.csv` → `scripts/seed_users.py` / Alembic `0003_seed_users` |
| **Response** | same as token response |

### 11.2c `GET /api/v1/auth/me`

| | |
|--|--|
| **Router** | `routers/auth.py` → `me` |
| **Auth** | Bearer (or auto-demo) |
| **Response** | `{ "user_id", "username", "display_name", "email", "phone", "bio", "created_at" }` |

### 11.3 `GET /api/v1/buses`

Home **bus code dropdown**.

| | |
|--|--|
| **Router** | `routers/buses.py` → `list_buses` |
| **Processing** | `services/transit.py` → `TransitService.list_buses` · data via `repositories/transit.py` |
| **Params** | none |
| **Response** | |

```json
{
  "buses": [
    {
      "bus_code": "DEMO001",
      "route": { "code": "335E", "name": "Majestic - Electronic City" }
    }
  ]
}
```

---

### 11.4 `GET /api/v1/buses/{bus_code}/stops`

**From-stop** picker (all stops on that bus’s route).

| | |
|--|--|
| **Router** | `routers/buses.py` → `get_bus_stops` |
| **Processing** | `TransitService.bus_stops` |
| **Path** | `bus_code` e.g. `DEMO001` |
| **Response** | `{ "bus_code", "route": { "code", "name" }, "stops": [ { "id", "code", "name", "sequence", "lat?", "lng?" } ], "config_version" }` |

---

### 11.5 `GET /api/v1/buses/{bus_code}/context`

After **From** is chosen — returns boarding stop + payable **To** destinations.

| | |
|--|--|
| **Router** | `routers/buses.py` → `get_bus_context` |
| **Processing** | `TransitService.bus_context` (fares from DB) |
| **Path** | `bus_code` |
| **Query** | `boarding_stop_id` (UUID, preferred) · or `lat` + `lng` (optional GPS) |
| **Response** | `{ "bus_code", "route", "boarding_stop", "destinations": [ { "stop", "amount_paise", "amount_display" } ], "route_stops": [...], "config_version", "distance_to_boarding_m?" }` |

---

### 11.6 `POST /api/v1/journeys/plan`

Phase 2 multi-leg plan via **real Google Routes TRANSIT** (`GOOGLE_ROUTES_API_KEY` required). Pytest stubs Google with `tests/fixtures/google_transit_steps.json`.

| | |
|--|--|
| **Router** | `routers/journeys.py` → `plan_journey` |
| **Processing** | `services/planner.py` → `PlannerService.plan` + `GoogleRoutesClient` |
| **Body** | `{ "origin": { "lat", "lng" }, "destination": { "lat", "lng" }, "departure_time?": "RFC3339" }` |
| **Response** | `{ "planner_engine", "legs": [...], "total_amount_paise", "amount_display", "payable", "unpriced_bus_legs": [] }` |
| **Docs** | [GOOGLE-ROUTES-API-INTEGRATION.md](GOOGLE-ROUTES-API-INTEGRATION.md) |

---

### 11.7 `POST /api/v1/journeys`

Create journey + payment order (tap **To** / Pay).

| | |
|--|--|
| **Router** | `routers/journeys.py` → `create_journey` |
| **Processing** | `JourneyService.create_single_leg` or `create_from_plan` (`services/journey.py`); order via `services/razorpay_client.py` → `RazorpayClient` |
| **Auth** | optional Bearer (else demo user) |
| **Body (NFC / bus booking)** | `{ "source": "nfc", "bus_code": "DEMO001", "from_stop_id": "<uuid>", "to_stop_id": "<uuid>" }` |
| **Body (plan)** | `{ "source": "plan", "legs": [ PlanLegIn… ], "total_amount_paise": 2500 }` |
| **Response** | `{ "journey_id", "order_id", "amount_paise", "razorpay_key_id", "status", "payment_mode": "mock"|"razorpay" }` |

---

### 11.8 `GET /api/v1/journeys/{journey_id}`

Poll after Checkout / pay QR / webhook.

| | |
|--|--|
| **Router** | `routers/journeys.py` → `get_journey_status` |
| **Processing** | `JourneyService.get_status` |
| **Path** | `journey_id` (UUID) |
| **Response** | `{ "journey_id", "status", "amount_paise", "order_id?", "payment_status?", "ticket_id?", "ticket?": { "id", "ticket_number", "amount_display", "qr_payload", "status" } }` |

---

### 11.9 `POST /api/v1/payments/confirm`

Verify signature and **issue ticket** (happy path).

| | |
|--|--|
| **Router** | `routers/payments.py` → `confirm_payment` |
| **Processing** | `PaymentService.confirm` (`services/journey.py`) + HMAC/Razorpay verify in `razorpay_client.py` |
| **Body** | `{ "journey_id", "razorpay_order_id", "razorpay_payment_id", "razorpay_signature" }` |
| **Response** | Full ticket (`schemas/ticket.py` → `TicketOut`): `id`, `journey_id`, `ticket_number`, `total_amount_paise`, `amount_display`, `qr_payload`, `status`, `booked_at`, `valid_until`, `legs[]` |
| **Header out** | `X-TheBus-Confirm-Ms` (latency) |

---

### 11.10 `POST /api/v1/payments/webhook`

Razorpay backup when confirm never runs.

| | |
|--|--|
| **Router** | `routers/payments.py` → `payment_webhook` |
| **Processing** | `PaymentService.handle_webhook` |
| **Headers** | `X-Razorpay-Signature` |
| **Body** | Raw Razorpay JSON (`payment.captured`, …) |
| **Response** | `{ "status": "issued" | "ok" | … }` |

---

### 11.11 `GET /api/v1/tickets?scope=`

| | |
|--|--|
| **Router** | `routers/tickets.py` → `list_tickets` |
| **Processing** | `TicketService.list_tickets` → `TicketRepository.list_for_user` |
| **Query** | `scope=current` → **only the user's latest purchase** (max 1) · `scope=past` → **all purchases** for that user |
| **Response** | `TicketOut[]` including `booked_at` (purchase date/time stamp) and `valid_until` |

---

### 11.12 `GET /api/v1/tickets/{ticket_id}`

| | |
|--|--|
| **Router** | `routers/tickets.py` → `get_ticket` |
| **Processing** | `TicketService.get_ticket` |
| **Response** | one `TicketOut` |

---

### 11.13 `POST /api/v1/admin/config/import`

| | |
|--|--|
| **Router** | `routers/admin.py` → `import_config` |
| **Processing** | `ConfigImportService.import_dir` (`services/config_import.py`) |
| **Header** | `X-Admin-Key: <ADMIN_API_KEY>` (default `dev-admin-key`) |
| **Body** | `{ "directory": "config/bengaluru" }` |
| **Response** | `{ "config_version", "row_counts": { "stops", "routes", … } }` |

---

### Happy path (UI ↔ API)

1. `GET /buses` → customer picks **bus code** (DEMO001…DEMO005)  
2. `GET /buses/{code}/stops` → pick **From**  
3. `GET /buses/{code}/context?boarding_stop_id=` → pick **To** (fare)  
4. `POST /journeys` → if `payment_mode=razorpay`, open Checkout (**UPI QR**); if `mock`, client HMAC + confirm  
5. `POST /payments/confirm` (or webhook) → ticket issued  
6. Show **ticket QR** from `qr_payload` (optional poll `GET /journeys/{id}`)

### Sample buses after import

| Code | Route |
|------|-------|
| DEMO001–DEMO003 | 335E Majestic → Electronic City (10 stops) |
| DEMO004–DEMO005 | 201A Majestic → Silk Board Express (5 stops) |

Same detail (copy-paste for clients): [04-api-contract.md](04-api-contract.md).

---

## 12. Activate Razorpay payment gateway (test → live)

### Flow

```text
Create journey → Razorpay Checkout (pay QR / UPI / card)
  → success signature OR webhook payment.captured
  → POST confirm / webhook handler issues ticket
  → UI shows ticket QR
```

### A) Test mode (do this first — no real money)

1. Create account at https://razorpay.com → Dashboard  
2. Ensure **Test Mode** is ON → **API Keys** → Generate Key Id + Key Secret  
3. Put in `c:\TheBus\.env` **and** `c:\TheBus\backend\.env`:

```env
RAZORPAY_KEY_ID=rzp_test_xxxxxxxx
RAZORPAY_KEY_SECRET=your_test_secret_not_replace_me
RAZORPAY_WEBHOOK_SECRET=replace_me
```

4. Restart uvicorn (§11 ops)  
5. Web: pay → Checkout opens (scan UPI QR or use [test cards](https://razorpay.com/docs/payments/payments/test-card-upi-details/)) → confirm → **ticket QR**  
6. Android: same with Razorpay Checkout SDK when `payment_mode=razorpay`  

If `RAZORPAY_KEY_SECRET=replace_me`, app stays on **mock** (no Checkout).

### B) Live mode (money to your bank account)

1. Complete Razorpay **KYC / activation** (business details, PAN, bank account)  
2. Wait until **Live** is approved  
3. Dashboard → **Live Mode** → create Live API keys (`rzp_live_…`)  
4. Replace env keys (never commit `.env`)  
5. Expose API on **public HTTPS** (deploy or ngrok)  
6. Razorpay Webhooks → URL `https://YOUR_HOST/api/v1/payments/webhook` · event `payment.captured` · copy webhook secret → `RAZORPAY_WEBHOOK_SECRET`  
7. Restart server · settlements go to the bank account linked in Razorpay  

### C) Rules

- Amount always from DB (`journey.total_amount_paise`)  
- Never put Key Secret in Web/Android  
- Ticket QR ≠ payment QR: payment QR is Checkout; ticket QR is issued after confirm  

---

## 13. Testing the API in Bruno (step by step)

[Bruno](https://www.usebruno.com/) is like Postman: you send HTTP requests and inspect JSON.

**Before Bruno:** API must be running (§9.6). Auth can stay **No Auth** (API auto-uses the `demo` user).

### 10.0 Quick Bruno checklist

| # | Method | URL | Expect |
|---|--------|-----|--------|
| 0 | GET | `http://127.0.0.1:8000/health` | `{"status":"ok"}` |
| 1 | GET | `http://127.0.0.1:8000/api/v1/buses` | DEMO001…DEMO005 dropdown list |
| 2 | GET | `http://127.0.0.1:8000/api/v1/buses/DEMO001/stops` | From stops |
| 3 | GET | `http://127.0.0.1:8000/api/v1/buses/DEMO001/context?boarding_stop_id=<from-uuid>` | destinations + fares |
| 4 | POST | `http://127.0.0.1:8000/api/v1/journeys` | journey + order + `payment_mode` |
| 5 | GET | `http://127.0.0.1:8000/api/v1/journeys/<id>` | poll until ticket |
| 6 | POST | `http://127.0.0.1:8000/api/v1/payments/confirm` | ticket + QR payload |
| 7 | GET | `http://127.0.0.1:8000/api/v1/tickets?scope=current` | current tickets |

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

### 10.3 Request 1 — List route stops (From picker)

| Field | Value |
|-------|-------|
| Method | GET |
| URL | `{{baseUrl}}/api/v1/buses/{{busCode}}/stops` |
| Auth | No Auth |

Expect 10 stops. Copy a stop `id` → `fromStopId`.

### 10.3b Request 1b — Bus context for chosen From

| Field | Value |
|-------|-------|
| Method | GET |
| URL | `{{baseUrl}}/api/v1/buses/{{busCode}}/context?boarding_stop_id={{fromStopId}}` |
| Auth | No Auth |

Expect JSON like:

```json
{
  "bus_code": "DEMO001",
  "boarding_stop": { "id": "...", "code": "MAJESTIC", "name": "..." },
  "route_stops": [ /* all 10 */ ],
  "destinations": [
    { "stop": { "id": "...", "code": "SILK" }, "amount_paise": 2200, "amount_display": "₹22" },
    { "stop": { "id": "...", "code": "ECITY" }, "amount_paise": 4000, "amount_display": "₹40" }
  ]
}
```

**Copy:**

- last destination `stop.id` → `toStopId` (Electronic City)

This proves: **Bruno → FastAPI → Neon** with From/To (no GPS).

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

## 14. Seed data cheat sheet

Bus codes for demos: **`DEMO001`–`DEMO005`**. Primary: **`DEMO001`** (route **335E**).

| From | To | Fare (example) |
|------|----|----------------|
| Majestic | Silk Board | ₹15 |
| Majestic | Electronic City | ₹25 |
| Silk Board | Electronic City | ₹20 |

GPS near Majestic: `lat=12.9767`, `lng=77.5713`  
GPS near Silk Board: `lat=12.9177`, `lng=77.6238`

More rows: `config/bengaluru/SAMPLE-DATA.md`.

---

## 15. Mental model — one journey, one payment, one ticket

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

## 16. Where to read next in this repo

| Doc | Topic |
|-----|-------|
| [01-vision-and-scope.md](01-vision-and-scope.md) | Product principles |
| [03-lld-phase1.md](03-lld-phase1.md) | Schema + NFC + payment LLD |
| [GOOGLE-ROUTES-API-INTEGRATION.md](GOOGLE-ROUTES-API-INTEGRATION.md) | **Phase 2** — Routes API inputs, response → bus codes/stops, pricing, file map |
| [03-lld-phase2.md](03-lld-phase2.md) | Google plan + multi-leg LLD |
| [LEARNING-GUIDE.md](LEARNING-GUIDE.md) §19 | Phase 2 learning notes (plan → approve pay) |
| [BEGINNER-PYTHON-FASTAPI-GUIDE.md](BEGINNER-PYTHON-FASTAPI-GUIDE.md) | **Start here if new to Python/FastAPI/DB/UI** — line-by-line + screens |
| [LEARNING-GUIDE.md](LEARNING-GUIDE.md) §8 | **Webpage development** — button click → `api.ts` → HTTP |
| [WEBPAGE-DEVELOPMENT.md](WEBPAGE-DEVELOPMENT.md) | Short website click→API map |
| [LEARNING-GUIDE.md](LEARNING-GUIDE.md) §3.10 | **Every Python file / function** |
| [LEARNING-GUIDE.md](LEARNING-GUIDE.md) §3.11 | **Screen → API → Python** (login → ticket) |
| [SCREEN-TO-API-FLOW.md](SCREEN-TO-API-FLOW.md) | Same end-to-end flow (short standalone) |
| [04-api-contract.md](04-api-contract.md) | **Full API params / responses / Python owners** |
| [05-security-payments.md](05-security-payments.md) | Payment security |
| [NEON-SETUP.md](NEON-SETUP.md) | Neon `DATABASE_URL` |
| [demo-phase1.md](demo-phase1.md) | Manual demo + web URL |
| [ado-user-stories.md](ado-user-stories.md) | Day-by-day user stories |
| [../web/README.md](../web/README.md) | Web open URL + run commands |

---

## 17. Common beginner mistakes

| Mistake | Fix |
|---------|-----|
| API 500 / DB connection error | Check `DATABASE_URL` in `.env` (Neon URL + `postgresql+psycopg://` + `sslmode=require`); see [NEON-SETUP.md](NEON-SETUP.md) |
| Empty destinations / empty bus dropdown | Run CSV import; use `DEMO001`…`DEMO005`; restart API |
| Confirm 400 bad signature | Recompute HMAC with exact `order_id` and `payment_id` and key `replace_me` |
| Web blocked by CORS / `Failed to fetch` | Allow both `http://localhost:5173` **and** `http://127.0.0.1:5173` in `CORS_ORIGINS` (browsers treat them as different origins). Restart uvicorn after changing `.env`. |
| Android cannot reach API | Use `10.0.2.2` on emulator, not `127.0.0.1` |
| Editing models but DB unchanged | Run a new Alembic migration / `alembic upgrade head` |
| Plan 503 / missing key | Set `GOOGLE_ROUTES_API_KEY` in `.env` + `backend/.env`; enable Routes API in Cloud Console; see [GOOGLE-ROUTES-API-INTEGRATION.md](GOOGLE-ROUTES-API-INTEGRATION.md) |
| Plan `payable: false` | Google path OK but Neon missing fare/alias/stop — check `unpriced_bus_legs` + `google_line_name` |

---

## 18. One-sentence recap

The agent built a **local FastAPI ticketing backend** (multi-bus CSVs, mock/real Razorpay, journey poll), plus **Android** and **Web** clients that call the same `/api/v1` — open **http://127.0.0.1:5173** after starting uvicorn, and walk pay→ticket in the UI or Bruno.

---

## 19. Phase 2 learning notes — Google Transit → price → Approve & pay

### Idea in one paragraph

Google answers **“which buses and stops get me from A to B?”** (when the Routes key works).  
If Google is down or you have no key, **`InternalPlanner`** builds a path from Neon `route_stops` + `fares` instead (`planner_engine: "internal"`).  
Among every feasible multi-leg combination (up to `PLANNER_MAX_TRANSFERS`), TheBus **always picks the lowest total fare**, then shows a cumulative total for **Approve & pay**.

### Seed network (10 routes)

See [`config/bengaluru/SAMPLE-DATA.md`](../config/bengaluru/SAMPLE-DATA.md): `335E`, `201A`, `500D`, `500DR`, `356C`, `V335E`, `43`, `43R`, `MF1`, `G4` — hubs at **Silk Board**, **Hebbal**, **Marathahalli**, **Majestic**.

| Demo OD | Typical legs |
|---------|----------------|
| Majestic → EC | 1 × `335E` |
| Banashankari → EC | 2 (via Silk) |
| **Yelahanka → EC** | **3–4** (e.g. `43R` → `500DR` → `335E`) |

Regenerate fares: `python scripts/generate_bengaluru_fares.py` then `python scripts/import_transit.py --dir config/bengaluru`.

### Click path (web) — Plan screen → scripts

1. Login → nav **Plan** → http://127.0.0.1:5173/plan  
2. Button **Plan Majestic → Electronic City** (or deep link `?from=lat,lng&to=lat,lng`)  
   - `App.tsx` `runDefault` / `useEffect` → `api.plan` (`web/src/api.ts`)  
   - `POST /api/v1/journeys/plan` → `routers/journeys.py` → `PlannerService.plan`  
   - Tries Google (`GoogleRoutesClient`); on failure → `InternalPlanner.plan` (**cheapest** path)  
3. UI lists each BUS ₹ + WALK ₹0 + **Total** (`planner_engine` = `google` \| `internal`)  
4. **Approve & pay** → `approveAndPay` → `api.createPlanJourney` → `JourneyService.create_from_plan` (server reprice) → `api.confirm` → Ticket screen  

### Screen → API → Python (Plan path)

| Screen / click | Trigger in code | HTTP | Python |
|----------------|-----------------|------|--------|
| Plan page load (deep link) | `PlanPage` `useEffect` | `POST /journeys/plan` | `planner.py` → optional `internal_planner.py` |
| Plan Majestic→EC | `runDefault` | same | same |
| Approve & pay | `approveAndPay` | `POST /journeys` + `POST /payments/confirm` | `journey.create_from_plan` → `PaymentService.confirm` → `TicketService.issue` |

Full screen catalog: [SCREEN-TO-API-FLOW.md](SCREEN-TO-API-FLOW.md) · webpage buttons: [WEBPAGE-DEVELOPMENT.md](WEBPAGE-DEVELOPMENT.md).

### Python you should open

| File | Why |
|------|-----|
| `backend/app/services/planner.py` | Google first; on 503/409 → internal |
| `backend/app/services/internal_planner.py` | Same-route or common-stop loop; **min fare** wins |
| `backend/app/services/journey.py` → `create_from_plan` | Server reprice before payment |
| `scripts/generate_bengaluru_fares.py` | Rebuild `fares.csv` from hop distances |
| `config/bengaluru/*` | 10 routes, stops, buses, aliases |

### Env

```env
GOOGLE_ROUTES_API_KEY=...   # preferred; empty/fail → internal
PLANNER_MAX_TRANSFERS=4     # allow 3–4 BUS legs
BOARDING_RADIUS_METERS=200
```

### Internal planner rules

1. Snap From/To to nearest Neon stops.  
2. Explore route combinations (direct + transfers at **common stops**).  
3. **Choose the combination with the lowest total `fares` sum** (tie-break: fewer transfers).  
4. `payable: false` if any BUS leg has no fare row.
