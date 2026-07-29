# TheBus — Webpage development (click → API)

Full line-by-line topic: **[LEARNING-GUIDE.md](LEARNING-GUIDE.md) §8**.

This page is a short map of how each website screen triggers FastAPI.

## Stack

| File | Job |
|------|-----|
| `web/index.html` | `#root` mount point |
| `web/src/main.tsx` | Start React + Router |
| `web/src/App.tsx` | Pages + buttons + handlers |
| `web/src/api.ts` | `fetch` to `http://127.0.0.1:8000/api/v1` + JWT |
| `web/src/styles.css` | Look & feel |

## Golden path

```text
Button / form in App.tsx
  → handler function (onClick / onSubmit)
    → api.something(...) in api.ts
      → req() → fetch(API + path, { Authorization: Bearer ... })
        → FastAPI Python
```

## Pages

| URL | Component | Main API triggers |
|-----|-----------|-------------------|
| `/login` | `Login` | Sign in → `POST /auth/login` + `GET /auth/me` |
| `/` | `Home` | Load → `GET /buses`; Load route → stops + context; Tap To → `POST /journeys` + `POST /payments/confirm` |
| `/ticket` | `TicketFromNav` | (uses confirm JSON; shows QR + purchase stamp) |
| `/tickets` | `Tickets` | Tab → `GET /tickets?scope=current\|past` |
| `/profile` | `Profile` | Load → `GET /auth/me`; Log out clears JWT only |
| `/plan` | `PlanPage` | Plan → `POST /journeys/plan`; Pay → journey + confirm |

## Button cheat sheet

| Click | Handler | `api.ts` | HTTP |
|-------|---------|----------|------|
| Sign in | `onSubmit` | `login`, `me` | `POST /auth/login`, `GET /auth/me` |
| Load route | `loadBus` | `busStops`, `busContext` | `GET /buses/{code}/stops`, `.../context` |
| Change From | `onFromChange` | `busContext` | `GET .../context` |
| Tap To fare | `pay` | `createJourney`, `confirm` | `POST /journeys`, `POST /payments/confirm` |
| Current / Past | `setTab` → `useEffect` | `tickets` | `GET /tickets?scope=` |
| Plan default | `runDefault` | `plan` | `POST /journeys/plan` |
| Pay cumulative | `checkout` | `createPlanJourney`, `confirm` | `POST /journeys`, `POST /payments/confirm` |
| Log out | `logout` | — | — |

Open login: http://127.0.0.1:5173/login  

See also: [SCREEN-TO-API-FLOW.md](SCREEN-TO-API-FLOW.md) (screen → Python) · [04-api-contract.md](04-api-contract.md).
