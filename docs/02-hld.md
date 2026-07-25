# TheBus — High Level Design (HLD)

## Context

Bengaluru city-bus digital ticketing. Shared backend for Android (Phase 1) and Web (Phase 2).

## Architecture

```
┌─────────────────┐     ┌─────────────────┐
│  Android App    │     │  Web PWA (P2)   │
│  NFC + Compose  │     │  Maps JS        │
└────────┬────────┘     └────────┬────────┘
         │   HTTPS /api/v1       │
         └──────────┬────────────┘
                    ▼
            ┌───────────────┐
            │  FastAPI      │
            │  services     │
            └───────┬───────┘
         ┌──────────┼──────────┐
         ▼          ▼          ▼
    Neon Postgres  Razorpay  Google Routes (P2)
    (fares, etc.)  (orders)  (TRANSIT plan)
```

## Responsibilities

| Component | Owns |
|-----------|------|
| Android / Web | UI, NFC (Android), map input (P2), Razorpay checkout UI |
| FastAPI | Auth, bus context, journeys, orders, payment confirm, tickets, CSV import |
| Neon Postgres | Stops, routes, buses, fares, journeys, legs, payments, tickets |
| Razorpay | Card/UPI PCI; we never store payment instruments |
| Google Routes (P2) | How to go (buses + walk). Not ticket price. |

## Domain

```
User → Journey → JourneyLeg[] (BUS | WALK)
              → Payment (one per journey)
              → Ticket (one per journey; embeds leg details via journey_id)
```

Phase 1: Journey with 1 BUS leg.  
Phase 2: Journey with N legs; cumulative total = sum(BUS fares).

## Non-functional

| NFR | Target |
|-----|--------|
| Pay → ticket | < 2 s after Razorpay success callback |
| Config change | CSV import; no app store release |
| DB swap later | Repository layer; connection string only |
| Web lag (P2) | CDN shell; lazy map; cache plans |

## See also

- [03-lld-phase1.md](03-lld-phase1.md)  
- [03-lld-phase2.md](03-lld-phase2.md)  
- [ado-user-stories.md](ado-user-stories.md)  
