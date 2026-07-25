# TheBus — Transit Config (CSV)

Configurable buses, stops, destination fares. Not hardcoded in the app.

## Files (`config/bengaluru/`)

| File | Columns |
|------|---------|
| `stops.csv` | stop_code,name,lat,lng |
| `routes.csv` | route_code,name |
| `route_stops.csv` | route_code,stop_code,sequence |
| `buses.csv` | bus_code,route_code,active |
| `fares.csv` | route_code,from_stop_code,to_stop_code,amount_rupees |
| `route_aliases.csv` (P2) | google_line_name,route_code |

## Fare rule

Only valid when `to.sequence > from.sequence` on that route. Amount stored as paise in DB.

## Import

```bash
python -m scripts.import_transit --dir config/bengaluru
```

All-or-nothing validation; bumps `config_version`.

## Phase 2

Same fare tables price each Google BUS leg after stop/route match. Unmatched BUS → plan shown, Pay disabled.
