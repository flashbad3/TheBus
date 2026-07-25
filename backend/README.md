# TheBus Backend

Python FastAPI + Postgres (local Docker or Neon).

## Local setup

```bash
# from repo root
docker compose up -d db
cd backend
python -m venv .venv
.\.venv\Scripts\activate   # Windows
pip install -r requirements.txt
copy ..\.env.example ..\.env
alembic upgrade head
python -m scripts.import_transit --dir ..\config\bengaluru
uvicorn app.main:app --reload --app-dir .
```

Or from `scripts/`: `python -m scripts.import_transit` with `PYTHONPATH=backend`.

## Tests

```bash
cd backend
pytest -q
```

Unit tests use in-memory SQLite and mock Razorpay (no cloud required).

## Warm-path confirm SLA

`POST /payments/confirm` returns header `X-TheBus-Confirm-Ms`. Target p95 < 2000 ms on a warm API.
