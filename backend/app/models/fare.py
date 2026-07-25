from uuid import UUID as PyUUID, uuid4

from sqlalchemy import ForeignKey, Integer, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class Fare(Base):
    __tablename__ = "fares"
    __table_args__ = (
        UniqueConstraint("route_id", "from_stop_id", "to_stop_id", name="uq_fare_pair"),
    )

    id: Mapped[PyUUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    route_id: Mapped[PyUUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("routes.id"), nullable=False
    )
    from_stop_id: Mapped[PyUUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("stops.id"), nullable=False
    )
    to_stop_id: Mapped[PyUUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("stops.id"), nullable=False
    )
    amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)

    route = relationship("Route", back_populates="fares")
