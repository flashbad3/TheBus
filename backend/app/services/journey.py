from __future__ import annotations

import hashlib
import hmac
import time
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.settings import Settings
from app.models.enums import JourneyStatus, LegType, PaymentStatus, TicketStatus
from app.models.journey import Journey, JourneyLeg
from app.models.payment import Payment
from app.models.ticket import Ticket
from app.repositories.journeys import JourneyRepository, PaymentRepository, TicketRepository
from app.repositories.transit import TransitRepository
from app.schemas.journey import (
    CreateJourneyRequest,
    CreateJourneyResponse,
    JourneyStatusResponse,
    PlanLegIn,
    TicketOutLite,
)
from app.schemas.ticket import TicketOut, leg_to_out
from app.services.razorpay_client import RazorpayClient


class JourneyService:
    def __init__(self, db: Session, settings: Settings, razorpay: RazorpayClient | None = None) -> None:
        self.db = db
        self.settings = settings
        self.transit = TransitRepository(db)
        self.journeys = JourneyRepository(db)
        self.payments = PaymentRepository(db)
        self.tickets = TicketRepository(db)
        self.razorpay = razorpay or RazorpayClient(settings)

    def create_single_leg(self, user_id: UUID, body: CreateJourneyRequest) -> CreateJourneyResponse:
        bus = self.transit.get_bus_by_code(body.bus_code)
        if not bus:
            raise HTTPException(status_code=404, detail="Unknown bus_code")
        fare = self.transit.get_fare(bus.route_id, body.from_stop_id, body.to_stop_id)
        if fare is None:
            raise HTTPException(status_code=409, detail="Fare missing for selected stops")

        from_stop = self.transit.get_stop(body.from_stop_id)
        to_stop = self.transit.get_stop(body.to_stop_id)
        if not from_stop or not to_stop:
            raise HTTPException(status_code=400, detail="Invalid stops")

        journey = Journey(
            user_id=user_id,
            origin_stop_id=body.from_stop_id,
            destination_stop_id=body.to_stop_id,
            total_amount_paise=fare.amount_paise,
            status=JourneyStatus.PENDING_PAYMENT.value,
        )
        self.journeys.add(journey)
        self.journeys.add_leg(
            JourneyLeg(
                journey_id=journey.id,
                sequence=1,
                leg_type=LegType.BUS.value,
                route_id=bus.route_id,
                bus_id=bus.id,
                from_stop_id=body.from_stop_id,
                to_stop_id=body.to_stop_id,
                amount_paise=fare.amount_paise,
                instructions=f"Board {bus.route.code} {from_stop.name} → {to_stop.name}",
            )
        )
        order = self.razorpay.create_order(fare.amount_paise, receipt=f"j_{journey.id}")
        self.payments.add(
            Payment(
                journey_id=journey.id,
                user_id=user_id,
                razorpay_order_id=order["id"],
                amount_paise=fare.amount_paise,
                status=PaymentStatus.CREATED.value,
            )
        )
        self.db.commit()
        mode = "mock" if self.razorpay.is_mock else "razorpay"
        return CreateJourneyResponse(
            journey_id=journey.id,
            order_id=order["id"],
            amount_paise=fare.amount_paise,
            razorpay_key_id=self.settings.razorpay_key_id,
            status=JourneyStatus.PENDING_PAYMENT.value,
            payment_mode=mode,
        )

    def create_from_plan(
        self, user_id: UUID, legs: list[PlanLegIn], total_amount_paise: int
    ) -> CreateJourneyResponse:
        """
        Persist a multi-leg plan and create a payment order.

        Security: never trust client amounts. Reprice every BUS leg from Neon fares;
        WALK is always ₹0. Reject if any BUS leg is unpriced or totals disagree.
        """
        if not legs:
            raise HTTPException(status_code=400, detail="Plan has no legs")

        server_total = 0
        priced_legs: list[tuple[PlanLegIn, int]] = []
        for leg in legs:
            leg_type = (leg.leg_type or "").upper()
            if leg_type == "WALK":
                priced_legs.append((leg, 0))
                continue
            if leg_type != "BUS":
                raise HTTPException(status_code=400, detail=f"Unsupported leg_type: {leg.leg_type}")
            if not leg.route_id or not leg.from_stop_id or not leg.to_stop_id:
                raise HTTPException(
                    status_code=409,
                    detail=f"BUS leg {leg.sequence} missing route/stops — not payable",
                )
            fare = self.transit.get_fare(leg.route_id, leg.from_stop_id, leg.to_stop_id)
            if fare is None:
                raise HTTPException(
                    status_code=409,
                    detail=f"BUS leg {leg.sequence} has no fare in DB — not payable",
                )
            server_total += fare.amount_paise
            priced_legs.append((leg, fare.amount_paise))

        if server_total <= 0:
            raise HTTPException(status_code=409, detail="Plan not payable")
        if total_amount_paise != server_total:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Amount mismatch: client={total_amount_paise} server={server_total}. "
                    "Re-plan and try again."
                ),
            )

        # Prefer first/last *matched* stop ids for journey header
        origin = next((lg.from_stop_id for lg, _ in priced_legs if lg.from_stop_id), None)
        dest = next((lg.to_stop_id for lg, _ in reversed(priced_legs) if lg.to_stop_id), None)
        journey = Journey(
            user_id=user_id,
            origin_stop_id=origin,
            destination_stop_id=dest,
            total_amount_paise=server_total,
            status=JourneyStatus.PENDING_PAYMENT.value,
        )
        self.journeys.add(journey)
        for leg, amount in priced_legs:
            self.journeys.add_leg(
                JourneyLeg(
                    journey_id=journey.id,
                    sequence=leg.sequence,
                    leg_type=leg.leg_type,
                    route_id=leg.route_id,
                    from_stop_id=leg.from_stop_id,
                    to_stop_id=leg.to_stop_id,
                    amount_paise=amount,
                    walk_meters=leg.walk_meters,
                    walk_seconds=leg.walk_seconds,
                    polyline=leg.polyline,
                    instructions=leg.instructions,
                    google_line_name=leg.google_line_name,
                )
            )
        order = self.razorpay.create_order(server_total, receipt=f"j_{journey.id}")
        self.payments.add(
            Payment(
                journey_id=journey.id,
                user_id=user_id,
                razorpay_order_id=order["id"],
                amount_paise=server_total,
                status=PaymentStatus.CREATED.value,
            )
        )
        self.db.commit()
        mode = "mock" if self.razorpay.is_mock else "razorpay"
        return CreateJourneyResponse(
            journey_id=journey.id,
            order_id=order["id"],
            amount_paise=server_total,
            razorpay_key_id=self.settings.razorpay_key_id,
            status=JourneyStatus.PENDING_PAYMENT.value,
            payment_mode=mode,
        )

    def get_status(self, user_id: UUID, journey_id: UUID) -> JourneyStatusResponse:
        journey = self.journeys.get(journey_id)
        if not journey or journey.user_id != user_id:
            raise HTTPException(status_code=404, detail="Journey not found")
        payment = journey.payment
        ticket = journey.ticket
        ticket_lite = None
        if ticket:
            ticket_lite = TicketOutLite(
                id=ticket.id,
                ticket_number=ticket.ticket_number,
                amount_display=f"₹{ticket.total_amount_paise / 100:.0f}",
                qr_payload=ticket.qr_payload,
                status=ticket.status,
            )
        return JourneyStatusResponse(
            journey_id=journey.id,
            status=journey.status,
            amount_paise=journey.total_amount_paise,
            order_id=payment.razorpay_order_id if payment else None,
            payment_status=payment.status if payment else None,
            ticket_id=ticket.id if ticket else None,
            ticket=ticket_lite,
        )


class PaymentService:
    def __init__(self, db: Session, settings: Settings, razorpay: RazorpayClient | None = None) -> None:
        self.db = db
        self.settings = settings
        self.journeys = JourneyRepository(db)
        self.payments = PaymentRepository(db)
        self.tickets = TicketRepository(db)
        self.razorpay = razorpay or RazorpayClient(settings)
        self.ticket_svc = TicketService(db, settings)

    def confirm(
        self,
        journey_id: UUID,
        razorpay_order_id: str,
        razorpay_payment_id: str,
        razorpay_signature: str,
    ) -> tuple[TicketOut, float]:
        t0 = time.perf_counter()
        existing = self.payments.get_by_razorpay_payment_id(razorpay_payment_id)
        if existing and existing.status == PaymentStatus.PAID.value:
            ticket = self.tickets.get_by_journey(existing.journey_id)
            if ticket:
                return self.ticket_svc.to_out(ticket), (time.perf_counter() - t0) * 1000

        journey = self.journeys.get(journey_id)
        if not journey:
            raise HTTPException(status_code=404, detail="Journey not found")
        payment = journey.payment
        if not payment or payment.razorpay_order_id != razorpay_order_id:
            raise HTTPException(status_code=400, detail="Order mismatch")

        if not self.razorpay.verify_payment_signature(
            razorpay_order_id, razorpay_payment_id, razorpay_signature
        ):
            raise HTTPException(status_code=400, detail="Bad signature")

        if journey.ticket:
            return self.ticket_svc.to_out(journey.ticket), (time.perf_counter() - t0) * 1000

        payment.razorpay_payment_id = razorpay_payment_id
        payment.signature_ok = True
        payment.status = PaymentStatus.PAID.value
        payment.amount_paise = journey.total_amount_paise
        journey.status = JourneyStatus.PAID.value
        ticket = self.ticket_svc.issue(journey)
        self.db.commit()
        self.db.refresh(ticket)
        elapsed_ms = (time.perf_counter() - t0) * 1000
        return self.ticket_svc.to_out(ticket), elapsed_ms

    def handle_webhook(self, body: bytes, signature: str) -> dict:
        if not self.razorpay.verify_webhook_signature(body, signature):
            raise HTTPException(status_code=400, detail="Bad webhook signature")
        import json

        payload = json.loads(body.decode("utf-8"))
        event = payload.get("event")
        if event != "payment.captured":
            return {"status": "ignored"}
        entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
        order_id = entity.get("order_id")
        payment_id = entity.get("id")
        if not order_id or not payment_id:
            return {"status": "ignored"}
        payment = self.payments.get_by_order_id(order_id)
        if not payment:
            return {"status": "unknown_order"}
        existing_ticket = self.tickets.get_by_journey(payment.journey_id)
        if existing_ticket:
            return {"status": "ok", "ticket_id": str(existing_ticket.id)}
        journey = self.journeys.get(payment.journey_id)
        if not journey:
            return {"status": "missing_journey"}
        payment.razorpay_payment_id = payment_id
        payment.signature_ok = True
        payment.status = PaymentStatus.PAID.value
        journey.status = JourneyStatus.PAID.value
        ticket = self.ticket_svc.issue(journey)
        self.db.commit()
        return {"status": "issued", "ticket_id": str(ticket.id)}


class TicketService:
    def __init__(self, db: Session, settings: Settings) -> None:
        self.db = db
        self.settings = settings
        self.tickets = TicketRepository(db)
        self.transit = TransitRepository(db)

    def issue(self, journey: Journey) -> Ticket:
        existing = self.tickets.get_by_journey(journey.id)
        if existing:
            return existing
        ticket_id = uuid4()
        now = datetime.now(UTC)
        ticket_number = f"TB{now.strftime('%y%m%d%H%M%S')}{str(ticket_id)[:6].upper()}"
        valid_until = now + timedelta(hours=self.settings.ticket_valid_hours)
        qr = self._sign_qr(ticket_id, journey.id, valid_until)
        ticket = Ticket(
            id=ticket_id,
            journey_id=journey.id,
            ticket_number=ticket_number,
            total_amount_paise=journey.total_amount_paise,
            qr_payload=qr,
            status=TicketStatus.ISSUED.value,
            booked_at=now,
            valid_until=valid_until,
        )
        return self.tickets.add(ticket)

    def _sign_qr(self, ticket_id: UUID, journey_id: UUID, valid_until: datetime) -> str:
        payload = f"{ticket_id}|{journey_id}|{int(valid_until.timestamp())}"
        sig = hmac.new(
            self.settings.ticket_hmac_secret.encode(),
            payload.encode(),
            hashlib.sha256,
        ).hexdigest()
        return f"{payload}|{sig}"

    def to_out(self, ticket: Ticket) -> TicketOut:
        journey = ticket.journey
        legs = []
        for leg in sorted(journey.legs, key=lambda x: x.sequence):
            from_stop = self.transit.get_stop(leg.from_stop_id) if leg.from_stop_id else None
            to_stop = self.transit.get_stop(leg.to_stop_id) if leg.to_stop_id else None
            route = None
            if leg.route_id:
                from app.models.route import Route

                route = self.db.get(Route, leg.route_id)
            legs.append(leg_to_out(leg, from_stop, to_stop, route))
        return TicketOut(
            id=ticket.id,
            journey_id=ticket.journey_id,
            ticket_number=ticket.ticket_number,
            total_amount_paise=ticket.total_amount_paise,
            amount_display=f"₹{ticket.total_amount_paise / 100:.0f}",
            qr_payload=ticket.qr_payload,
            status=ticket.status,
            booked_at=ticket.booked_at,
            valid_until=ticket.valid_until,
            legs=legs,
        )

    def list_tickets(self, user_id: UUID, scope: str) -> list[TicketOut]:
        return [self.to_out(t) for t in self.tickets.list_for_user(user_id, scope)]

    def get_ticket(self, user_id: UUID, ticket_id: UUID) -> TicketOut:
        ticket = self.tickets.get(ticket_id)
        if not ticket or ticket.journey.user_id != user_id:
            raise HTTPException(status_code=404, detail="Ticket not found")
        return self.to_out(ticket)
