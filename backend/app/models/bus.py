from uuid import UUID as PyUUID, uuid4

from sqlalchemy import Boolean, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class Bus(Base):
    __tablename__ = "buses"

    id: Mapped[PyUUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    bus_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    route_id: Mapped[PyUUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("routes.id"), nullable=False
    )
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    route = relationship("Route", back_populates="buses")
