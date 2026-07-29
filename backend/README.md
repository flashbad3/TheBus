# TheBus Backend

Python FastAPI + Postgres (**Neon** free cloud, or Docker if allowed).

## Local setup (no Docker — recommended on company PCs)

Full guide: [docs/NEON-SETUP.md](../docs/NEON-SETUP.md)

```bash
# 1) Create free project at https://neon.tech
# 2) Copy connection string; change postgresql:// → postgresql+psycopg://
# 3) Put it in .env as DATABASE_URL (repo root and backend/)

copy ..\.env.example ..\.env
copy ..\.env .env
# edit DATABASE_URL to your Neon URL

python -m venv .venv
.\.venv\Scripts\activate   # Windows
pip install -r requirements.txt
alembic upgrade head
python -m scripts.import_transit --dir ..\config\bengaluru
uvicorn app.main:app --reload --app-dir . --host 127.0.0.1 --port 8000
```

Or from `scripts/`: `python -m scripts.import_transit` with `PYTHONPATH=backend`.

> `docker-compose.yml` is **commented out** while Docker Desktop is blocked by group policy.

## Tests

```bash
cd backend
pytest -q
```

Unit tests use in-memory SQLite and mock Razorpay (no cloud required).

## Warm-path confirm SLA

`POST /payments/confirm` returns header `X-TheBus-Confirm-Ms`. Target p95 < 2000 ms on a warm API.
