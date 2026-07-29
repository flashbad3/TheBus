# Demo script — Phase 1 happy path (local)

## Web login URL

| | |
|--|--|
| **Open the app** | **http://127.0.0.1:5173** |
| Alternate | http://localhost:5173 |
| API health | http://127.0.0.1:8000/health |
| Swagger | http://127.0.0.1:8000/docs |

No password — demo user is auto-provisioned by the API.

## Commands before opening the website

```powershell
# (One-time if needed) Neon .env, venv, alembic, CSV — see LEARNING-GUIDE §9

# Terminal 1 — API
cd c:\TheBus\backend
.\.venv\Scripts\activate
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Terminal 2 — Web
cd c:\TheBus\web
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

Refresh CSV seed (when config changes):

```powershell
cd c:\TheBus
.\backend\.venv\Scripts\activate
$env:PYTHONPATH="c:\TheBus\backend"
python scripts\import_transit.py --dir config\bengaluru
```

## Prerequisites

1. Neon `DATABASE_URL` in `.env` ([NEON-SETUP.md](NEON-SETUP.md))
2. Seed imported (5 buses, 2 routes) via `scripts/import_transit.py`
3. API + Web running (commands above)
4. Optional: Android emulator

## Steps (Web or Android)

| Step | Action | Expect |
|------|--------|--------|
| 1 | Open http://127.0.0.1:5173 | Home with **bus code dropdown** (DEMO001…DEMO005) |
| 2 | Select bus → Load route | From dropdown |
| 3 | Pick From | To list with fares |
| 4 | Tap To fare | Mock pay **or** Razorpay Checkout / UPI QR |
| 5 | After payment success | Ticket screen with **ticket QR** |
| 6 | My Tickets → Current | Same ticket |

## API smoke (Bruno)

See LEARNING-GUIDE §11–§13 and [04-api-contract.md](04-api-contract.md):  
`GET /buses` → stops → context → journeys → confirm.
