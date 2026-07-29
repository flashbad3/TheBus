# Scripts

Run from the **repo root** with `backend` on `PYTHONPATH`.

## Import transit CSVs

```powershell
cd c:\TheBus
$env:PYTHONPATH="c:\TheBus\backend"
python scripts\import_transit.py --dir config\bengaluru
```

Loads stops/routes/buses/fares into Neon. See [docs/07-transit-config.md](../docs/07-transit-config.md).

## Seed login users (hashed into `users` table)

Credentials live in **`config/demo_users.csv`** (not hardcoded in Python auth).  
The script hashes passwords and inserts rows; `POST /auth/login` verifies against `users.password_hash`.

```powershell
cd c:\TheBus
$env:PYTHONPATH="c:\TheBus\backend"
python scripts\seed_users.py --file config\demo_users.csv
```

Same seed also runs via `alembic upgrade head` (migration `0003_seed_users`).

Full Python explanations: [docs/LEARNING-GUIDE.md](../docs/LEARNING-GUIDE.md) **§3.10**.
