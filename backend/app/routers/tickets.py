from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import get_current_user_id
from app.core.settings import Settings, get_settings
from app.schemas.ticket import TicketOut
from app.services.journey import TicketService

router = APIRouter(prefix="/tickets", tags=["tickets"])


@router.get("", response_model=list[TicketOut])
def list_tickets(
    scope: str = Query(..., pattern="^(current|past)$"),
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[TicketOut]:
    return TicketService(db, settings).list_tickets(user_id, scope)


@router.get("/{ticket_id}", response_model=TicketOut)
def get_ticket(
    ticket_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TicketOut:
    return TicketService(db, settings).get_ticket(user_id, ticket_id)
