# Sample Bengaluru seed — multi-bus corridors

## Buses (dropdown)

| bus_code | route | name |
|----------|-------|------|
| DEMO001 | 335E | Majestic - Electronic City |
| DEMO002 | 335E | Majestic - Electronic City |
| DEMO003 | 335E | Majestic - Electronic City |
| DEMO004 | 201A | Majestic - Silk Board Express |
| DEMO005 | 201A | Majestic - Silk Board Express |

## Import into Neon

```powershell
cd c:\TheBus
.\backend\.venv\Scripts\activate
$env:PYTHONPATH="c:\TheBus\backend"
python scripts\import_transit.py --dir config\bengaluru
```

## Restart API

```powershell
cd c:\TheBus\backend
.\.venv\Scripts\activate
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

## Stops (10) on 335E; 201A uses Majestic→Silk subset

See `stops.csv`. Lat/lng stored for future Maps; booking UI uses From/To dropdowns (no GPS).
