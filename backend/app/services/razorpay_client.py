from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any
from uuid import uuid4

from app.core.settings import Settings


class RazorpayClient:
    """Thin wrapper; uses mock orders when secret is placeholder."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._mock = settings.razorpay_key_secret in {"", "replace_me"}

    @property
    def is_mock(self) -> bool:
        return self._mock

    def create_order(self, amount_paise: int, receipt: str) -> dict[str, Any]:
        if self._mock:
            return {
                "id": f"order_mock_{uuid4().hex[:12]}",
                "amount": amount_paise,
                "currency": "INR",
                "receipt": receipt,
                "status": "created",
            }
        import razorpay

        client = razorpay.Client(
            auth=(self.settings.razorpay_key_id, self.settings.razorpay_key_secret)
        )
        return client.order.create(
            {"amount": amount_paise, "currency": "INR", "receipt": receipt, "payment_capture": 1}
        )

    def verify_payment_signature(
        self, order_id: str, payment_id: str, signature: str
    ) -> bool:
        if self._mock:
            expected = self.mock_signature(order_id, payment_id)
            return hmac.compare_digest(expected, signature)
        body = f"{order_id}|{payment_id}"
        expected = hmac.new(
            self.settings.razorpay_key_secret.encode(),
            body.encode(),
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, signature)

    def verify_webhook_signature(self, body: bytes, signature: str) -> bool:
        if self._mock:
            expected = hmac.new(
                self.settings.razorpay_webhook_secret.encode()
                if self.settings.razorpay_webhook_secret != "replace_me"
                else b"replace_me",
                body,
                hashlib.sha256,
            ).hexdigest()
            return hmac.compare_digest(expected, signature)
        expected = hmac.new(
            self.settings.razorpay_webhook_secret.encode(),
            body,
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, signature)

    @staticmethod
    def mock_signature(order_id: str, payment_id: str) -> str:
        body = f"{order_id}|{payment_id}"
        return hmac.new(b"replace_me", body.encode(), hashlib.sha256).hexdigest()

    @staticmethod
    def mock_webhook_signature(body: bytes, secret: bytes = b"replace_me") -> str:
        return hmac.new(secret, body, hashlib.sha256).hexdigest()
