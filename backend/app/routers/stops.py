from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.settings import Settings, get_settings
from app.schemas.transit import StopListResponse
from app.services.transit import TransitService

router = APIRouter(prefix="/stops", tags=["stops"])


@router.get("", response_model=StopListResponse)
def list_stops(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> StopListResponse:
    """All network stops — Plan From/To pickers (lat/lng for /journeys/plan)."""
    return TransitService(db, settings).list_stops()
