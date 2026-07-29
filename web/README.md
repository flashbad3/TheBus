# Web PWA

Vite + React. Same `/api/v1` as Android.

## Open / login URL

| | |
|--|--|
| **Login** | **http://127.0.0.1:5173/login** |
| Home (after login) | http://127.0.0.1:5173/ |
| Profile | http://127.0.0.1:5173/profile |
| API (required first) | http://127.0.0.1:8000/health |

**Login:** http://127.0.0.1:5173/login  
Seed accounts from `config/demo_users.csv` into Neon (`alembic upgrade head` or `python scripts/seed_users.py`). Login verifies against `users.password_hash` only.

## Commands before opening the site

```powershell
# Terminal 1 — API (+ migrate user columns once)
cd c:\TheBus\backend
.\.venv\Scripts\activate
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Terminal 2 — Web
cd c:\TheBus\web
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

Then browse to **http://127.0.0.1:5173/login**.

## Booking

1. Sign in  
2. **Bus code** dropdown (`GET /buses`) — DEMO001…DEMO005  
3. **From** / **To** stops  
4. Pay (mock or Razorpay) — payment row stores `user_id`  
5. **Tickets** tab: `GET /tickets?scope=current|past` for that user  

API params / responses / Python owners: [docs/LEARNING-GUIDE.md](../docs/LEARNING-GUIDE.md) §3.10–§3.11 · §8 (webpage) · [docs/WEBPAGE-DEVELOPMENT.md](../docs/WEBPAGE-DEVELOPMENT.md) · [docs/SCREEN-TO-API-FLOW.md](../docs/SCREEN-TO-API-FLOW.md) · [docs/04-api-contract.md](../docs/04-api-contract.md).
