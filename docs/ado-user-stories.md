# TheBus — ADO-Style Product Backlog & User Stories

**Project:** TheBus (Bengaluru digital bus tickets)  
**Format:** Azure DevOps–style Epics → Features → User Stories → Tasks  
**Estimation:** Story points are relative (1 ≈ half day for one developer). Timeline below is calendar days for a small team (1–2 people).

---

## 1. Timeline overview

```
Week view (approx.)

Day 1-7      Phase 1 Development (+ agile test each story)
Day 8-12     Integration / hardening test (Phase 1 exit gate)
Day 13-27    Phase 2 Development (+ agile test each story)   [10-15 days]
```

| Stage | Calendar | Focus |
|-------|----------|-------|
| **Phase 1 Development** | **5–7 days** | DB, API, payments, Android NFC booking, Current/Past |
| **Integration Testing** | **5 days** | E2E, pay→ticket SLA, regression, seed data, bugfix |
| **Phase 2 Development** | **10–15 days** | Google plan, multi-leg ticket, map, website |
| **Agile testing** | Continuous | Each user story has Given/When/Then; test while coding, not only at end |

**Suggested calendar total:** ~20–27 days to Phase 2 demo.

---

## 2. Area Paths / Boards (ADO setup)

| Area | Purpose |
|------|---------|
| `TheBus\Phase1\Database` | Schema, migrations, seed |
| `TheBus\Phase1\API` | FastAPI endpoints |
| `TheBus\Phase1\Payments` | Razorpay |
| `TheBus\Phase1\Android` | Compose app |
| `TheBus\Phase1\Integration` | Merge vertical slice |
| `TheBus\Test\Phase1Gate` | 5-day test window |
| `TheBus\Phase2\Planner` | Google Routes |
| `TheBus\Phase2\API` | Plan + multi-leg journey |
| `TheBus\Phase2\Android` | Plan map UI |
| `TheBus\Phase2\Web` | PWA |
| `TheBus\Phase2\Integration` | Merge multi-leg + web |

**Tags:** `db`, `api`, `payment`, `android`, `web`, `nfc`, `config`, `test`, `p1`, `p2`

---

## 3. Epics

| ID | Epic | Phase |
|----|------|-------|
| E1 | Transit configuration & database foundation | P1 |
| E2 | Booking & ticket APIs | P1 |
| E3 | Secure fast payments | P1 |
| E4 | Android rider app (NFC ticket) | P1 |
| E5 | Phase 1 vertical slice & quality gate | P1 + Test |
| E6 | Google-assisted journey planning | P2 |
| E7 | Cumulative multi-leg ticket | P2 |
| E8 | Maps UI (Android + Web) | P2 |
| E9 | Phase 2 vertical slice & demo | P2 |

---

## 4. Phase 1 user stories (5–7 days)

Target velocity: complete a thin vertical slice by day 5–6; day 7 buffer.

### Feature F1.1 — Database (Area: Phase1\Database)

#### US-P1-DB-01 — Create core transit tables
**As a** developer  
**I want** Postgres tables for stops, routes, route_stops, buses, fares  
**So that** bus codes and destination fares are configurable without app releases  

**Acceptance criteria:**
- [ ] Alembic migration creates all transit tables  
- [ ] Unique constraints on `bus_code`, fare (route, from, to)  
- [ ] Money columns are integer paise  
- [ ] Stops include lat/lng  

**Tasks:** migration · models · indexes · review  
**Points:** 3 · **Tags:** `db` `p1` `config`

---

#### US-P1-DB-02 — Create journey, payment, ticket tables (journey-ready)
**As a** developer  
**I want** journey, journey_legs, payments, tickets tables  
**So that** Phase 1 books one leg and Phase 2 can add legs without schema rewrite  

**Acceptance criteria:**
- [ ] One journey can have many legs (P1 inserts 1)  
- [ ] `leg_type` supports BUS (WALK column allowed nullable)  
- [ ] One payment per journey; one ticket per journey  
- [ ] Repository layer used (no raw SQL in routers)  

**Tasks:** migration · repositories · unit tests  
**Points:** 5 · **Tags:** `db` `p1`

---

#### US-P1-DB-03 — CSV import for Bengaluru seed data
**As an** operator  
**I want** to load stops/routes/buses/fares from CSV  
**So that** I can change fares and bus codes without coding  

**Acceptance criteria:**
- [ ] Import script validates and upserts atomically  
- [ ] Bad CSV fails with clear errors (no partial write)  
- [ ] `config_version` increments  
- [ ] Sample `config/bengaluru/*.csv` included  

**Tasks:** CSV schemas · import CLI · sample data · docs  
**Points:** 3 · **Tags:** `db` `config` `p1`

---

### Feature F1.2 — API (Area: Phase1\API)

#### US-P1-API-01 — Bus context endpoint
**As a** rider app  
**I want** `GET /buses/{bus_code}/context` with lat/lng  
**So that** I receive boarding stop and next stops with fares  

**Acceptance criteria:**
- [ ] Returns destinations only after boarding sequence  
- [ ] Each destination includes `amount_paise`  
- [ ] Unknown bus_code → 404  
- [ ] OpenAPI documents the response  

**Tasks:** router · service · tests  
**Points:** 5 · **Tags:** `api` `p1`

---

#### US-P1-API-02 — Create journey + Razorpay order
**As a** rider app  
**I want** `POST /journeys` to create a single-leg journey and payment order  
**So that** checkout can start with a server-trusted amount  

**Acceptance criteria:**
- [ ] Creates journey + 1 BUS leg  
- [ ] Amount taken from fares table (not client)  
- [ ] Returns `order_id`, `amount_paise`, public key id  
- [ ] Status `PENDING_PAYMENT`  

**Tasks:** journey service · Razorpay order create · tests  
**Points:** 5 · **Tags:** `api` `payment` `p1`

---

#### US-P1-API-03 — List Current and Past tickets
**As a** rider  
**I want** `GET /tickets?scope=current|past`  
**So that** I can see active and old tickets  

**Acceptance criteria:**
- [ ] Current = ISSUED and not expired  
- [ ] Past = USED/EXPIRED/past validity  
- [ ] Ticket payload includes `legs[]` (length 1 in P1)  

**Tasks:** query · DTO · tests  
**Points:** 3 · **Tags:** `api` `p1`

---

### Feature F1.3 — Payments (Area: Phase1\Payments)

#### US-P1-PAY-01 — Payment confirm under 2 seconds
**As a** rider  
**I want** `POST /payments/confirm` to verify Razorpay signature and issue my ticket quickly  
**So that** I am not stuck waiting after UPI success  

**Acceptance criteria:**
- [ ] HMAC verified server-side  
- [ ] Ticket created in same DB transaction as payment PAID  
- [ ] Full ticket returned in confirm response (no extra GET required)  
- [ ] Idempotent on `payment_id`  
- [ ] Warm-path p95 issue time budget documented (< 2s including network)  

**Tasks:** confirm service · timing log · tests with test signatures  
**Points:** 5 · **Tags:** `payment` `api` `p1`

---

#### US-P1-PAY-02 — Razorpay webhook backup
**As a** system  
**I want** webhook handling that issues ticket if app died after pay  
**So that** paid users always get a ticket  

**Acceptance criteria:**
- [ ] Webhook signature validated  
- [ ] If ticket exists → 200 no-op  
- [ ] If paid and no ticket → issue ticket  

**Tasks:** webhook router · idempotency tests  
**Points:** 3 · **Tags:** `payment` `p1`

---

### Feature F1.4 — Android (Area: Phase1\Android)

#### US-P1-AND-01 — Minimal shell: Home + My Tickets
**As a** rider  
**I want** a simple app with Home and My Tickets (Current/Past)  
**So that** I can start booking and see history  

**Acceptance criteria:**
- [ ] Bottom nav: Home, My Tickets, Account  
- [ ] Empty states for Current/Past  
- [ ] Minimal theme (fast, uncluttered)  

**Tasks:** Compose nav · theme · Room stub  
**Points:** 3 · **Tags:** `android` `p1`

---

#### US-P1-AND-02 — NFC / bus code → stop list
**As a** rider  
**I want** to tap NFC or enter bus code and see next stops with fares  
**So that** I can pick my destination quickly  

**Acceptance criteria:**
- [ ] NFC opens booking with bus_code  
- [ ] Manual code entry works  
- [ ] GPS used for boarding stop with manual fallback  
- [ ] Destination list shows fare  

**Tasks:** NFC module · location · booking UI · API client  
**Points:** 8 · **Tags:** `android` `nfc` `p1`

---

#### US-P1-AND-03 — Pay and show ticket
**As a** rider  
**I want** to pay with Razorpay and see my QR ticket immediately  
**So that** I can show the conductor without delay  

**Acceptance criteria:**
- [ ] Checkout uses server order_id only  
- [ ] On success calls confirm and opens Ticket screen from response  
- [ ] Ticket stored in Room  
- [ ] Issuing UI max ~2s then retry/check My Tickets  

**Tasks:** Razorpay SDK · confirm call · ticket UI · QR render  
**Points:** 5 · **Tags:** `android` `payment` `p1`

---

### Feature F1.5 — Easy merge / vertical slice (Area: Phase1\Integration)

#### US-P1-INT-01 — End-to-end demo path on seed data
**As a** stakeholder  
**I want** one happy path from NFC/code → pay (test) → ticket → Current list  
**So that** Phase 1 is demonstrable as a single merged slice  

**Acceptance criteria:**
- [ ] Seed buses/fares loaded  
- [ ] Documented demo script (bus_code, test UPI)  
- [ ] All P1 services wired in one environment (local or Render+Neon)  
- [ ] No critical bugs on happy path  

**Tasks:** env compose · demo script · smoke test checklist  
**Points:** 5 · **Tags:** `test` `p1` `api` `db` `payment` `android`

---

#### US-P1-INT-02 — Coding standards & CI smoke
**As a** team  
**I want** lint/test CI on backend  
**So that** merges stay clean during the short Phase 1 window  

**Acceptance criteria:**
- [ ] Ruff/pytest (or equivalent) in CI  
- [ ] `.env.example` committed; secrets not committed  

**Points:** 2 · **Tags:** `test` `p1`

---

### Phase 1 suggested day plan

| Day | Stories (example) |
|-----|-------------------|
| 1 | US-P1-DB-01, US-P1-DB-02 start |
| 2 | US-P1-DB-03, US-P1-API-01 |
| 3 | US-P1-API-02, US-P1-PAY-01 start |
| 4 | US-P1-PAY-01/02, US-P1-AND-01 |
| 5 | US-P1-AND-02 |
| 6 | US-P1-AND-03, US-P1-INT-01 |
| 7 | Buffer, US-P1-INT-02, bugfix |

---

## 5. Integration testing phase (5 days) — Phase 1 gate

**Epic E5 / Area:** `TheBus\Test\Phase1Gate`  
**Entry:** Phase 1 stories Done.  
**Exit:** Signed Phase 1 exit checklist → start Phase 2.

### US-T1-01 — E2E payment & ticket SLA
**As a** QA  
**I want** to verify pay→ticket under 2s on a warm API  
**So that** riders are not irritated by lag  

**Acceptance criteria:**
- [ ] 20 test payments (success + failure UPI test IDs)  
- [ ] Measure confirm latency; document cold-start caveat  
- [ ] Idempotent double-confirm tested  

**Points:** 3 · **Tags:** `test` `payment`

---

### US-T1-02 — NFC / bus code / GPS edge cases
**Acceptance criteria:**
- [ ] Invalid bus code  
- [ ] GPS denied → manual boarding  
- [ ] No fare pair → Pay hidden  

**Points:** 3 · **Tags:** `test` `android`

---

### US-T1-03 — Current / Past correctness
**Acceptance criteria:**
- [ ] Expire a ticket (or manipulate valid_until) → moves to Past  
- [ ] Ticket detail shows legs[]  

**Points:** 2 · **Tags:** `test`

---

### US-T1-04 — Config import regression
**Acceptance criteria:**
- [ ] Re-import updated fares reflected in context API without redeploying app  
- [ ] Invalid CSV rejected  

**Points:** 2 · **Tags:** `test` `config`

---

### US-T1-05 — Security smoke
**Acceptance criteria:**
- [ ] Confirm with bad signature rejected  
- [ ] Client-tampered amount ignored  
- [ ] Secrets not in APK  

**Points:** 3 · **Tags:** `test` `payment`

---

### US-T1-06 — Bug bash & Phase 1 exit report
**Acceptance criteria:**
- [ ] All Sev1/Sev2 fixed or deferred with owner  
- [ ] Exit report links to LLD Phase 1 checklist  

**Points:** 3 · **Tags:** `test`

**Day plan (test window):** Day1 PAY SLA · Day2 NFC/GPS · Day3 Tickets/Config · Day4 Security · Day5 Bug bash + exit.

---

## 6. Phase 2 user stories (10–15 days)

### Feature F2.1 — Planner API (Area: Phase2\Planner / API)

#### US-P2-API-01 — Google Routes TRANSIT client
**As a** backend  
**I want** to call Google Routes with transit mode  
**So that** we get bus + walk steps for a from/to  

**Acceptance criteria:**
- [ ] Server-side API key  
- [ ] Parses BUS and WALK steps  
- [ ] Errors handled when no transit  

**Points:** 5 · **Tags:** `api` `p2`

---

#### US-P2-API-02 — Match Google steps to our stops/routes/fares
**As a** system  
**I want** to map Google legs to our fare rows  
**So that** TheBus can charge the exact amount  

**Acceptance criteria:**
- [ ] Lat/lng (+ optional alias) matching  
- [ ] `payable false` if any BUS leg unpriced  
- [ ] Cumulative total = sum(BUS fares)  

**Points:** 8 · **Tags:** `api` `db` `p2`

---

#### US-P2-API-03 — `POST /journeys/plan` and create multi-leg journey
**As a** client  
**I want** plan + create journey with N legs  
**So that** one Razorpay order covers the cumulative total  

**Acceptance criteria:**
- [ ] Plan response includes legs + total  
- [ ] Create persists all legs  
- [ ] Existing `/payments/confirm` issues **one** ticket with all legs  

**Points:** 5 · **Tags:** `api` `payment` `p2`

---

#### US-P2-DB-01 — Route aliases & planner cache (optional but recommended)
**As an** operator  
**I want** route alias CSV / cache table  
**So that** Google line names match our codes and plans stay fast  

**Points:** 3 · **Tags:** `db` `p2`

---

### Feature F2.2 — Android plan UI (Area: Phase2\Android)

#### US-P2-AND-01 — Plan trip on map (from / to)
**As a** rider  
**I want** to enter source and destination on a map  
**So that** I see which buses to board and where to walk  

**Acceptance criteria:**
- [ ] Google Map shows route polylines  
- [ ] Leg list shows BUS and WALK  
- [ ] Total ₹ shown; Pay disabled if not payable  

**Points:** 8 · **Tags:** `android` `p2`

---

#### US-P2-AND-02 — Multi-leg ticket UI
**As a** rider  
**I want** one ticket showing cumulative amount and every leg  
**So that** I have a single proof of payment for the whole trip  

**Acceptance criteria:**
- [ ] One QR  
- [ ] Total amount  
- [ ] Scrollable legs (BUS with ₹, WALK with distance)  
- [ ] Appears under Current  

**Points:** 3 · **Tags:** `android` `p2`

---

#### US-P2-AND-03 — Phase 1 NFC path regression
**As a** rider  
**I want** on-bus NFC booking to still work  
**So that** Phase 2 does not break Phase 1  

**Points:** 2 · **Tags:** `android` `test` `p2`

---

### Feature F2.3 — Website (Area: Phase2\Web)

#### US-P2-WEB-01 — Fast PWA shell
**As a** rider on mobile browser  
**I want** a fast-loading site  
**So that** I do not feel lag vs the app  

**Acceptance criteria:**
- [ ] Static hosting + CDN  
- [ ] Maps JS lazy-loaded only on Plan  
- [ ] Service worker caches shell  

**Points:** 5 · **Tags:** `web` `p2`

---

#### US-P2-WEB-02 — Plan → Pay → Ticket on web
**As a** rider  
**I want** the same plan and payment flow on the website  
**So that** I can book without installing the app  

**Acceptance criteria:**
- [ ] Uses same `/api/v1`  
- [ ] Razorpay Checkout.js + confirm  
- [ ] Ticket with legs; Current/Past  

**Points:** 8 · **Tags:** `web` `payment` `p2`

---

#### US-P2-WEB-03 — Deep link plan URL
**As a** rider  
**I want** `https://thebus.app/plan?from=&to=` to open the plan screen  
**So that** shared links work (not Maps in-app Pay)  

**Points:** 2 · **Tags:** `web` `p2`

---

### Feature F2.4 — Easy merge Phase 2 (Area: Phase2\Integration)

#### US-P2-INT-01 — End-to-end multi-leg demo
**As a** stakeholder  
**I want** a demo: map plan (2 buses + walk) → one payment → one ticket with legs — on Android and Web  
**So that** Phase 2 is complete  

**Acceptance criteria:**
- [ ] Demo corridor with fares configured for both BUS legs  
- [ ] Cumulative amount correct  
- [ ] Walk leg visible, ₹0  
- [ ] Phase 1 NFC still green  

**Points:** 5 · **Tags:** `test` `p2`

---

#### US-P2-INT-02 — Agile test pack for Phase 2
**Acceptance criteria:**
- [ ] Unpriced BUS leg blocks Pay  
- [ ] Google failure UX  
- [ ] Confirm still < 2s warm path  
- [ ] Web performance checklist (lazy map, no double fetch after pay)  

**Points:** 5 · **Tags:** `test` `p2`

---

### Phase 2 suggested day plan (15-day max)

| Days | Focus |
|------|--------|
| 1–2 | US-P2-API-01, start match |
| 3–4 | US-P2-API-02, US-P2-API-03 |
| 5 | US-P2-DB-01, plan cache |
| 6–8 | US-P2-AND-01, US-P2-AND-02 |
| 9–11 | US-P2-WEB-01, US-P2-WEB-02 |
| 12 | US-P2-WEB-03, US-P2-AND-03 |
| 13–14 | US-P2-INT-01, US-P2-INT-02 |
| 15 | Buffer / demo polish |

Compress to 10 days by parallelizing Android + Web after API-03 is Done.

---

## 7. Definition of Ready / Done

### Ready
- Linked to LLD section  
- Acceptance criteria written  
- Dependencies known (e.g. DB before API)  

### Done
- Code merged  
- Unit/API tests or checklist for UI  
- Agile test notes attached  
- No Sev1 open for that story  

---

## 8. Dependency graph (merge order)

```
P1:  DB-01 → DB-02 → DB-03
              ↓
           API-01 → API-02 → PAY-01 → PAY-02
              ↓                ↓
           AND-01 → AND-02 → AND-03 → INT-01

     [5-day Test Gate T1-*]

P2:  API-01 → API-02 → API-03 → AND-01/WEB-01
                         ↓
                      AND-02 / WEB-02 → INT-01
```

**Rule:** Do not start Android pay UI before PAY-01; do not start P2 map UI before `/journeys/plan` returns priced legs.

---

## 9. How to import into Azure DevOps

1. Create project **TheBus**  
2. Create Area Paths as in section 2  
3. Create Epics E1–E9  
4. Create Iterations: `P1-Sprint`, `P1-Test`, `P2-Sprint`  
5. Add each **US-*** as User Story under the Feature; copy Acceptance Criteria into Description  
6. Tag with `p1`/`p2` and layer tags  
7. Set Iteration dates to match section 1  

Optional CSV columns for bulk import:  
`ID,Title,Work Item Type,Area Path,Iteration Path,Story Points,Tags,Description`

---

## 10. Traceability to LLD

| Stories | LLD |
|---------|-----|
| US-P1-DB-* | [03-lld-phase1.md](03-lld-phase1.md) §3 |
| US-P1-API-* | [03-lld-phase1.md](03-lld-phase1.md) §4 |
| US-P1-PAY-* | [03-lld-phase1.md](03-lld-phase1.md) §7 |
| US-P1-AND-* | [03-lld-phase1.md](03-lld-phase1.md) §8 |
| US-T1-* | Phase 1 exit criteria §11 |
| US-P2-* | [03-lld-phase2.md](03-lld-phase2.md) |

---

## 11. Success metrics

| Metric | Target |
|--------|--------|
| Phase 1 demo | NFC/code → ticket in one run |
| Pay→ticket | < 2s after success (warm) |
| Phase 2 demo | 2-bus+walk → one ₹ total → one ticket with legs |
| Config | Fare change via CSV without app release |
| Clients | Same API for Android and Web |
