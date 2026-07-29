"""CLI: insert users from config/demo_users.csv into Neon (hashed passwords).

  python scripts/seed_users.py
  python scripts/seed_users.py --file config/demo_users.csv
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.core.db import SessionLocal  # noqa: E402
from app.services.user_seed import seed_users_from_csv  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed TheBus users from CSV into the users table")
    parser.add_argument(
        "--file",
        default=str(ROOT / "config" / "demo_users.csv"),
        help="CSV with username,password,phone,display_name,email,bio",
    )
    args = parser.parse_args()
    db = SessionLocal()
    try:
        result = seed_users_from_csv(db, Path(args.file))
        print(result)
        return 0
    except Exception as exc:
        print(f"Seed failed: {exc}", file=sys.stderr)
        db.rollback()
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
