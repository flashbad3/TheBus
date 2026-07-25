# Phase 1 exit gate checklist (Days 8–12)

Run against local API (`uvicorn` + seed data). Mark when done.

## US-T1-01 — Pay → ticket SLA
- [ ] 20 test confirms (mock Razorpay signatures) measured via `X-TheBus-Confirm-Ms`
- [ ] Document cold-start caveat (first request after wake may exceed 2s)
- [ ] Double-confirm same `payment_id` returns same ticket (idempotent)

**Automated:** `pytest tests/test_phase1_gate.py::test_confirm_sla_and_idempotency`

## US-T1-02 — NFC / bus code / GPS edge cases
- [ ] Invalid bus code → 404
- [ ] GPS denied → boarding falls back (first stop or manual `boarding_stop_id`)
- [ ] No fare pair → destination omitted / Pay hidden on client

**Automated:** `test_invalid_bus`, `test_manual_boarding_fallback`, `test_no_fare_omitted`

## US-T1-03 — Current / Past
- [ ] Expire ticket (`valid_until` past) → appears in Past
- [ ] Ticket detail includes `legs[]`

## US-T1-04 — Config import regression
- [ ] Re-import updated fares → context API reflects new amount without app redeploy
- [ ] Invalid CSV rejected (no partial write)

## US-T1-05 — Security smoke
- [ ] Bad confirm signature → 400
- [ ] Client amount ignored (server uses fare table)
- [ ] No Razorpay secret in Android APK / web bundle

## US-T1-06 — Bug bash & exit report
- [ ] Sev1/Sev2 fixed or deferred with owner
- [ ] Link this checklist + LLD Phase 1 §11

**Exit:** All automated gate tests green + manual NFC on device signed off.
