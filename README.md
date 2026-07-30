# TheBus

Digital bus ticketing for Bengaluru — ultra fast, minimal, configurable.

| Principle | Meaning |
|-----------|---------|
| Ultra fast | Pay → ticket under 2 seconds |
| Easy / minimal | Few taps; NFC or bus code |
| Configurable | Buses, stops, fares via CSV/DB — not hardcoded in the app |
| Expandable | Phase 1 building blocks unlock Phase 2 (multi-leg + Google guide + web) |

## Local-first

1. Build and unit-test locally (`backend` pytest, Android/web against local API).
2. Push to GitHub / deploy cloud only after tests are green and you approve.

## Quick start (backend)

Docker is **optional**. If Docker Desktop is blocked (company group policy), use free **Neon** Postgres — full steps: [docs/NEON-SETUP.md](docs/NEON-SETUP.md).

```bash
# 1) Create free Neon DB → set DATABASE_URL in .env (see docs/NEON-SETUP.md)
copy .env.example .env
copy .env backend\.env

cd backend
pip install -r requirements.txt
alembic upgrade head
python ../scripts/import_transit.py --dir ../config/bengaluru
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
pytest -q
```

# Docker local DB is commented out in docker-compose.yml while blocked by IT.

## Docs

**Documentation index (read this first for links + reading order):** [docs/README.md](docs/README.md)

Also: vision, HLD, LLD, API, ADO stories, [demo](docs/demo-phase1.md), [exit gate](docs/phase1-exit-gate.md).

**New to the codebase?** [docs/LEARNING-GUIDE.md](docs/LEARNING-GUIDE.md) · beginners: [docs/BEGINNER-PYTHON-FASTAPI-GUIDE.md](docs/BEGINNER-PYTHON-FASTAPI-GUIDE.md).

## Stack

- Android: Kotlin + Jetpack Compose (`android/`)
- Backend: Python FastAPI (`backend/`)
- Web PWA: Vite + React (`web/`)
- DB: Postgres via **Neon** (free cloud) or Docker local if IT allows it  
- Pay: Razorpay (mock locally when secret is `replace_me`)
