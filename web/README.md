# Web PWA (Phase 2)

Vite + React PWA. Same `/api/v1` as Android.

```bash
cd web
npm install
npm run dev
```

Set `VITE_API_BASE=http://127.0.0.1:8000/api/v1`.

Routes: `/` booking, `/plan` (deep link `?from=lat,lng&to=lat,lng`), `/tickets`, `/ticket`.

Prototype confirm uses mock HMAC (`replace_me`) matching local backend. Swap to Razorpay Checkout.js for live.
