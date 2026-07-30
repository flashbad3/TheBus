from uuid import UUID

from sqlalchemy.orm import Session, joinedload

from app.models.bus import Bus
from app.models.fare import Fare
from app.models.route import Route, RouteAlias, RouteStop
from app.models.stop import Stop


class TransitRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_active_buses(self) -> list[Bus]:
        return (
            self.db.query(Bus)
            .options(joinedload(Bus.route))
            .filter(Bus.active.is_(True))
            .order_by(Bus.bus_code)
            .all()
        )

    def get_bus_by_code(self, bus_code: str) -> Bus | None:
        return (
            self.db.query(Bus)
            .options(joinedload(Bus.route).joinedload(Route.route_stops).joinedload(RouteStop.stop))
            .filter(Bus.bus_code == bus_code, Bus.active.is_(True))
            .one_or_none()
        )

    def get_stop(self, stop_id: UUID) -> Stop | None:
        return self.db.get(Stop, stop_id)

    def get_stop_by_code(self, code: str) -> Stop | None:
        return self.db.query(Stop).filter(Stop.code == code).one_or_none()

    def list_stops(self) -> list[Stop]:
        return self.db.query(Stop).order_by(Stop.name).all()

    def list_active_routes(self) -> list[Route]:
        return (
            self.db.query(Route)
            .filter(Route.active.is_(True))
            .order_by(Route.code)
            .all()
        )

    def get_route_by_code(self, code: str) -> Route | None:
        return self.db.query(Route).filter(Route.code == code).one_or_none()

    def get_route_by_code_normalized(self, normalized_code: str) -> Route | None:
        """Case-insensitive route code match (Google may return '335e')."""
        needle = (normalized_code or "").strip().upper()
        if not needle:
            return None
        for route in self.db.query(Route).all():
            if (route.code or "").strip().upper() == needle:
                return route
        return None

    def get_route_stops(self, route_id: UUID) -> list[RouteStop]:
        return (
            self.db.query(RouteStop)
            .options(joinedload(RouteStop.stop))
            .filter(RouteStop.route_id == route_id)
            .order_by(RouteStop.sequence)
            .all()
        )

    def get_fare(self, route_id: UUID, from_stop_id: UUID, to_stop_id: UUID) -> Fare | None:
        return (
            self.db.query(Fare)
            .filter(
                Fare.route_id == route_id,
                Fare.from_stop_id == from_stop_id,
                Fare.to_stop_id == to_stop_id,
            )
            .one_or_none()
        )

    def get_max_config_version(self) -> int:
        row = self.db.query(Route.config_version).order_by(Route.config_version.desc()).first()
        return int(row[0]) if row else 0

    def get_route_alias(self, google_line_name: str) -> RouteAlias | None:
        return (
            self.db.query(RouteAlias)
            .filter(RouteAlias.google_line_name == google_line_name)
            .one_or_none()
        )

    def find_route_alias_normalized(self, normalized_name: str) -> RouteAlias | None:
        """Match alias ignoring case/extra spaces (Google line names vary)."""
        needle = (normalized_name or "").strip().upper()
        if not needle:
            return None
        for alias in self.db.query(RouteAlias).all():
            key = " ".join((alias.google_line_name or "").split()).upper()
            if key == needle:
                return alias
        return None

    def nearest_stop(
        self, route_id: UUID, lat: float, lng: float, max_meters: float
    ) -> RouteStop | None:
        stops = self.get_route_stops(route_id)
        best: RouteStop | None = None
        best_d = float("inf")
        for rs in stops:
            d = haversine_m(lat, lng, rs.stop.lat, rs.stop.lng)
            if d < best_d and d <= max_meters:
                best_d = d
                best = rs
        return best


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    from math import asin, cos, radians, sin, sqrt

    r = 6371000.0
    dlat = radians(lat2 - lat1)
    dlng = radians(lng2 - lng1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlng / 2) ** 2
    return 2 * r * asin(sqrt(a))
