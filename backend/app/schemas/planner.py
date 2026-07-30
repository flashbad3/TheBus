from uuid import UUID

from pydantic import BaseModel, Field


class LatLng(BaseModel):
    lat: float
    lng: float


class PlanJourneyRequest(BaseModel):
    origin: LatLng
    destination: LatLng
    departure_time: str | None = None


class StopRef(BaseModel):
    id: UUID | None = None
    code: str | None = None
    name: str
    lat: float | None = None
    lng: float | None = None


class PlanLegOut(BaseModel):
    sequence: int
    leg_type: str
    route_id: UUID | None = None
    route_code: str | None = None
    google_line_name: str | None = None
    from_stop: StopRef
    to_stop: StopRef
    amount_paise: int = 0
    walk_meters: int | None = None
    walk_seconds: int | None = None
    polyline: str | None = None
    instructions: str = ""


class PlanJourneyResponse(BaseModel):
    planner_engine: str
    legs: list[PlanLegOut]
    total_amount_paise: int
    amount_display: str
    payable: bool
    # Sequence numbers of BUS legs we could not match/price from Neon
    unpriced_bus_legs: list[int] = Field(default_factory=list)
