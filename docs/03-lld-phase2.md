# TheBus — Low Level Design: Phase 2

**Duration:** 10–15 calendar days (+ agile testing during development)  
**Starts after:** Phase 1 exit + 5-day integration test window  
**Goal:** User enters source & destination on TheBus map; Google answers how to go; TheBus prices BUS legs, takes **one cumulative payment**, issues **one ticket with all leg details**; same on website.

---

## 1. Scope

| In | Out |
|----|-----|
| Plan on **our** map (app + web) | Pay button inside Google Maps app |
| Google Routes TRANSIT for itinerary | Rebuilding full transit graph as primary |
| BUS + WALK legs | Metro/auto as paid products (future) |
| Cumulative fare + one multi-leg ticket | Separate checkout per bus |
| PWA website, same `/api/v1` | iOS native |
| Deep link `thebus.app/plan?from&to` | Google partnership CTAs |

### Locked product rule

> Google answers “how do I go?”  
> TheBus answers “how much?” and issues **one ticket** (cumulative ₹ + every leg listed).

---

## 2. Building on Phase 1 (no rewrite)

| Phase 1 asset | Phase 2 use |
|---------------|-------------|
| `stops` + lat/lng | Match Google stops; map pins |
| `routes` / `route_stops` / `fares` | Price each BUS leg |
| `journeys` + `journey_legs` | Store N legs (BUS/WALK) |
| `payments.journey_id` | One Razorpay order = sum(BUS) |
| `tickets` 1:1 journey | Same row; richer `legs[]` |
| `POST /payments/confirm` | Unchanged path (< 2s) |
| Android ticket / Current-Past | Show multi-leg breakdown |

---

## 3. Domain: multi-leg ticket

Example journey:

1. BUS `335E` Majestic → Silk Board — ₹25  
2. WALK Silk Board → Silk Board Junction — 350 m (~5 min) — ₹0  
3. BUS `500D` Silk Board Junction → Whitefield — ₹20  

| Field | Value |
|-------|-------|
| `total_amount_paise` | 4500 (₹45) |
| Payment | One Razorpay checkout ₹45 |
| Ticket | One QR + booked_at + total + legs[1..3] |

QR signs `ticket_id` / `journey_id` (whole trip). UI expands legs for conductor/rider.

---

## 4. New / extended components

### 4.1 Backend

| Package | Responsibility |
|---------|----------------|
| `services.planner.google` | Call Routes API TRANSIT; parse steps |
| `services.planner.normalize` | Google steps → `JourneyPlan` DTO |
| `services.planner.match` | Match Google stop/line → our stop_id/route_id |
| `services.planner.price` | Attach fares; sum BUS; reject pay if BUS unmatched |
| `services.planner.cache` | Cache identical from/to plans (speed) |
| `routers.journeys` | `POST /journeys/plan`, extend create journey |

Feature flag: `PLANNER_ENGINE=google` (default). Optional `internal` fallback later.

### 4.2 Android

| Addition | Notes |
|----------|-------|
| `feature-plan` | From/to search + Google Map + leg list |
| Google Maps SDK | Required when showing Google route data (ToS) |
| Ticket UI | Render N legs; show “2 buses · 1 walk” |

Keep NFC booking path map-light (Phase 1 speed).

### 4.3 Web (`web/`)

| Piece | Notes |
|-------|-------|
| Vite PWA | Static shell on CDN |
| Plan page | Maps JavaScript API + same plan API |
| Checkout | Razorpay Checkout.js → `/payments/confirm` |
| My Tickets | Same Current / Past |

Lazy-load Maps JS only on Plan route.

---

## 5. Schema deltas (Alembic in Phase 2)

Phase 1 already nullable walk fields. Phase 2 ensures:

| Change | Detail |
|--------|--------|
| `journey_legs.leg_type` | Enforce `BUS` \| `WALK` |
| `journey_legs.external_ref` | Optional Google step id |
| `journey_legs.google_line_name` | Raw line name for display if match soft |
| `planner_cache` (optional table) | hash(from,to,time_bucket) → plan JSON, TTL |

No second ticket table. No per-leg payment rows.

---

## 6. API contract (Phase 2)

### 6.1 Plan journey

`POST /api/v1/journeys/plan`

Request:
```json
{
  "origin": { "lat": 12.97, "lng": 77.59 },
  "destination": { "lat": 12.97, "lng": 77.75 },
  "departure_time": null
}
```

Response:
```json
{
  "planner_engine": "google",
  "legs": [
    {
      "sequence": 1,
      "leg_type": "BUS",
      "route_code": "335E",
      "from_stop": { "id": "...", "name": "Majestic" },
      "to_stop": { "id": "...", "name": "Silk Board" },
      "amount_paise": 2500,
      "instructions": "Board 335E towards Electronic City"
    },
    {
      "sequence": 2,
      "leg_type": "WALK",
      "from_stop": { "name": "Silk Board" },
      "to_stop": { "name": "Silk Board Junction" },
      "amount_paise": 0,
      "walk_meters": 350,
      "walk_seconds": 300,
      "polyline": "..."
    },
    {
      "sequence": 3,
      "leg_type": "BUS",
      "route_code": "500D",
      "amount_paise": 2000,
      "instructions": "Board 500D towards Whitefield"
    }
  ],
  "total_amount_paise": 4500,
  "payable": true,
  "unpriced_bus_legs": []
}
```

If a BUS leg cannot be matched/priced: `payable: false`, list `unpriced_bus_legs` — UI shows guide, disables Pay.

### 6.2 Create journey from plan

`POST /api/v1/journeys`

```json
{
  "source": "plan",
  "plan": { "...same legs snapshot..." }
}
```

Persists journey + all legs; creates Razorpay order for `total_amount_paise`; then existing confirm flow.

### 6.3 Ticket payload (extended)

```json
{
  "ticket_number": "TB-20260725-00042",
  "total_amount_paise": 4500,
  "booked_at": "...",
  "qr_payload": "...",
  "legs": [ /* full list BUS+WALK */ ]
}
```

---

## 7. Google Routes integration LLD

1. Server holds `GOOGLE_MAPS_API_KEY` (never in APK/JS with unrestricted key; prefer referrer/bundle restricted keys for Maps SDK display + server key for Routes).  
2. Call Compute Routes with `travelMode: TRANSIT`, prefer bus.  
3. Parse transit + walk steps.  
4. Match:
   - Stop: nearest our stop within N meters + name fuzzy optional  
   - Route: map Google line name/short name → `routes.code` via alias table or CSV `route_aliases.csv` (add in P2)  
5. Price matched BUS legs; sum.  
6. Cache plan 5–15 minutes for identical rounded lat/lng pairs.

**ToS:** When route geometry comes from Google, display on Google Map widgets (Android SDK / JS API).

**Cost:** India Maps Platform free monthly caps; cache aggressively; budget for growth.

**Fallback:** If Google fails, return 503 plan error with message; optional later `PLANNER_ENGINE=internal`.

---

## 8. UI LLD

### 8.1 Android Plan flow

Home → **Plan a trip** → Map (pick from/to or search) → Leg list + total → Confirm → Pay → Ticket (all legs).

### 8.2 Ticket screen (multi-leg)

- Large QR  
- Total ₹  
- Date/time  
- Scrollable legs (BUS with ₹, WALK with distance)  

### 8.3 Website

Same flow; CDN static; confirm < 2s on warm API. No laggy full reload after pay — navigate with confirm response body.

---

## 9. Security & payments

Same as Phase 1:

- Cumulative amount recalculated server-side from persisted legs  
- Confirm HMAC; webhook idempotent  
- One order per journey  

Walk never adds to payable total.

---

## 10. Phase 2 exit criteria

- [ ] Plan from/to returns BUS+WALK legs from **real Google** (`GOOGLE_ROUTES_API_KEY`)  
- [ ] Matched BUS legs priced from our DB  
- [ ] One payment = cumulative total (server reprice on create)  
- [ ] One ticket shows all legs  
- [ ] Android Plan + Ticket work  
- [ ] PWA Plan + Approve & pay + Ticket work  
- [ ] Unpriced leg blocks Pay safely (`unpriced_bus_legs`)  
- [ ] NFC Phase 1 path still works (regression)  

Integration deep dive: [GOOGLE-ROUTES-API-INTEGRATION.md](GOOGLE-ROUTES-API-INTEGRATION.md).

---

## 11. Risks

| Risk | Mitigation |
|------|------------|
| Google stop names ≠ our CSV | Alias table + lat/lng match; ops CSV updates |
| Routes API cost | Cache; monitor; India free tier for prototype |
| Free API cold start breaks <2s | Keep-warm or paid Render before demo |
| Transit coverage gaps | payable:false + clear UX |
