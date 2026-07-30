from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.settings import Settings
from app.repositories.transit import TransitRepository, haversine_m
from app.schemas.transit import (
    BusContextResponse,
    BusListItem,
    BusListResponse,
    BusStopsResponse,
    DestinationOut,
    RouteBrief,
    StopBrief,
    StopListResponse,
)


class TransitService:
    def __init__(self, db: Session, settings: Settings) -> None:
        self.repo = TransitRepository(db)
        self.settings = settings

    def list_buses(self) -> BusListResponse:
        buses = self.repo.list_active_buses()
        return BusListResponse(
            buses=[
                BusListItem(
                    bus_code=b.bus_code,
                    route=RouteBrief(code=b.route.code, name=b.route.name),
                )
                for b in buses
            ]
        )

    def list_stops(self) -> StopListResponse:
        return StopListResponse(
            stops=[
                StopBrief(id=s.id, code=s.code, name=s.name, lat=s.lat, lng=s.lng)
                for s in self.repo.list_stops()
            ]
        )

    def _route_stop_briefs(self, route_stops) -> list[StopBrief]:
        return [
            StopBrief(
                id=rs.stop.id,
                code=rs.stop.code,
                name=rs.stop.name,
                sequence=rs.sequence,
                lat=rs.stop.lat,
                lng=rs.stop.lng,
            )
            for rs in route_stops
        ]

    def bus_stops(self, bus_code: str) -> BusStopsResponse:
        bus = self.repo.get_bus_by_code(bus_code)
        if not bus or not bus.active:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown bus_code")
        route_stops = self.repo.get_route_stops(bus.route_id)
        if not route_stops:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Route has no stops")
        return BusStopsResponse(
            bus_code=bus.bus_code,
            route=RouteBrief(code=bus.route.code, name=bus.route.name),
            stops=self._route_stop_briefs(route_stops),
            config_version=bus.route.config_version,
        )

    def bus_context(
        self, bus_code: str, lat: float | None, lng: float | None, boarding_stop_id: UUID | None = None
    ) -> BusContextResponse:
        bus = self.repo.get_bus_by_code(bus_code)
        if not bus or not bus.active:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown bus_code")

        route_stops = self.repo.get_route_stops(bus.route_id)
        if not route_stops:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Route has no stops")

        boarding = None
        if boarding_stop_id:
            boarding = next((rs for rs in route_stops if rs.stop_id == boarding_stop_id), None)
            if boarding is None:
                raise HTTPException(status_code=400, detail="Boarding stop not on route")
        elif lat is not None and lng is not None:
            boarding = self.repo.nearest_stop(
                bus.route_id, lat, lng, self.settings.boarding_radius_meters
            )

        if boarding is None:
            # Fallback: first stop (manual pick UI can override via boarding_stop_id)
            boarding = route_stops[0]

        destinations: list[DestinationOut] = []
        for rs in route_stops:
            if rs.sequence <= boarding.sequence:
                continue
            fare = self.repo.get_fare(bus.route_id, boarding.stop_id, rs.stop_id)
            if fare is None:
                continue
            destinations.append(
                DestinationOut(
                    stop=StopBrief(
                        id=rs.stop.id,
                        code=rs.stop.code,
                        name=rs.stop.name,
                        sequence=rs.sequence,
                        lat=rs.stop.lat,
                        lng=rs.stop.lng,
                    ),
                    amount_paise=fare.amount_paise,
                    amount_display=f"₹{fare.amount_paise / 100:.0f}",
                )
            )

        return BusContextResponse(
            bus_code=bus.bus_code,
            route=RouteBrief(code=bus.route.code, name=bus.route.name),
            boarding_stop=StopBrief(
                id=boarding.stop.id,
                code=boarding.stop.code,
                name=boarding.stop.name,
                sequence=boarding.sequence,
                lat=boarding.stop.lat,
                lng=boarding.stop.lng,
            ),
            destinations=destinations,
            route_stops=self._route_stop_briefs(route_stops),
            config_version=bus.route.config_version,
            distance_to_boarding_m=(
                haversine_m(lat, lng, boarding.stop.lat, boarding.stop.lng)
                if lat is not None and lng is not None
                else None
            ),
        )
