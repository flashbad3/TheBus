# Web PWA

Vite + React. Same `/api/v1` as Android.

## Open / “login” URL

| | |
|--|--|
| **Web app** | **http://127.0.0.1:5173** |
| Alternate | http://localhost:5173 |
| API (required first) | http://127.0.0.1:8000/health |

There is no username/password page. Opening the URL loads the booking UI; the API auto-uses a demo user.

## Commands before opening the site

```powershell
# Terminal 1 — API
cd c:\TheBus\backend
.\.venv\Scripts\activate
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Terminal 2 — Web
cd c:\TheBus\web
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

Then browse to **http://127.0.0.1:5173**.

One-time Neon / Alembic / CSV import: [docs/LEARNING-GUIDE.md](../docs/LEARNING-GUIDE.md) §9.

## Booking

1. **Bus code** dropdown (`GET /buses`) — DEMO001…DEMO005  
2. **From** / **To** stops  
3. Pay: mock confirm, or Razorpay Checkout (UPI QR) when keys are real  
4. Ticket page shows **ticket QR** image  

API params / responses / Python owners: [docs/LEARNING-GUIDE.md](../docs/LEARNING-GUIDE.md) §11 · [docs/04-api-contract.md](../docs/04-api-contract.md).
