from uuid import UUID

from pydantic import BaseModel, Field


class CreateJourneyRequest(BaseModel):
    bus_code: str
    from_stop_id: UUID
    to_stop_id: UUID
    source: str = "nfc"


class CreateJourneyResponse(BaseModel):
    journey_id: UUID
    order_id: str
    amount_paise: int
    razorpay_key_id: str
    status: str


class PlanLegIn(BaseModel):
    sequence: int
    leg_type: str
    route_id: UUID | None = None
    from_stop_id: UUID | None = None
    to_stop_id: UUID | None = None
    amount_paise: int = 0
    walk_meters: int | None = None
    walk_seconds: int | None = None
    polyline: str | None = None
    instructions: str = ""
    google_line_name: str | None = None


class CreatePlanJourneyRequest(BaseModel):
    source: str = "plan"
    legs: list[PlanLegIn]
    total_amount_paise: int


class ConfirmPaymentRequest(BaseModel):
    journey_id: UUID
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str
