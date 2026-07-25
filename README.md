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

```bash
docker compose up -d db
cd backend
pip install -r requirements.txt
# copy ../.env.example to ../.env or set DATABASE_URL
alembic upgrade head
python ../scripts/import_transit.py --dir ../config/bengaluru
uvicorn app.main:app --reload
pytest -q
```

## Docs

See [docs/](docs/) — vision, HLD, LLD, API, ADO stories, [demo](docs/demo-phase1.md), [exit gate](docs/phase1-exit-gate.md).

**New to the codebase?** Start here: [docs/LEARNING-GUIDE.md](docs/LEARNING-GUIDE.md) (what was built, FastAPI layers, Alembic, mock Razorpay, Android/Web, Bruno API testing).

## Stack

- Android: Kotlin + Jetpack Compose (`android/`)
- Backend: Python FastAPI (`backend/`)
- Web PWA: Vite + React (`web/`)
- DB: Postgres (Docker local / Neon cloud later)
- Pay: Razorpay (mock locally when secret is `replace_me`)
