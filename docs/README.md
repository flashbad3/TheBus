# TheBus documentation index

**Start here.** This page lists every major `.md` file, what it contains, and the **order to read** them for the fastest understanding of the project.

---

## Recommended reading order

| Step | Doc | Read when… |
|------|-----|------------|
| **1** | [LEARNING-GUIDE.md](LEARNING-GUIDE.md) | You are new. Open URLs, run commands, layers, APIs, Phase 2 §19 |
| **2** | [NEON-SETUP.md](NEON-SETUP.md) | You need Postgres / `DATABASE_URL` (Docker optional) |
| **3** | [BEGINNER-PYTHON-FASTAPI-GUIDE.md](BEGINNER-PYTHON-FASTAPI-GUIDE.md) | You want line-by-line Python / FastAPI / DB / UI |
| **4** | [SCREEN-TO-API-FLOW.md](SCREEN-TO-API-FLOW.md) | Screen → HTTP → which `.py` runs (login → ticket → **Plan**) |
| **5** | [WEBPAGE-DEVELOPMENT.md](WEBPAGE-DEVELOPMENT.md) | Each web button → `api.ts` → API |
| **6** | [04-api-contract.md](04-api-contract.md) | Full request/response shapes for every endpoint |
| **7** | [GOOGLE-ROUTES-API-INTEGRATION.md](GOOGLE-ROUTES-API-INTEGRATION.md) | Google Routes inputs/outputs + **internal DB fallback** |
| **8** | [../config/bengaluru/SAMPLE-DATA.md](../config/bengaluru/SAMPLE-DATA.md) | 10 routes, multi-leg examples, import commands |
| **9** | [07-transit-config.md](07-transit-config.md) | How CSV → Neon import works |
| **10** | [03-lld-phase1.md](03-lld-phase1.md) then [03-lld-phase2.md](03-lld-phase2.md) | Schema / NFC / payments LLD, then multi-leg LLD |
| **11** | [05-security-payments.md](05-security-payments.md) | Razorpay HMAC, webhook, amount rules |
| **12** | [01-vision-and-scope.md](01-vision-and-scope.md) · [02-hld.md](02-hld.md) | Product principles and high-level architecture |
| **13** | [demo-phase1.md](demo-phase1.md) · [phase1-exit-gate.md](phase1-exit-gate.md) | Manual demo checklist / exit criteria |
| **14** | [ado-user-stories.md](ado-user-stories.md) · [06-ui-ux-minimal.md](06-ui-ux-minimal.md) | Stories and UI principles (as needed) |

Also useful outside `docs/`:

| Doc | Contents |
|-----|----------|
| [../README.md](../README.md) | Repo overview + quick start |
| [../scripts/README.md](../scripts/README.md) | CLI scripts (`import_transit`, `seed_users`, `generate_bengaluru_fares`) |
| [../web/README.md](../web/README.md) | Vite web run URL |
| [../backend/README.md](../backend/README.md) | Backend notes |
| [../android/README.md](../android/README.md) | Android modules |

---

## What each docs file is for (catalog)

| File | Data / topics inside |
|------|----------------------|
| **LEARNING-GUIDE.md** | Foundations (Postgres/Neon), what changed, **§3.10 every Python file**, **§3.11 screen→API→Python**, FastAPI layers, Alembic, mock Razorpay, Android, **§8 webpage**, Bruno, **§11 API catalog**, **§12 Razorpay live**, **§19 Phase 2 Google + internal planner** |
| **BEGINNER-PYTHON-FASTAPI-GUIDE.md** | Slow walkthrough of Python syntax, FastAPI routes, models, services for beginners |
| **SCREEN-TO-API-FLOW.md** | Login → Home → Ticket → Tickets → Profile → **Plan** (triggers + owning `.py`) |
| **WEBPAGE-DEVELOPMENT.md** | Page map + button cheat sheet (`runDefault`, `approveAndPay`, …) |
| **GOOGLE-ROUTES-API-INTEGRATION.md** | How to get a Routes API key; request FieldMask; parse bus codes/stops; match/price; **§8b internal fallback**; file change map |
| **04-api-contract.md** | Canonical API params / responses / owners |
| **03-lld-phase1.md** | Phase 1 low-level design (schema, NFC, pay) |
| **03-lld-phase2.md** | Phase 2 LLD (Google plan, multi-leg ticket, exit criteria) |
| **05-security-payments.md** | Payment security |
| **07-transit-config.md** | Transit CSV format and import |
| **NEON-SETUP.md** | Neon project + `DATABASE_URL` |
| **01-vision-and-scope.md** | Product vision |
| **02-hld.md** | High-level design |
| **06-ui-ux-minimal.md** | Minimal UI rules |
| **demo-phase1.md** | Manual Phase 1 demo |
| **phase1-exit-gate.md** | Phase 1 exit checklist |
| **ado-user-stories.md** | Azure DevOps–style user stories |
| **config/bengaluru/SAMPLE-DATA.md** | 10 routes, DEMO buses, multi-leg OD examples, import |

---

## Scripts explained (logic)

| Script | What it does | Doc |
|--------|----------------|-----|
| `scripts/import_transit.py` | Reads `config/bengaluru/*.csv` → upserts stops/routes/buses/fares/aliases into Neon | LEARNING-GUIDE §3.10 · 07-transit-config |
| `scripts/seed_users.py` | Hashes `config/demo_users.csv` → `users` table | LEARNING-GUIDE §3.10 |
| `scripts/generate_bengaluru_fares.py` | Rebuilds `fares.csv` from `route_stops` hop distances (BMTC-inspired approx ₹) | SAMPLE-DATA · LEARNING-GUIDE §19 |
| `alembic upgrade head` | Creates/updates schema + optional user seed migration | LEARNING-GUIDE §5 |

## Core planner logic (where documented)

| Logic | Code | Doc |
|-------|------|-----|
| Google TRANSIT plan | `backend/app/services/planner.py` | GOOGLE-ROUTES-API-INTEGRATION · LEARNING §19 |
| Internal multi-leg (no Google) | `backend/app/services/internal_planner.py` | GOOGLE §8b · LEARNING §19 · SAMPLE-DATA |
| Cheapest path wins | Dijkstra fare-first in `internal_planner.py` | LEARNING §19 |
| Server reprice on pay | `journey.py` `create_from_plan` | LEARNING §19 · 05-security |

---

## Open the product

| What | URL |
|------|-----|
| Login | http://127.0.0.1:5173/login |
| Plan | http://127.0.0.1:5173/plan |
| API docs | http://127.0.0.1:8000/docs |
| Health | http://127.0.0.1:8000/health |
