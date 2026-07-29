from uuid import UUID as PyUUID, uuid4

from sqlalchemy import Boolean, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[PyUUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    journey_id: Mapped[PyUUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("journeys.id"), unique=True, nullable=False
    )
    user_id: Mapped[PyUUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True, index=True
    )
    razorpay_order_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    razorpay_payment_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="CREATED")
    signature_ok: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    journey = relationship("Journey", back_populates="payment")
    user = relationship("User", back_populates="payments")
