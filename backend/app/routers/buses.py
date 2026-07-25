from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.settings import Settings, get_settings
from app.schemas.transit import BusContextResponse
from app.services.transit import TransitService

router = APIRouter(prefix="/buses", tags=["buses"])


@router.get("/{bus_code}/context", response_model=BusContextResponse)
def get_bus_context(
    bus_code: str,
    lat: float | None = Query(None),
    lng: float | None = Query(None),
    boarding_stop_id: UUID | None = Query(None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> BusContextResponse:
    return TransitService(db, settings).bus_context(bus_code, lat, lng, boarding_stop_id)
