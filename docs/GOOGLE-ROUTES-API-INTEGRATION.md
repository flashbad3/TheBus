# Google Routes API — Phase 2 integration guide (TheBus)

This document explains **how TheBus calls Google Routes (TRANSIT)**, **what we send**, **how we read bus codes and stops from the response**, **how we price legs from Neon**, and **which files changed**.

Related code: [`backend/app/services/planner.py`](../backend/app/services/planner.py)  
Product LLD: [`03-lld-phase2.md`](03-lld-phase2.md)  
Learning notes: [`LEARNING-GUIDE.md`](LEARNING-GUIDE.md) § Phase 2 Google Transit

---

## 1. What Google does vs what TheBus does

| Step | Who | Job |
|------|-----|-----|
| From → To (lat/lng) | Rider / app | Pick origin and destination |
| Which buses + transfer walks? | **Google Routes API** `travelMode: TRANSIT` | Path geometry, line names, board/alight stops |
| How much per BUS leg? | **TheBus Neon DB** (`routes`, `stops`, `fares`, `route_aliases`) | Match Google names → our IDs → fare paise |
| Show total + Approve & pay | Web / Android | UI |
| Charge once + one ticket | TheBus payments + tickets | Same as Phase 1 confirm flow |

**We do not use Google’s estimated transit fare for charging.** Fares always come from our `fares` table.

---

## 2. How to get a Google Routes API key (free trial / Maps Platform)

Official docs:

- [Get an API key](https://developers.google.com/maps/documentation/routes/get-api-key)
- [Get a transit route](https://developers.google.com/maps/documentation/routes/transit-route)

### Steps

1. Open [Google Cloud Console](https://console.cloud.google.com/) → create or select a project.
2. Link a **billing account** (Maps Platform free monthly credit usually covers prototypes / free trial).
3. **APIs & Services → Library** → enable **Routes API**.
4. **APIs & Services → Credentials → Create credentials → API key**.
5. Restrict the key:
   - **API restrictions:** Routes API only.
   - **Application restrictions:** optional IP for your laptop/server while developing.
6. Put the key in **local** env files only (never commit):

```env
# c:\TheBus\.env  AND  c:\TheBus\backend\.env
GOOGLE_ROUTES_API_KEY=your_key_here
PLANNER_ENGINE=google
```

7. Restart uvicorn so `Settings` reloads (`get_settings` is cached).

If the key is missing, `POST /api/v1/journeys/plan` returns **503** with a clear message. Runtime **does not** fall back to the old Majestic mock corridor (that code is **commented** in `planner.py` for learning only).

**Security:** If you pasted a key in chat or a ticket, rotate it in Cloud Console (create a new key, disable the old one).

---

## 3. HTTP call TheBus makes

**Endpoint:** `POST https://routes.googleapis.com/directions/v2:computeRoutes`

**Headers**

| Header | Value |
|--------|--------|
| `Content-Type` | `application/json` |
| `X-Goog-Api-Key` | `GOOGLE_ROUTES_API_KEY` |
| `X-Goog-FieldMask` | See below (required — no default fields) |

**Field mask (what we ask Google to return)**

```text
routes.legs.steps.travelMode,
routes.legs.steps.transitDetails,
routes.legs.steps.distanceMeters,
routes.legs.steps.staticDuration,
routes.legs.steps.polyline,
routes.legs.steps.navigationInstruction,
routes.legs.steps.startLocation,
routes.legs.steps.endLocation
```

Defined as `_TRANSIT_FIELD_MASK` in `planner.py`.

**JSON body (input parameters)**

```json
{
  "origin": {
    "location": { "latLng": { "latitude": 12.9767, "longitude": 77.5713 } }
  },
  "destination": {
    "location": { "latLng": { "latitude": 12.8452, "longitude": 77.6602 } }
  },
  "travelMode": "TRANSIT",
  "transitPreferences": {
    "allowedTravelModes": ["BUS"]
  },
  "departureTime": "2026-07-30T10:00:00Z"
}
```

| Field | Required | Meaning in TheBus |
|-------|----------|-------------------|
| `origin.location.latLng` | Yes | Rider start (from Plan UI / deep link) |
| `destination.location.latLng` | Yes | Rider end |
| `travelMode` | Yes | Always `TRANSIT` for Phase 2 |
| `transitPreferences.allowedTravelModes` | Yes (we set) | `["BUS"]` so we prefer buses for ticketing |
| `departureTime` | No | Optional RFC3339 from `PlanJourneyRequest.departure_time` |

Our public API wraps this as:

`POST /api/v1/journeys/plan`

```json
{
  "origin": { "lat": 12.9767, "lng": 77.5713 },
  "destination": { "lat": 12.8452, "lng": 77.6602 },
  "departure_time": null
}
```

---

## 4. Processing the Google response → bus codes and stops

Google returns (simplified):

```text
routes[]
  └─ legs[]
       └─ steps[]          ← we flatten these
            ├─ travelMode: WALK | TRANSIT | …
            ├─ transitDetails (if TRANSIT)
            │    ├─ stopDetails.departureStop { name, location.latLng }
            │    ├─ stopDetails.arrivalStop   { name, location.latLng }
            │    └─ transitLine { nameShort, name }   ← bus / line code candidates
            ├─ distanceMeters / staticDuration / polyline (WALK)
            └─ navigationInstruction.instructions
```

### 4.1 Flatten steps

`GoogleRoutesClient.compute_transit_route` takes **first** `routes[0]`, concatenates every leg’s `steps`, and returns that list.

### 4.2 Classify each step

| Google `travelMode` | TheBus `leg_type` | Pricing |
|---------------------|-------------------|---------|
| `WALK` | `WALK` | Always `amount_paise = 0` |
| `TRANSIT` (we requested BUS) | `BUS` | Fare from Neon if matched |

### 4.3 Extract bus code

From `step.transitDetails.transitLine`:

1. Prefer `nameShort` (e.g. `"335E"`)
2. Else `name` (e.g. `"Majestic - Electronic City"`)

Store raw value as `google_line_name` on the plan leg.

### 4.4 Match bus code → our `routes` row

1. Look up `route_aliases` (`config/bengaluru/route_aliases.csv` → table `route_aliases`)
2. Case / space normalized match (`find_route_alias_normalized`)
3. Else treat the Google string as `routes.code`
4. `get_route_by_code` / `get_route_by_code_normalized`

### 4.5 Match stops → our `stops` row

For departure and arrival Google stops:

1. Read `location.latLng`
2. Pick nearest TheBus stop within `BOARDING_RADIUS_METERS` (default 200)
3. If none: fuzzy name containment (`Kempegowda Bus Station` ↔ stop name)

### 4.6 Price each BUS leg

```text
get_fare(route_id, from_stop_id, to_stop_id) → amount_paise
```

- Success → add to `total_amount_paise`
- Failure → append leg `sequence` to `unpriced_bus_legs`, `payable = false`

### 4.7 Plan response (what the UI shows)

```json
{
  "planner_engine": "google",
  "legs": [
    {
      "sequence": 1,
      "leg_type": "BUS",
      "route_code": "335E",
      "google_line_name": "335E",
      "from_stop": { "id": "...", "name": "Kempegowda Bus Station", "lat": ..., "lng": ... },
      "to_stop": { "id": "...", "name": "Silk Board", ... },
      "amount_paise": 2200,
      "instructions": "..."
    },
    {
      "sequence": 2,
      "leg_type": "WALK",
      "amount_paise": 0,
      "walk_meters": 350
    }
  ],
  "total_amount_paise": 4400,
  "amount_display": "₹44",
  "payable": true,
  "unpriced_bus_legs": []
}
```

UI: list per-leg ₹ + **Total** → **Approve & pay** only if `payable`.

---

## 5. Approve & pay (after the customer confirms)

1. Client `POST /api/v1/journeys` with `source: "plan"`, legs snapshot, `total_amount_paise`
2. Server **`create_from_plan`** re-prices every BUS leg from Neon (ignores client paise for the order total)
3. If any BUS unpriced or totals disagree → **409**
4. Create Razorpay/mock order for **server sum**
5. Existing `POST /payments/confirm` → one ticket with **all** legs

---

## 6. Caching

Successful plans are stored in `planner_cache` for **15 minutes**.  
Cache key = hash of rounded lat/lng (4 decimals) + 10-minute time bucket.  
Purpose: cut duplicate Google billable calls during demos.

---

## 7. Code changes needed for this integration (file map)

| File | Change |
|------|--------|
| [`backend/app/services/planner.py`](../backend/app/services/planner.py) | Real Google client; FieldMask; BUS preference; match/price; `unpriced_bus_legs`; mock **commented**; **falls back to internal** |
| [`backend/app/services/internal_planner.py`](../backend/app/services/internal_planner.py) | Neon graph multi-leg when Google unavailable |
| [`backend/app/schemas/planner.py`](../backend/app/schemas/planner.py) | `unpriced_bus_legs` on response |
| [`backend/app/repositories/transit.py`](../backend/app/repositories/transit.py) | Normalized alias + route code lookup |
| [`backend/app/services/journey.py`](../backend/app/services/journey.py) | Server-side reprice in `create_from_plan` |
| [`backend/app/core/settings.py`](../backend/app/core/settings.py) | Already has `google_routes_api_key` |
| [`.env` / `backend/.env`](../.env.example) | Set `GOOGLE_ROUTES_API_KEY` locally |
| [`config/bengaluru/route_aliases.csv`](../config/bengaluru/route_aliases.csv) | Extra Google line name → route code rows |
| [`web/src/App.tsx`](../web/src/App.tsx) / [`api.ts`](../web/src/api.ts) | Plan UI: per-leg fares, unpriced warning, Approve & pay |
| Android `PlanTripScreen` + `PlanResponse` | Same fields for mobile |
| [`backend/tests/fixtures/google_transit_steps.json`](../backend/tests/fixtures/google_transit_steps.json) | CI fixture (no live Google in pytest) |
| [`backend/tests/conftest.py`](../backend/tests/conftest.py) | Patches `compute_transit_route` to fixture |

### Ops when Google returns unknown buses

If `payable: false` and `unpriced_bus_legs` is non-empty:

1. Note `google_line_name` and stop names/latlng from the plan response  
2. Add stop / route / fare rows under `config/bengaluru/`  
3. Add alias row if Google’s line name ≠ your `routes.code`  
4. Re-import: `python scripts/import_transit.py` (or your usual import)  
5. Plan again  

---

## 8. Manual smoke test (with your free-trial key)

```powershell
# 1) Set key in .env / backend/.env, then:
cd c:\TheBus\backend
.\.venv\Scripts\activate
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# 2) Bruno or curl:
# POST http://127.0.0.1:8000/api/v1/journeys/plan
# body: origin Majestic lat/lng, destination Electronic City lat/lng
```

Expect `planner_engine: "google"` and real step names from Google.  
Legs only become `payable: true` when every BUS leg matches seeded fares.

Web: http://127.0.0.1:5173/plan → **Plan Majestic → Electronic City** → **Approve & pay**.

---

## 8b. Internal DB fallback (no key / Google down)

When Google cannot run (empty `GOOGLE_ROUTES_API_KEY`, HTTP 503, permission/billing errors, or no transit route), [`PlannerService.plan`](../backend/app/services/planner.py) calls [`InternalPlanner`](../backend/app/services/internal_planner.py):

1. Snap origin/destination lat/lng to nearest Neon stops (`BOARDING_RADIUS_METERS`)
2. Explore same-route and **common-stop** transfers (up to `PLANNER_MAX_TRANSFERS`, default **4**)
3. **Always choose the combination with the lowest total fare** (tie-break: fewer transfers)
4. Return `planner_engine: "internal"` with priced BUS legs

**10-route seed** + 3–4 leg example (Yelahanka→EC): [`config/bengaluru/SAMPLE-DATA.md`](../config/bengaluru/SAMPLE-DATA.md).

---

## 9. Errors cheat sheet

| HTTP | Meaning |
|------|---------|
| 200 + `planner_engine: internal` | Google skipped/failed; Neon graph used |
| 503 | (Rare on `/plan`) Only if something else fails; Google errors usually fall back |
| 409 | No internal path either (snap failed or no graph path) / create-from-plan amount mismatch |
| 200 + `payable: false` | Path found but one or more BUS legs unpriced in Neon |

---

## 10. Commented mock (learning only)

In `GoogleRoutesClient`, the old `_mock_steps` Majestic→Silk→EC path is **commented**, not deleted.  
Comments in code explain how to re-enable for offline UI only. Production / demos with a key must use live Google.
