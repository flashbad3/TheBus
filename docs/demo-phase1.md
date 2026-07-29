# Demo script — Phase 1 happy path (local)

## Prerequisites

1. `Create Neon DB` / set `DATABASE_URL` in `.env` (see [NEON-SETUP.md](NEON-SETUP.md); Docker compose is commented out)
2. Backend venv + `alembic upgrade head`
3. `python -m scripts.import_transit --dir config/bengaluru`
4. `uvicorn app.main:app --reload` from `backend/`
5. Android app pointed at `http://10.0.2.2:8000` (emulator) or LAN IP

## Steps

| Step | Action | Expect |
|------|--------|--------|
| 1 | Open app → Home | Enter bus code / NFC |
| 2 | Enter `DEMO001` | Stops + fares for 335E |
| 3 | Pick destination (e.g. Electronic City ₹25) | Confirm screen |
| 4 | Pay (Razorpay test / mock) | Issuing ≤ 2s |
| 5 | Ticket screen | QR + from/to + amount |
| 6 | My Tickets → Current | Same ticket listed |

## API-only smoke (no Android)

```bash
curl -s "http://127.0.0.1:8000/api/v1/buses/DEMO001/context?lat=12.9767&lng=77.5713"
# POST /journeys → POST /payments/confirm with mock signature
```

Mock signature (when `RAZORPAY_KEY_SECRET=replace_me`): HMAC-SHA256 of `order_id|payment_id` with key `replace_me`.
