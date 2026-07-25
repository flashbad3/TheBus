# Android (Phase 1+)

Kotlin + Jetpack Compose multi-module app.

## Modules

| Module | Role |
|--------|------|
| `app` | Nav: Home, Plan, My Tickets, Account |
| `core-nfc` | NDEF / deep link `bus_code` |
| `core-location` | Fused location |
| `core-network` | Retrofit → `/api/v1` |
| `core-payments` | Checkout order helpers (no secrets) |
| `feature-booking` | Bus code → stops → journey |
| `feature-ticket` | Current / Past + detail |
| `feature-plan` | Phase 2 plan trip UI |

## Local API

Emulator default: `http://10.0.2.2:8000/api/v1/` (`BuildConfig.API_BASE_URL`).

Copy `local.properties.example` → `local.properties` with your SDK path.

```bash
cd android
./gradlew :app:assembleDebug
```

Prototype pay path uses mock HMAC matching backend `RAZORPAY_KEY_SECRET=replace_me`. Swap for Razorpay Checkout SDK before live.
