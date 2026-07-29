# Android

Kotlin + Jetpack Compose.

## Booking

1. **Bus code** dropdown from `GET /buses`  
2. From / To pickers  
3. Pay: mock HMAC, or Razorpay Checkout SDK when `payment_mode=razorpay`  
4. Ticket detail renders **ticket QR** (qrcode-kotlin)

## Run

```powershell
# API on :8000
cd c:\TheBus\android
.\gradlew :app:installDebug
```

Emulator API: `http://10.0.2.2:8000/api/v1/`

**Web UI (same API):** http://127.0.0.1:5173 — [LEARNING-GUIDE.md](../docs/LEARNING-GUIDE.md) §9 / §11 · [04-api-contract.md](../docs/04-api-contract.md).
