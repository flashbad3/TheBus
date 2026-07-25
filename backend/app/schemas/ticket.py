from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.models.journey import JourneyLeg
from app.models.route import Route
from app.models.stop import Stop


class LegStopOut(BaseModel):
    id: UUID | None = None
    code: str | None = None
    name: str | None = None


class TicketLegOut(BaseModel):
    sequence: int
    leg_type: str
    route_code: str | None = None
    from_stop: LegStopOut | None = None
    to_stop: LegStopOut | None = None
    amount_paise: int
    walk_meters: int | None = None
    walk_seconds: int | None = None
    instructions: str = ""


class TicketOut(BaseModel):
    id: UUID
    journey_id: UUID
    ticket_number: str
    total_amount_paise: int
    amount_display: str
    qr_payload: str
    status: str
    booked_at: datetime
    valid_until: datetime
    legs: list[TicketLegOut]


def leg_to_out(
    leg: JourneyLeg,
    from_stop: Stop | None,
    to_stop: Stop | None,
    route: Route | None,
) -> TicketLegOut:
    return TicketLegOut(
        sequence=leg.sequence,
        leg_type=leg.leg_type,
        route_code=route.code if route else leg.google_line_name,
        from_stop=LegStopOut(
            id=from_stop.id if from_stop else None,
            code=from_stop.code if from_stop else None,
            name=from_stop.name if from_stop else None,
        ),
        to_stop=LegStopOut(
            id=to_stop.id if to_stop else None,
            code=to_stop.code if to_stop else None,
            name=to_stop.name if to_stop else None,
        ),
        amount_paise=leg.amount_paise,
        walk_meters=leg.walk_meters,
        walk_seconds=leg.walk_seconds,
        instructions=leg.instructions or "",
    )
