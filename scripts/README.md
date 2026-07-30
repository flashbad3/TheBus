# Scripts

Run from the **repo root** with `backend` on `PYTHONPATH`.

Full catalog of docs: [docs/README.md](../docs/README.md) (reading order).

## Import transit CSVs

```powershell
cd c:\TheBus
$env:PYTHONPATH="c:\TheBus\backend"
python scripts\import_transit.py --dir config\bengaluru
```

Loads stops/routes/buses/fares/aliases into Neon. See [docs/07-transit-config.md](../docs/07-transit-config.md) and [config/bengaluru/SAMPLE-DATA.md](../config/bengaluru/SAMPLE-DATA.md).

## Regenerate Bengaluru fares (after editing route_stops)

Rebuilds `config/bengaluru/fares.csv` from hop distances (approximate BMTC-style ₹, not official tariff):

```powershell
cd c:\TheBus
.\backend\.venv\Scripts\activate
python scripts\generate_bengaluru_fares.py
python scripts\import_transit.py --dir config\bengaluru
```

Logic: for each route, every pair of stops with `seq_from < seq_to` gets  
`rupees = clamp(base + 5*(hops-1), 10, 70)`.

## Seed login users (hashed into `users` table)

Credentials live in **`config/demo_users.csv`** (not hardcoded in Python auth).  
The script hashes passwords and inserts rows; `POST /auth/login` verifies against `users.password_hash`.

```powershell
cd c:\TheBus
$env:PYTHONPATH="c:\TheBus\backend"
python scripts\seed_users.py --file config\demo_users.csv
```

Same seed also runs via `alembic upgrade head` (migration `0003_seed_users`).

Full Python explanations: [docs/LEARNING-GUIDE.md](../docs/LEARNING-GUIDE.md) **§3.10** · Phase 2 planner: **§19**.
