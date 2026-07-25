from uuid import UUID

from pydantic import BaseModel, Field


class StopBrief(BaseModel):
    id: UUID
    code: str
    name: str
    sequence: int | None = None
    lat: float | None = None
    lng: float | None = None


class RouteBrief(BaseModel):
    code: str
    name: str


class DestinationOut(BaseModel):
    stop: StopBrief
    amount_paise: int
    amount_display: str


class BusContextResponse(BaseModel):
    bus_code: str
    route: RouteBrief
    boarding_stop: StopBrief
    destinations: list[DestinationOut]
    config_version: int
    distance_to_boarding_m: float | None = None
