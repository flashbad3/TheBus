"""CLI: python -m scripts.import_transit --dir config/bengaluru"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.core.db import SessionLocal  # noqa: E402
from app.services.config_import import ConfigImportError, ConfigImportService  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Import TheBus transit CSVs")
    parser.add_argument("--dir", default=str(ROOT / "config" / "bengaluru"))
    args = parser.parse_args()
    db = SessionLocal()
    try:
        result = ConfigImportService(db).import_dir(Path(args.dir))
        print(result)
        return 0
    except ConfigImportError as exc:
        print(f"Import failed: {exc}", file=sys.stderr)
        db.rollback()
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
