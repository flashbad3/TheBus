"""Regenerate config/bengaluru/fares.csv from route_stops hop distances.

BMTC-inspired approximate adult fares (NOT official tariff):
  rupees = clamp(base + 5*(hops-1), 10, 70)

Usage:
  python scripts/generate_bengaluru_fares.py
"""

from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "config" / "bengaluru"
BASE = {
    "335E": 10,
    "201A": 10,
    "500D": 15,
    "500DR": 15,
    "356C": 12,
    "V335E": 15,
    "43": 12,
    "43R": 12,
    "MF1": 15,
    "G4": 10,
}


def main() -> None:
    with (ROOT / "route_stops.csv").open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    by_route: dict[str, list[tuple[int, str]]] = {}
    for r in rows:
        by_route.setdefault(r["route_code"], []).append((int(r["sequence"]), r["stop_code"]))
    for rc in by_route:
        by_route[rc].sort()

    out: list[dict[str, str]] = []
    for rc, seqs in by_route.items():
        base = BASE.get(rc, 10)
        for i, (s1, c1) in enumerate(seqs):
            for s2, c2 in seqs[i + 1 :]:
                hops = s2 - s1
                rupees = min(70, max(10, base + 5 * (hops - 1)))
                out.append(
                    {
                        "route_code": rc,
                        "from_stop_code": c1,
                        "to_stop_code": c2,
                        "amount_rupees": str(rupees),
                    }
                )

    with (ROOT / "fares.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(
            fh, fieldnames=["route_code", "from_stop_code", "to_stop_code", "amount_rupees"]
        )
        w.writeheader()
        w.writerows(out)
    print(f"Wrote {len(out)} fare rows across {len(by_route)} routes -> {ROOT / 'fares.csv'}")


if __name__ == "__main__":
    main()
