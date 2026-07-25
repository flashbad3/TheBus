from datetime import datetime
from uuid import UUID as PyUUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class Ticket(Base):
    __tablename__ = "tickets"

    id: Mapped[PyUUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    journey_id: Mapped[PyUUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("journeys.id"), unique=True, nullable=False
    )
    ticket_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    total_amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    qr_payload: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="ISSUED", index=True)
    booked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)

    journey = relationship("Journey", back_populates="ticket")
