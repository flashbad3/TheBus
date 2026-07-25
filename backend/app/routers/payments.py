from fastapi import APIRouter, Depends, Header, Request, Response
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.settings import Settings, get_settings
from app.schemas.journey import ConfirmPaymentRequest
from app.schemas.ticket import TicketOut
from app.services.journey import PaymentService

router = APIRouter(prefix="/payments", tags=["payments"])


@router.post("/confirm", response_model=TicketOut)
def confirm_payment(
    body: ConfirmPaymentRequest,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TicketOut:
    ticket, elapsed_ms = PaymentService(db, settings).confirm(
        body.journey_id,
        body.razorpay_order_id,
        body.razorpay_payment_id,
        body.razorpay_signature,
    )
    response.headers["X-TheBus-Confirm-Ms"] = f"{elapsed_ms:.1f}"
    return ticket


@router.post("/webhook")
async def payment_webhook(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    x_razorpay_signature: str = Header(default="", alias="X-Razorpay-Signature"),
) -> dict:
    body = await request.body()
    return PaymentService(db, settings).handle_webhook(body, x_razorpay_signature)
