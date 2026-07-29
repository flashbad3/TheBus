from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, model_validator
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import get_current_user_id
from app.core.settings import Settings, get_settings
from app.schemas.journey import (
    CreateJourneyRequest,
    CreateJourneyResponse,
    JourneyStatusResponse,
    PlanLegIn,
)
from app.schemas.planner import PlanJourneyRequest, PlanJourneyResponse
from app.services.journey import JourneyService
from app.services.planner import PlannerService

router = APIRouter(prefix="/journeys", tags=["journeys"])


class CreateJourneyBody(BaseModel):
    source: str = "nfc"
    bus_code: str | None = None
    from_stop_id: UUID | None = None
    to_stop_id: UUID | None = None
    legs: list[PlanLegIn] | None = None
    total_amount_paise: int | None = None

    @model_validator(mode="after")
    def validate_source(self) -> "CreateJourneyBody":
        if self.source == "plan":
            if not self.legs or self.total_amount_paise is None:
                raise ValueError("plan source requires legs and total_amount_paise")
        else:
            if not self.bus_code or not self.from_stop_id or not self.to_stop_id:
                raise ValueError("nfc source requires bus_code, from_stop_id, to_stop_id")
        return self


@router.post("/plan", response_model=PlanJourneyResponse)
def plan_journey(
    body: PlanJourneyRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PlanJourneyResponse:
    return PlannerService(db, settings).plan(body)


@router.get("/{journey_id}", response_model=JourneyStatusResponse)
def get_journey_status(
    journey_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> JourneyStatusResponse:
    """Poll after pay QR / Checkout — returns ticket when issued."""
    return JourneyService(db, settings).get_status(user_id, journey_id)


@router.post("", response_model=CreateJourneyResponse)
def create_journey(
    body: CreateJourneyBody,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CreateJourneyResponse:
    svc = JourneyService(db, settings)
    if body.source == "plan":
        assert body.legs is not None and body.total_amount_paise is not None
        return svc.create_from_plan(user_id, body.legs, body.total_amount_paise)
    return svc.create_single_leg(
        user_id,
        CreateJourneyRequest(
            bus_code=body.bus_code or "",
            from_stop_id=body.from_stop_id,  # type: ignore[arg-type]
            to_stop_id=body.to_stop_id,  # type: ignore[arg-type]
            source=body.source,
        ),
    )
