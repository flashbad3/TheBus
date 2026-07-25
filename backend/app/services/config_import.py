from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.models.bus import Bus
from app.models.config_import import ConfigImport
from app.models.fare import Fare
from app.models.route import Route, RouteAlias, RouteStop
from app.models.stop import Stop


class ConfigImportError(ValueError):
    pass


class ConfigImportService:
    REQUIRED = ("stops.csv", "routes.csv", "route_stops.csv", "buses.csv", "fares.csv")

    def __init__(self, db: Session) -> None:
        self.db = db

    def import_dir(self, directory: Path, source: str | None = None) -> dict[str, Any]:
        directory = Path(directory)
        for name in self.REQUIRED:
            if not (directory / name).exists():
                raise ConfigImportError(f"Missing required file: {name}")

        stops_rows = self._read_csv(directory / "stops.csv")
        routes_rows = self._read_csv(directory / "routes.csv")
        route_stops_rows = self._read_csv(directory / "route_stops.csv")
        buses_rows = self._read_csv(directory / "buses.csv")
        fares_rows = self._read_csv(directory / "fares.csv")
        aliases_path = directory / "route_aliases.csv"
        alias_rows = self._read_csv(aliases_path) if aliases_path.exists() else []

        self._validate(stops_rows, routes_rows, route_stops_rows, buses_rows, fares_rows)

        # Determine next config version
        max_ver = self.db.query(Route.config_version).order_by(Route.config_version.desc()).first()
        next_ver = (int(max_ver[0]) + 1) if max_ver else 1

        stop_by_code: dict[str, Stop] = {}
        for row in stops_rows:
            code = row["stop_code"].strip()
            stop = self.db.query(Stop).filter(Stop.code == code).one_or_none()
            if stop is None:
                stop = Stop(
                    code=code,
                    name=row["name"].strip(),
                    lat=float(row["lat"]),
                    lng=float(row["lng"]),
                )
                self.db.add(stop)
            else:
                stop.name = row["name"].strip()
                stop.lat = float(row["lat"])
                stop.lng = float(row["lng"])
            stop_by_code[code] = stop
        self.db.flush()

        route_by_code: dict[str, Route] = {}
        for row in routes_rows:
            code = row["route_code"].strip()
            route = self.db.query(Route).filter(Route.code == code).one_or_none()
            if route is None:
                route = Route(code=code, name=row["name"].strip(), active=True, config_version=next_ver)
                self.db.add(route)
            else:
                route.name = row["name"].strip()
                route.config_version = next_ver
                route.active = True
            route_by_code[code] = route
        self.db.flush()

        # Replace route_stops for imported routes
        for route in route_by_code.values():
            self.db.query(RouteStop).filter(RouteStop.route_id == route.id).delete()
        self.db.flush()

        for row in route_stops_rows:
            route = route_by_code[row["route_code"].strip()]
            stop = stop_by_code[row["stop_code"].strip()]
            self.db.add(
                RouteStop(route_id=route.id, stop_id=stop.id, sequence=int(row["sequence"]))
            )
        self.db.flush()

        for row in buses_rows:
            bus_code = row["bus_code"].strip()
            route = route_by_code[row["route_code"].strip()]
            active = str(row.get("active", "true")).strip().lower() in {"1", "true", "yes", "y"}
            bus = self.db.query(Bus).filter(Bus.bus_code == bus_code).one_or_none()
            if bus is None:
                self.db.add(Bus(bus_code=bus_code, route_id=route.id, active=active))
            else:
                bus.route_id = route.id
                bus.active = active
        self.db.flush()

        # Upsert fares for imported routes (delete old for those routes then insert)
        for route in route_by_code.values():
            self.db.query(Fare).filter(Fare.route_id == route.id).delete()
        self.db.flush()

        for row in fares_rows:
            route = route_by_code[row["route_code"].strip()]
            from_stop = stop_by_code[row["from_stop_code"].strip()]
            to_stop = stop_by_code[row["to_stop_code"].strip()]
            rupees = float(row["amount_rupees"])
            amount_paise = int(round(rupees * 100))
            self.db.add(
                Fare(
                    route_id=route.id,
                    from_stop_id=from_stop.id,
                    to_stop_id=to_stop.id,
                    amount_paise=amount_paise,
                )
            )

        for row in alias_rows:
            gname = row["google_line_name"].strip()
            rcode = row["route_code"].strip()
            alias = (
                self.db.query(RouteAlias)
                .filter(RouteAlias.google_line_name == gname)
                .one_or_none()
            )
            if alias is None:
                self.db.add(RouteAlias(google_line_name=gname, route_code=rcode))
            else:
                alias.route_code = rcode

        row_counts = {
            "stops": len(stops_rows),
            "routes": len(routes_rows),
            "route_stops": len(route_stops_rows),
            "buses": len(buses_rows),
            "fares": len(fares_rows),
            "route_aliases": len(alias_rows),
        }
        record = ConfigImport(
            source=source or str(directory),
            config_version=next_ver,
            row_counts=row_counts,
        )
        self.db.add(record)
        self.db.commit()
        return {"config_version": next_ver, "row_counts": row_counts}

    def _read_csv(self, path: Path) -> list[dict[str, str]]:
        with path.open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        if not rows:
            raise ConfigImportError(f"{path.name} is empty")
        return rows

    def _validate(
        self,
        stops: list[dict[str, str]],
        routes: list[dict[str, str]],
        route_stops: list[dict[str, str]],
        buses: list[dict[str, str]],
        fares: list[dict[str, str]],
    ) -> None:
        stop_codes = {r["stop_code"].strip() for r in stops}
        route_codes = {r["route_code"].strip() for r in routes}
        if len(stop_codes) != len(stops):
            raise ConfigImportError("Duplicate stop_code")
        if len(route_codes) != len(routes):
            raise ConfigImportError("Duplicate route_code")

        seq_map: dict[tuple[str, str], int] = {}
        for r in route_stops:
            rc, sc = r["route_code"].strip(), r["stop_code"].strip()
            if rc not in route_codes:
                raise ConfigImportError(f"Unknown route_code in route_stops: {rc}")
            if sc not in stop_codes:
                raise ConfigImportError(f"Unknown stop_code in route_stops: {sc}")
            seq_map[(rc, sc)] = int(r["sequence"])

        for r in buses:
            if r["route_code"].strip() not in route_codes:
                raise ConfigImportError(f"Unknown route_code in buses: {r['route_code']}")

        for r in fares:
            rc = r["route_code"].strip()
            fr, to = r["from_stop_code"].strip(), r["to_stop_code"].strip()
            if rc not in route_codes:
                raise ConfigImportError(f"Unknown route_code in fares: {rc}")
            if (rc, fr) not in seq_map or (rc, to) not in seq_map:
                raise ConfigImportError(f"Fare stops not on route: {rc} {fr}->{to}")
            if seq_map[(rc, to)] <= seq_map[(rc, fr)]:
                raise ConfigImportError(f"Fare to.sequence must be > from: {rc} {fr}->{to}")
            float(r["amount_rupees"])
