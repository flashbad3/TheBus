# Free Postgres without Docker (Neon)

Docker Desktop is **optional**. On company PCs where it is blocked by group policy, use a free cloud Postgres instead.

## What you are connecting

```text
Bruno / browser  →  FastAPI (your PC, port 8000)  →  Neon Postgres (cloud)
```

Your API reads `DATABASE_URL` from `.env`. That URL is the “address + password” for Neon.

## Step 1 — Create a free Neon database

1. Open https://neon.tech and sign up (GitHub login is fine).
2. Create a project, e.g. name `thebus`.
3. After creation, open **Dashboard → Connection details**.
4. Copy the connection string. It looks like:

```text
postgresql://USER:PASSWORD@ep-xxxx.region.aws.neon.tech/neondb?sslmode=require
```

## Step 2 — Convert it for TheBus (important)

TheBus uses the **psycopg** driver. Change the start of the URL:

| From Neon | Use in `.env` |
|-----------|----------------|
| `postgresql://...` | `postgresql+psycopg://...` |

Example `.env` line:

```env
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@ep-xxxx.region.aws.neon.tech/neondb?sslmode=require
```

Keep `?sslmode=require` (Neon needs SSL).

## Step 3 — Put it in your local env file

From the repo root (`c:\TheBus`):

```powershell
copy .env.example .env
```

Also copy into `backend` so Alembic/uvicorn always see it:

```powershell
copy .env backend\.env
```

Edit **both** `.env` files (or at least `backend\.env`) and set `DATABASE_URL` to your Neon URL from Step 2.  
Never commit `.env` (it has secrets).

## Step 4 — Create tables + seed data + start API

You still need **Python 3.11+** installed.

```powershell
cd c:\TheBus\backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt

alembic upgrade head

cd ..
$env:PYTHONPATH="c:\TheBus\backend"
python scripts\import_transit.py --dir config\bengaluru

cd backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Check:

- http://127.0.0.1:8000/health → `{"status":"ok"}`
- http://127.0.0.1:8000/docs → Swagger UI

Then in Bruno use `http://127.0.0.1:8000` as before (Auth: No Auth is fine).

## How the app connects (no Docker code)

| Piece | Role |
|-------|------|
| Neon | Hosts Postgres in the cloud |
| `.env` → `DATABASE_URL` | Tells FastAPI where the DB is |
| `backend/app/core/settings.py` | Loads `DATABASE_URL` |
| `backend/app/core/db.py` | Opens SQLAlchemy sessions to that URL |
| `docker-compose.yml` | **Commented out / unused** while Docker is blocked |

There is no Docker call inside the Python routers. Switching to Neon is only an env change.

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `ECONNREFUSED 127.0.0.1:8000` | API not running — start `uvicorn` |
| DB connection / SSL errors | Use `postgresql+psycopg://` and keep `?sslmode=require` |
| Empty bus / 404 on `DEMO001` | Re-import: `python scripts\import_transit.py --dir config\bengaluru` (expect 5 buses, ~10 stops). Booking: bus dropdown → From → To. |
| Password has `@` or `#` | URL-encode special characters in the password |

## After Neon works — open the web app

```powershell
# Terminal 1
cd c:\TheBus\backend
.\.venv\Scripts\activate
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Terminal 2
cd c:\TheBus\web
npm run dev -- --host 127.0.0.1 --port 5173
```

**Web URL:** http://127.0.0.1:5173 · Full API catalog: [LEARNING-GUIDE.md](LEARNING-GUIDE.md) §11 · [04-api-contract.md](04-api-contract.md)

## Optional later

If IT allows Docker Desktop, you can uncomment `docker-compose.yml` and use local Postgres again — same app code, different `DATABASE_URL`.
