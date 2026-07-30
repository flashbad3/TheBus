# Bengaluru seed — 10 BMTC-inspired routes (end-to-end connectivity)

Fares are **approximate** (not official BMTC tariff). Regenerate with:

`python scripts/generate_bengaluru_fares.py`

## 10 routes

| Code | Corridor | Demo bus |
|------|----------|----------|
| 335E | Majestic → Electronic City | DEMO001–003 |
| 201A | Majestic → Silk Board | DEMO004–005 |
| 500D | Banashankari → Hebbal (via Silk) | DEMO006 |
| 500DR | Hebbal → Banashankari (ORR reverse) | DEMO007 |
| 356C | Marathahalli → ECP1 (via Silk) | DEMO008 |
| V335E | Majestic → ITPL | DEMO009 |
| 43 | Majestic → Yelahanka | DEMO010 |
| 43R | Yelahanka → Majestic | DEMO011 |
| MF1 | Majestic → Whitefield / ITPL | DEMO012 |
| G4 | Shivajinagar → Banashankari | DEMO013 |

## Same-route vs multi-leg

| From | To | Expected |
|------|-----|----------|
| Majestic | Electronic City | **1 leg** `335E` (cheapest direct) |
| Banashankari | Electronic City | **2 legs** e.g. `500D`→Silk→`335E` |
| Yelahanka | Electronic City | **3–4 legs** e.g. `43R`→Hebbal→`500DR`→Silk→`335E` |

Internal planner always picks the **lowest total fare** among paths with ≤ `PLANNER_MAX_TRANSFERS` (default 4).

## Import

```powershell
cd c:\TheBus
.\backend\.venv\Scripts\activate
$env:PYTHONPATH="c:\TheBus\backend"
python scripts\generate_bengaluru_fares.py
python scripts\import_transit.py --dir config\bengaluru
```
