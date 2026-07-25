# TheBus

Digital bus ticketing for Bengaluru — ultra fast, minimal, configurable.

| Principle | Meaning |
|-----------|---------|
| Ultra fast | Pay → ticket under 2 seconds |
| Easy / minimal | Few taps; NFC or bus code |
| Configurable | Buses, stops, fares via CSV/DB — not hardcoded in the app |
| Expandable | Phase 1 building blocks unlock Phase 2 (multi-leg + Google guide + web) |

## Product split

| Phase | Duration | Outcome |
|-------|----------|---------|
| **Phase 1** | 5–7 days | On-bus ticket (NFC / bus code → pay → one QR ticket; Current / Past) |
| **Integration test** | 5 days | Stabilize Phase 1 before Phase 2 |
| **Phase 2** | 10–15 days | Plan trip on our map via Google Routes; cumulative fare; one ticket with all legs; website |

Agile testing runs **during** each phase, plus the dedicated 5-day gap between phases.

## Docs

| Document | Purpose |
|----------|---------|
| [docs/01-vision-and-scope.md](docs/01-vision-and-scope.md) | Vision, principles, out of scope |
| [docs/02-hld.md](docs/02-hld.md) | High-level architecture |
| [docs/03-lld-phase1.md](docs/03-lld-phase1.md) | **LLD Phase 1** — schema, APIs, NFC, payment, Android |
| [docs/03-lld-phase2.md](docs/03-lld-phase2.md) | **LLD Phase 2** — Google plan, multi-leg, map, web |
| [docs/04-api-contract.md](docs/04-api-contract.md) | REST contract (`/api/v1`) |
| [docs/05-security-payments.md](docs/05-security-payments.md) | Razorpay, sub-2s confirm, secrets |
| [docs/06-ui-ux-minimal.md](docs/06-ui-ux-minimal.md) | Minimal UI screens |
| [docs/07-transit-config.md](docs/07-transit-config.md) | CSV buses / stops / fares |
| [docs/ado-user-stories.md](docs/ado-user-stories.md) | **ADO-style backlog**, sprints, acceptance criteria |

## Stack (low / no cost prototype)

- **Android:** Kotlin + Jetpack Compose  
- **Backend:** Python FastAPI  
- **DB:** Neon Postgres (free)  
- **Pay:** Razorpay (test → live)  
- **Phase 2 map/plan:** Google Maps Platform Routes (TRANSIT) + Maps SDK/JS  
- **Host:** Render (API) + Cloudflare Pages (PWA, Phase 2)

## Repo layout

```
C:\TheBus\
  docs\                 # LLD, HLD, ADO stories
  config\bengaluru\     # CSV seed (stops, routes, buses, fares)
  backend\              # FastAPI (to be scaffolded)
  android\              # Kotlin app (to be scaffolded)
  web\                  # PWA Phase 2
  scripts\              # CSV import
```

## Model in one line

Google answers “how do I go?” (Phase 2). TheBus answers “how much?” and issues **one ticket** (cumulative ₹ + leg details).
