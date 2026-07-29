from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.settings import Settings, get_settings
from app.schemas.transit import BusContextResponse, BusListResponse, BusStopsResponse
from app.services.transit import TransitService

router = APIRouter(prefix="/buses", tags=["buses"])


@router.get("", response_model=BusListResponse)
def list_buses(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> BusListResponse:
    """Active buses for the Home bus-code dropdown."""
    return TransitService(db, settings).list_buses()


@router.get("/{bus_code}/stops", response_model=BusStopsResponse)
def get_bus_stops(
    bus_code: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> BusStopsResponse:
    """All stops on the bus route — use for From-stop picker (no GPS)."""
    return TransitService(db, settings).bus_stops(bus_code)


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
