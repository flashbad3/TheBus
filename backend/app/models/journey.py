from datetime import datetime
from uuid import UUID as PyUUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class Journey(Base):
    __tablename__ = "journeys"

    id: Mapped[PyUUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[PyUUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True
    )
    origin_stop_id: Mapped[PyUUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("stops.id"), nullable=True
    )
    destination_stop_id: Mapped[PyUUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("stops.id"), nullable=True
    )
    total_amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING_PAYMENT")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user = relationship("User", back_populates="journeys")
    legs = relationship(
        "JourneyLeg", back_populates="journey", cascade="all, delete-orphan", order_by="JourneyLeg.sequence"
    )
    payment = relationship("Payment", back_populates="journey", uselist=False)
    ticket = relationship("Ticket", back_populates="journey", uselist=False)


class JourneyLeg(Base):
    __tablename__ = "journey_legs"

    id: Mapped[PyUUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    journey_id: Mapped[PyUUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("journeys.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    leg_type: Mapped[str] = mapped_column(String(16), nullable=False)
    route_id: Mapped[PyUUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("routes.id"), nullable=True
    )
    bus_id: Mapped[PyUUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("buses.id"), nullable=True
    )
    from_stop_id: Mapped[PyUUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("stops.id"), nullable=True
    )
    to_stop_id: Mapped[PyUUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("stops.id"), nullable=True
    )
    amount_paise: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    walk_meters: Mapped[int | None] = mapped_column(Integer, nullable=True)
    walk_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    polyline: Mapped[str | None] = mapped_column(Text, nullable=True)
    instructions: Mapped[str] = mapped_column(Text, nullable=False, default="")
    external_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    google_line_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    journey = relationship("Journey", back_populates="legs")
