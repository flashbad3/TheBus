# Demo script — Phase 1 happy path (local)

## Web login URL

| | |
|--|--|
| **Login** | **http://127.0.0.1:5173/login** |
| Home | http://127.0.0.1:5173/ |
| Profile | http://127.0.0.1:5173/profile |
| Dummy user | Seeded from `config/demo_users.csv` into `users` (see SAMPLE / LEARNING-GUIDE) |
| API health | http://127.0.0.1:8000/health |

## Commands before opening the website

```powershell
# Terminal 1 — API
cd c:\TheBus\backend
.\.venv\Scripts\activate
alembic upgrade head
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
| 1 | Open http://127.0.0.1:5173/login · sign in with seeded `users` row | Profile / home loads |
| 2 | Home — **bus code dropdown** (DEMO001…DEMO005) | Buses listed |
| 3 | Select bus → Load route | From dropdown |
| 4 | Pick From | To list with fares |
| 5 | Tap To fare | Mock pay **or** Razorpay Checkout / UPI QR |
| 6 | After payment success | Ticket screen with **ticket QR** |
| 7 | My Tickets → Current / Past | Only **this user's** tickets |
| 8 | Profile | Dummy name, email, user id · Log out |

## API smoke (Bruno)

See LEARNING-GUIDE §11–§13 and [04-api-contract.md](04-api-contract.md):  
`GET /buses` → stops → context → journeys → confirm.
