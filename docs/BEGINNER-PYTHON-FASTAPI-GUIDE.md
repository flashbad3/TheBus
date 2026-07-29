# Beginner guide: Python + FastAPI + DB + Website (TheBus)

**Audience:** You are new to Python, FastAPI, databases, and connecting APIs to a UI.  
**Goal:** After studying this file you understand *why each `.py` file exists*, *what imports mean*, *how a button on the website reaches the database*, and how to build a similar app yourself.

**Related docs (optional later):**
- [LEARNING-GUIDE.md](LEARNING-GUIDE.md) — project overview, §3.10 Python catalog, §8 webpage
- [WEBPAGE-DEVELOPMENT.md](WEBPAGE-DEVELOPMENT.md) — website click → `fetch`
- [SCREEN-TO-API-FLOW.md](SCREEN-TO-API-FLOW.md) — screen → API → Python map
- [04-api-contract.md](04-api-contract.md) — API request/response shapes

---

## Table of contents

1. [Big picture (one diagram)](#1-big-picture-one-diagram)
2. [Words you need (5 minutes)](#2-words-you-need-5-minutes)
3. [How to read Python in this project](#3-how-to-read-python-in-this-project)
4. [Study order of all `.py` files](#4-study-order-of-all-py-files)
5. [Part A — Core (settings, DB, passwords, JWT)](#5-part-a--core)
6. [Part B — Models (tables)](#6-part-b--models-tables)
7. [Part C — Repositories (SQL helpers)](#7-part-c--repositories)
8. [Part D — Services (business rules)](#8-part-d--services)
9. [Part E — Schemas (JSON shapes)](#9-part-e--schemas)
10. [Part F — Routers (HTTP endpoints)](#10-part-f--routers)
11. [Part G — App entry `main.py`](#11-part-g--app-entry-mainpy)
12. [Part H — CLI scripts](#12-part-h--cli-scripts)
13. [Part I — Alembic & tests (short)](#13-part-i--alembic--tests-short)
14. [Screen by screen: UI → API → Python](#14-screen-by-screen-ui--api--python)
15. [Build your own app next time (checklist)](#15-build-your-own-app-next-time-checklist)

---

## 1. Big picture (one diagram)

```text
┌─────────────────────┐
│  Website (React)    │  web/src/App.tsx  buttons
│  http://…:5173      │  web/src/api.ts   fetch()
└──────────┬──────────┘
           │  HTTP JSON  (Authorization: Bearer <jwt>)
           ▼
┌─────────────────────┐
│  FastAPI (Python)   │  backend/app/main.py
│  http://…:8000      │  routers → services → repositories
└──────────┬──────────┘
           │  SQLAlchemy
           ▼
┌─────────────────────┐
│  Neon Postgres DB   │  tables: users, buses, journeys, payments, tickets…
└─────────────────────┘
```

**Rule of layers (memorize this):**

| Layer | Folder | Job in plain English |
|-------|--------|----------------------|
| Router | `routers/` | “Someone called this URL — parse input, call a service, return JSON” |
| Service | `services/` | “Business rules — create journey, check password, issue ticket” |
| Repository | `repositories/` | “Talk to the database — SELECT / INSERT” |
| Model | `models/` | “What a table looks like in Python” |
| Schema | `schemas/` | “What JSON going in/out looks like” |
| Core | `core/` | “Settings, DB connection, passwords, JWT” |

The website **never** talks to Postgres directly. Only the API does.

---

## 2. Words you need (5 minutes)

| Word | Meaning |
|------|---------|
| **Module** | A `.py` file you can `import` |
| **Import** | Bring someone else’s code into this file so you can use it |
| **Package** | A folder of modules (`app/core/`, `app/routers/`) |
| **Function** | Named block of code: `def login(...):` |
| **Class** | Blueprint for an object: `class User:` |
| **API endpoint** | A URL + method like `POST /api/v1/auth/login` |
| **Request** | Data the browser sends |
| **Response** | JSON the server sends back |
| **Database** | Long-term storage (Neon Postgres) |
| **Table / row** | Like a spreadsheet; one user = one row in `users` |
| **ORM (SQLAlchemy)** | Write Python classes instead of raw SQL for most things |
| **JWT** | Signed login token the browser stores and sends on later calls |
| **Dependency (`Depends`)** | FastAPI injects things for you (DB session, current user) |
| **CORS** | Browser security rule: website on `:5173` may call API on `:8000` only if API allows it |

---

## 3. How to read Python in this project

### Why we import

```python
from fastapi import APIRouter, Depends
```

- `from X import Y` means: “from library/module X, take the name Y”.
- Without imports, Python does not know what `APIRouter` is.

### Types you will see

```python
def login(body: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
```

- `body: LoginRequest` — “body must look like LoginRequest”
- `-> TokenResponse` — “this function returns a TokenResponse”
- `= Depends(get_db)` — “FastAPI, please create a DB session and pass it in”

### `None` and `|`

```python
username: str | None = None
```

Means: username can be a string **or** missing (`None`).

---

## 4. Study order of all `.py` files

Read in this order (same as building the app):

1. `app/core/settings.py` — secrets & config  
2. `app/core/db.py` — connect to Postgres  
3. `app/core/passwords.py` — hash / verify passwords  
4. `app/core/security.py` — JWT login token  
5. `app/models/*` — tables  
6. `app/repositories/*` — DB queries  
7. `app/services/*` — business logic  
8. `app/schemas/*` — JSON shapes  
9. `app/routers/*` — HTTP URLs  
10. `app/main.py` — glue everything  
11. `scripts/*.py` — one-off CLI tools  
12. `alembic/*` — create/alter tables  

---

## 5. Part A — Core

### 5.1 `backend/app/core/settings.py`

**Why this file exists:** One place for `DATABASE_URL`, Razorpay keys, JWT secret, CORS. Never hardcode secrets in routers.

#### Imports — why?

| Line | Why |
|------|-----|
| `from functools import lru_cache` | Cache `get_settings()` so we don’t re-read `.env` every request |
| `from pydantic_settings import BaseSettings, SettingsConfigDict` | Library that loads settings from environment / `.env` files |

#### Class `Settings` — line by line idea

| Code | Meaning |
|------|---------|
| `class Settings(BaseSettings):` | Our config object; inherits “read from env” behavior |
| `model_config = SettingsConfigDict(env_file=(".env", "../.env"), …)` | Look for `.env` in current folder and parent folder |
| `extra="ignore"` | Ignore unknown env vars instead of crashing |
| `database_url: str = "postgresql+psycopg://..."` | Connection string to Neon (override in real `.env`) |
| `jwt_secret`, `jwt_algorithm` | Used to sign/verify login tokens |
| `razorpay_key_*` | Payment gateway keys (`replace_me` = mock mode) |
| `cors_origins: str = "http://localhost:5173,..."` | Which websites may call this API |
| `@property` + `cors_origin_list` | Split the comma string into a Python list |

```python
@lru_cache
def get_settings() -> Settings:
    return Settings()
```

- First call builds Settings once; later calls reuse it.
- Everywhere else does `get_settings()` instead of creating Settings repeatedly.

---

### 5.2 `backend/app/core/db.py`

**Why:** Open a connection pool to Postgres and give each HTTP request its own session.

| Code | Meaning |
|------|---------|
| `from collections.abc import Generator` | Type hint for a function that `yield`s |
| `from sqlalchemy import create_engine` | Create DB engine (connection factory) |
| `from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker` | ORM base class + session tools |
| `from app.core.settings import get_settings` | Need `database_url` |
| `class Base(DeclarativeBase): pass` | Parent class for all table models (`User`, `Ticket`, …) |
| `engine = create_engine(..., pool_pre_ping=True)` | Connect using URL; ping connections before use |
| `SessionLocal = sessionmaker(bind=engine, …)` | Factory: “give me a new Session” |
| `def get_db():` | FastAPI dependency |
| `db = SessionLocal()` | Open a session |
| `yield db` | Hand it to the route; pause until request ends |
| `finally: db.close()` | Always close — no leaked connections |

**Mental model:** One browser request → one `db` session → closed after response.

---

### 5.3 `backend/app/core/passwords.py`

**Why:** Never store plain passwords. Store a **hash**. Login compares hash.

| Code | Meaning |
|------|---------|
| `from hashlib import pbkdf2_hmac` | Standard library password hashing |
| `from secrets import compare_digest, token_hex` | Secure random salt + timing-safe compare |
| `_PBKDF2_ITERS = 120_000` | Make hashing slow on purpose (harder to crack) |
| `hash_password(password)` | Make random salt → run PBKDF2 → return `pbkdf2_sha256$iters$salt$hex` |
| `verify_password(password, password_hash)` | Split stored string → re-hash with same salt → compare |

**Login never does** `if password == "demo123"`.  
**Login does** load `user.password_hash` from DB → `verify_password(typed, hash)`.

---

### 5.4 `backend/app/core/security.py`

**Why:** After login, give the browser a JWT. Later requests send it so we know *which user*.

| Code | Meaning |
|------|---------|
| `from datetime import UTC, datetime, timedelta` | Token expiry timestamps |
| `from uuid import UUID` | User ids are UUIDs |
| `from fastapi import Depends, HTTPException, status` | Inject deps; raise 401 errors |
| `from fastapi.security import HTTPBearer` | Read `Authorization: Bearer …` header |
| `from jose import JWTError, jwt` | Encode/decode JWT |
| `bearer = HTTPBearer(auto_error=False)` | Missing header ≠ auto-crash; we decide |
| `create_access_token(subject)` | Put `sub` = user id + `exp` into JWT, sign with secret |
| `decode_token(token)` | Verify signature and read payload |
| `get_current_user_id(...)` | Used by protected routes |

**`get_current_user_id` step by step:**

1. If no Bearer header → `401 Login required`  
2. Decode JWT → read `sub`  
3. Convert `sub` to UUID  
4. Load that user from DB — if missing → 401  
5. Return `user.id` to the route  

So `Depends(get_current_user_id)` means: “this endpoint needs a logged-in user.”

---

## 6. Part B — Models (tables)

**Folder:** `backend/app/models/`  
**Pattern:** Each class = one table. Columns = `mapped_column(...)`.

### 6.1 Shared import pattern (why these imports?)

```python
from sqlalchemy import String, DateTime, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.db import Base
```

| Import | Why |
|--------|-----|
| `String`, `DateTime` | Column types |
| `UUID` | Postgres UUID type |
| `Mapped`, `mapped_column` | Modern SQLAlchemy typing for columns |
| `relationship` | “This user has many journeys” links |
| `Base` | Registers the table with SQLAlchemy / Alembic |

### 6.2 `user.py` — table `users` (line by line)

| Code | Meaning |
|------|---------|
| `class User(Base):` | Model for users |
| `__tablename__ = "users"` | Real SQL table name |
| `id = mapped_column(UUID..., primary_key=True, default=uuid4)` | Unique id, auto-generated |
| `phone` | Unique phone string (legacy / Bruno) |
| `username` | Login name (unique) |
| `password_hash` | Hashed password (never plain text) |
| `display_name`, `email`, `bio` | Profile fields |
| `created_at` | When row was created (`server_default=func.now()`) |
| `journeys = relationship(...)` | Navigate `user.journeys` in Python |
| `payments = relationship(...)` | Navigate `user.payments` |

### 6.3 Other models (same idea — what each table stores)

| File | Table | Stores |
|------|-------|--------|
| `stop.py` | `stops` | Bus stops (code, name, lat, lng) |
| `route.py` | `routes`, `route_stops`, `route_aliases` | Routes and stop order |
| `bus.py` | `buses` | Bus codes like DEMO001 → which route |
| `fare.py` | `fares` | Price in **paise** from stop A → B on a route |
| `journey.py` | `journeys`, `journey_legs` | A booking owned by `user_id` + legs |
| `payment.py` | `payments` | Razorpay order; links `journey_id` **and** `user_id` |
| `ticket.py` | `tickets` | Issued ticket + `qr_payload` + `booked_at` |
| `enums.py` | — | Allowed status strings (`PAID`, `ISSUED`, …) |
| `config_import.py` | `config_imports` | Audit of CSV imports |
| `planner_cache.py` | cache | Optional plan cache |
| `__init__.py` | — | Import all models so Alembic sees them |

**Money rule:** amounts are integers in **paise** (₹25 = `2500`), never floats.

---

## 7. Part C — Repositories

**Why a repository?** Keep SQL out of routers. Routers stay thin.

### 7.1 `repositories/users.py` — line by line

| Code | Meaning |
|------|---------|
| `class UserRepository:` | Helper object that needs a `db` session |
| `def __init__(self, db): self.db = db` | Remember the session |
| `get(user_id)` | `SELECT` by primary key |
| `get_by_phone(phone)` | Find user by phone |
| `get_by_username(username)` | **Used by login** |
| `get_or_create_by_phone` | Bruno helper: find or insert phone-only user |

### 7.2 `repositories/transit.py`

Loads buses, stops, fares, nearest stop (haversine distance). Used by Home booking.

### 7.3 `repositories/journeys.py`

| Class | Important methods |
|-------|-------------------|
| `JourneyRepository` | `add`, `get`, `add_leg` |
| `PaymentRepository` | `add`, find by order id |
| `TicketRepository` | `add`, `get`, **`list_for_user(user_id, scope)`** |

**`list_for_user` rules (current product behavior):**
- `scope=current` → only the **latest** ticket (`booked_at` desc, limit 1)
- `scope=past` → **all** tickets for that user

---

## 8. Part D — Services

**Why:** Business rules live here (“create journey only if fare exists”, “verify payment signature before issuing ticket”).

### 8.1 `services/user_seed.py`

Reads `config/demo_users.csv` → hashes passwords → inserts into `users`.  
**Not used during login.** Login only reads the DB.

### 8.2 `services/transit.py` — `TransitService`

| Method | Used when |
|--------|-----------|
| `list_buses()` | Home dropdown loads |
| `bus_stops(code)` | “Load route” / From list |
| `bus_context(...)` | After From chosen — destinations + fares |

### 8.3 `services/journey.py` (the money path)

Three classes in one file:

**`JourneyService.create_single_leg(user_id, body)`**
1. Find bus by code  
2. Look up fare in DB (ignore any client price)  
3. Insert `Journey(user_id=...)`  
4. Insert one `JourneyLeg`  
5. Create Razorpay/mock order  
6. Insert `Payment(user_id=..., journey_id=...)`  
7. Return `journey_id`, `order_id`, `payment_mode`

**`PaymentService.confirm(...)`**
1. Verify signature (mock or real)  
2. Mark payment PAID  
3. Issue ticket with QR HMAC  
4. Return full ticket JSON  

**`TicketService`**
- `list_tickets` / `get_ticket` — only that user’s tickets  
- `_sign_qr` — build signed QR string  

### 8.4 `services/razorpay_client.py`

If secret is `replace_me` → **mock** orders and signatures (local learning).  
Else → real Razorpay API.

### 8.5 `services/planner.py` / `config_import.py`

- Planner: multi-leg plan (Phase 2)  
- Config import: CSV → transit tables  

---

## 9. Part E — Schemas

**Folder:** `backend/app/schemas/`  
**Why Pydantic schemas?** Validate JSON and generate Swagger docs at `/docs`.

| File | Examples |
|------|----------|
| `transit.py` | `BusListResponse`, `BusStopsResponse`, `BusContextResponse` |
| `journey.py` | Create journey body/response, confirm payment body, journey status |
| `ticket.py` | `TicketOut` (includes `booked_at`, `legs`) |
| `planner.py` | Plan request/response |

Routers say `response_model=TicketOut` so FastAPI knows the JSON shape.

---

## 10. Part F — Routers

**Why:** Map URL → function. Keep them thin.

### 10.1 Anatomy of a router (example: buses)

```python
router = APIRouter(prefix="/buses", tags=["buses"])

@router.get("")
def list_buses(db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    return TransitService(db, settings).list_buses()
```

| Piece | Meaning |
|-------|---------|
| `prefix="/buses"` | All paths start with `/buses` |
| Mounted in `main` with `prefix="/api/v1"` | Full path = `/api/v1/buses` |
| `@router.get("")` | GET on that path |
| `Depends(get_db)` | Inject DB session |
| Return service result | FastAPI turns it into JSON |

### 10.2 All routers

| File | Paths | Needs login? |
|------|-------|--------------|
| `auth.py` | `POST /login`, `POST /token`, `GET /me` | `/me` yes |
| `buses.py` | `GET /buses`, `.../stops`, `.../context` | no |
| `journeys.py` | `POST /journeys`, `GET /journeys/{id}`, `POST /journeys/plan` | create/get yes |
| `payments.py` | `POST /payments/confirm`, `POST /payments/webhook` | confirm no (signature); webhook uses Razorpay signature |
| `tickets.py` | `GET /tickets?scope=`, `GET /tickets/{id}` | yes |
| `admin.py` | `POST /admin/config/import` | admin API key header |

### 10.3 `auth.py` login — line by line

| Code | Meaning |
|------|---------|
| `LoginRequest` | Expect JSON `{ username, password }` |
| `TokenResponse` | Return JWT + user fields |
| `repo.get_by_username(...)` | Load user from DB |
| `if not user or not user.password_hash` | Unknown user → 401 |
| `verify_password(...)` | Check typed password against hash |
| `_token_for_user` | Create JWT with `sub=user.id` |

---

## 11. Part G — App entry `main.py`

| Code | Meaning |
|------|---------|
| `from fastapi import FastAPI` | Web framework |
| `CORSMiddleware` | Allow browser on `:5173` to call `:8000` |
| `get_settings()` | Load CORS list etc. |
| `app = FastAPI(...)` | Create the application |
| `app.add_middleware(CORSMiddleware, allow_origins=...)` | CORS config |
| `@app.get("/health")` | Simple uptime check |
| `app.include_router(auth.router, prefix="/api/v1")` | Attach each router |

**Start the server:**

```powershell
cd c:\TheBus\backend
.\.venv\Scripts\activate
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

`app.main:app` means: file `app/main.py`, object named `app`.

---

## 12. Part H — CLI scripts

These are **not** HTTP APIs. You run them in a terminal to prepare the database.

### 12.1 `scripts/seed_users.py` — line by line

| Code | Meaning |
|------|---------|
| `from __future__ import annotations` | Nicer type hints on older Python |
| `import argparse, sys` | CLI arguments + exit codes |
| `from pathlib import Path` | File paths |
| `ROOT = Path(__file__).resolve().parents[1]` | Repo root folder |
| `sys.path.insert(0, str(BACKEND))` | So `import app...` works |
| `from app.core.db import SessionLocal` | DB sessions |
| `from app.services.user_seed import seed_users_from_csv` | Actual insert logic |
| `parser.add_argument("--file", ...)` | Which CSV to read |
| `db = SessionLocal()` | Open DB |
| `seed_users_from_csv(db, Path(...))` | Hash + insert users |
| `finally: db.close()` | Always close |

### 12.2 `scripts/import_transit.py`

Same pattern, but calls `ConfigImportService.import_dir` to load Bengaluru CSVs (stops, buses, fares).

---

## 13. Part I — Alembic & tests (short)

### Alembic (`backend/alembic/`)

| File | Job |
|------|-----|
| `env.py` | Point migrations at `DATABASE_URL` + models |
| `versions/0001_initial.py` | Create first tables |
| `versions/0002_user_auth_profile.py` | Add username/password columns + `payments.user_id` |
| `versions/0003_seed_demo_users.py` | Seed users from CSV into DB |

```powershell
alembic upgrade head
```

### Tests (`backend/tests/`)

| File | Job |
|------|-----|
| `conftest.py` | In-memory SQLite + seed transit + seed users + login helper |
| `test_phase1_api.py` | Happy path API tests |
| `test_phase1_gate.py` | Extra gate checks (current/past tickets, etc.) |

---

## 14. Screen by screen: UI → API → Python

Website files: `web/src/App.tsx` (pages) + `web/src/api.ts` (`fetch`).

### Screen 1 — Login (`/login`)

| Step | Website | API | Python |
|------|---------|-----|--------|
| Type username/password | React state | — | — |
| Click **Sign in** | `api.login` → `api.me` | `POST /auth/login` then `GET /auth/me` | `routers/auth.py` → `users` repo → `passwords.verify_password` → `security.create_access_token` |
| Save token | `localStorage` | — | — |
| Go Home | `navigate("/")` | — | — |

### Screen 2 — Home (`/`) book ticket

| Step | Website | API | Python |
|------|---------|-----|--------|
| Page opens | `api.listBuses()` | `GET /buses` | `buses.py` → `TransitService.list_buses` |
| Load route | `api.busStops` + `api.busContext` | `GET .../stops`, `GET .../context` | `TransitService` |
| Change From | `api.busContext` | `GET .../context` | same |
| Tap **To** fare | `api.createJourney` then `api.confirm` | `POST /journeys`, `POST /payments/confirm` | `JourneyService` + `PaymentService` + `TicketService` |
| Show ticket | navigate `/ticket` with JSON | — | — |

### Screen 3 — Ticket QR (`/ticket`)

Uses the ticket JSON from confirm (includes `booked_at`, `qr_payload`). Optional refresh: `GET /tickets/{id}`.

### Screen 4 — My Tickets (`/tickets`)

| Tab | API | Python rule |
|-----|-----|-------------|
| Current | `GET /tickets?scope=current` | Latest ticket only |
| Past | `GET /tickets?scope=past` | All purchases |

### Screen 5 — Profile (`/profile`)

`GET /auth/me` → show name/email/user id. Log out clears JWT (no API).

### Screen 6 — Plan (`/plan`) optional

`POST /journeys/plan` → then same pay path as Home (`POST /journeys` + confirm).

### One sentence to remember

> **Button → `api.ts` `fetch` → `routers/*.py` → `services/*.py` → `repositories/*.py` → Neon table.**

---

## 15. Build your own app next time (checklist)

When you build *your* website + API:

1. **Decide tables** (users, products, orders…) → write `models/`  
2. **Create DB** with Alembic migrations  
3. **Settings + db.py** (connection string in `.env`)  
4. **Repositories** for queries  
5. **Services** for rules  
6. **Schemas** for JSON  
7. **Routers** for URLs  
8. **main.py** + CORS for your frontend origin  
9. **Frontend** `api.ts` with `fetch` + store JWT after login  
10. **Seed** demo data with a small script (don’t hardcode passwords in login code)

### Minimal “hello” FastAPI mental template

```python
# router
@router.get("/items")
def list_items(db: Session = Depends(get_db)):
    return ItemService(db).list()
```

```ts
// website
await fetch("http://127.0.0.1:8000/api/v1/items");
```

That’s the same pattern TheBus uses everywhere.

---

## Quick reference — every important `.py` file

| Path | One-line purpose |
|------|------------------|
| `core/settings.py` | Load `.env` config |
| `core/db.py` | Engine + sessions |
| `core/passwords.py` | Hash/verify passwords |
| `core/security.py` | JWT create/decode + current user |
| `models/*.py` | Table definitions |
| `repositories/*.py` | SQL helpers |
| `services/transit.py` | Bus/stop/fare logic |
| `services/journey.py` | Book + pay + ticket |
| `services/razorpay_client.py` | Mock/real payments |
| `services/user_seed.py` | Insert users from CSV |
| `services/config_import.py` | Import transit CSVs |
| `services/planner.py` | Multi-leg plans |
| `schemas/*.py` | Request/response JSON |
| `routers/*.py` | HTTP endpoints |
| `main.py` | Create app + mount routers |
| `scripts/seed_users.py` | CLI seed users |
| `scripts/import_transit.py` | CLI seed transit |
| `alembic/env.py` + `versions/*` | Create/alter DB schema |
| `tests/*` | Automated checks |

---

**Next study steps:** run the API + open http://127.0.0.1:5173/login, then watch Network tab in the browser while you click — each click should match a row in [§14](#14-screen-by-screen-ui--api--python). Then re-read `auth.py` and `api.ts` side by side.
