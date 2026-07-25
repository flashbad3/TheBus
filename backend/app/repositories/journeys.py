from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session, joinedload

from app.models.journey import Journey, JourneyLeg
from app.models.payment import Payment
from app.models.ticket import Ticket
from app.models.enums import TicketStatus


class JourneyRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def add(self, journey: Journey) -> Journey:
        self.db.add(journey)
        self.db.flush()
        return journey

    def get(self, journey_id: UUID) -> Journey | None:
        return (
            self.db.query(Journey)
            .options(
                joinedload(Journey.legs),
                joinedload(Journey.payment),
                joinedload(Journey.ticket),
            )
            .filter(Journey.id == journey_id)
            .one_or_none()
        )

    def add_leg(self, leg: JourneyLeg) -> JourneyLeg:
        self.db.add(leg)
        self.db.flush()
        return leg


class PaymentRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def add(self, payment: Payment) -> Payment:
        self.db.add(payment)
        self.db.flush()
        return payment

    def get_by_journey(self, journey_id: UUID) -> Payment | None:
        return self.db.query(Payment).filter(Payment.journey_id == journey_id).one_or_none()

    def get_by_razorpay_payment_id(self, payment_id: str) -> Payment | None:
        return (
            self.db.query(Payment)
            .filter(Payment.razorpay_payment_id == payment_id)
            .one_or_none()
        )

    def get_by_order_id(self, order_id: str) -> Payment | None:
        return (
            self.db.query(Payment)
            .filter(Payment.razorpay_order_id == order_id)
            .one_or_none()
        )


class TicketRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def add(self, ticket: Ticket) -> Ticket:
        self.db.add(ticket)
        self.db.flush()
        return ticket

    def get(self, ticket_id: UUID) -> Ticket | None:
        return (
            self.db.query(Ticket)
            .options(joinedload(Ticket.journey).joinedload(Journey.legs))
            .filter(Ticket.id == ticket_id)
            .one_or_none()
        )

    def get_by_journey(self, journey_id: UUID) -> Ticket | None:
        return self.db.query(Ticket).filter(Ticket.journey_id == journey_id).one_or_none()

    def list_for_user(self, user_id: UUID, scope: str) -> list[Ticket]:
        now = datetime.now(UTC)
        q = (
            self.db.query(Ticket)
            .join(Journey)
            .options(joinedload(Ticket.journey).joinedload(Journey.legs))
            .filter(Journey.user_id == user_id)
        )
        if scope == "current":
            q = q.filter(Ticket.status == TicketStatus.ISSUED.value, Ticket.valid_until > now)
        elif scope == "past":
            q = q.filter(
                (Ticket.status.in_([TicketStatus.USED.value, TicketStatus.EXPIRED.value]))
                | (Ticket.valid_until <= now)
            )
        return q.order_by(Ticket.booked_at.desc()).all()
