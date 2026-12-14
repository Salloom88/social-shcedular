"""Thawani (Oman) — hosted checkout session API.

Docs: https://docs.thawani.om. Thawani has no signed webhook scheme in its
public API, so — like PayPal's Orders flow in this same package — payment is
confirmed by an authenticated server-to-server GET of the session status
using our own secret key (``confirm_session``), called from the
success_url return view. That GET is trusted because *we* are the one
calling Thawani with our secret; nothing from the customer's browser is.

Amounts are in baisa (1 OMR = 1000 baisa), which is exactly why
apps.billing.models.Plan prices carry 3 decimal places.
"""

from __future__ import annotations

import logging

import httpx

from . import BaseGateway, CheckoutSession, GatewayError, GatewayEvent
from ..models import Gateway

logger = logging.getLogger(__name__)

REQUIRED_CONFIG_KEYS: tuple[str, ...] = ("secret_key", "publishable_key")

_TIMEOUT = 20

_STATUS_MAP = {
    "paid": "paid",
    "unpaid": "failed",
    "expired": "failed",
}


class ThawaniGateway(BaseGateway):
    code = Gateway.THAWANI
    REQUIRED_CONFIG_KEYS = REQUIRED_CONFIG_KEYS

    @property
    def _api_base(self) -> str:
        return "https://uatcheckout.thawani.om/api/v1" if self.is_sandbox else "https://checkout.thawani.om/api/v1"

    @property
    def _checkout_base(self) -> str:
        return "https://uatcheckout.thawani.om" if self.is_sandbox else "https://checkout.thawani.om"

    def _headers(self) -> dict:
        return {"thawani-api-key": self.config["secret_key"], "Content-Type": "application/json"}

    def create_checkout(self, payment) -> CheckoutSession:
        from django.conf import settings

        success_url = f"{settings.APP_URL}/organizations/billing/return/thawani/?payment_id={payment.id}"
        cancel_url = f"{settings.APP_URL}/organizations/billing/upgrade/"
        unit_amount = int(payment.amount * 1000)  # OMR -> baisa

        with httpx.Client(timeout=_TIMEOUT) as client:
            resp = client.post(
                f"{self._api_base}/checkout/session",
                headers=self._headers(),
                json={
                    "client_reference_id": str(payment.id),
                    "mode": "payment",
                    "products": [{"name": f"{payment.plan.name} ({payment.billing_cycle})", "quantity": 1, "unit_amount": unit_amount}],
                    "success_url": success_url,
                    "cancel_url": cancel_url,
                    "metadata": {"payment_id": str(payment.id)},
                },
            )
        if resp.status_code != 200 or not resp.json().get("success"):
            raise GatewayError(f"Thawani session creation failed (status {resp.status_code})")
        session_id = resp.json()["data"]["session_id"]
        redirect_url = f"{self._checkout_base}/pay/{session_id}?key={self.config['publishable_key']}"
        return CheckoutSession(redirect_url=redirect_url, gateway_reference=session_id, raw=resp.json()["data"])

    def confirm_session(self, session_id: str) -> GatewayEvent | None:
        with httpx.Client(timeout=_TIMEOUT) as client:
            resp = client.get(f"{self._api_base}/checkout/session/{session_id}", headers=self._headers())
        if resp.status_code != 200 or not resp.json().get("success"):
            logger.warning("Thawani session lookup failed for %s (status %s)", session_id, resp.status_code)
            return None
        data = resp.json()["data"]
        status = _STATUS_MAP.get(data.get("payment_status", ""), "failed")
        total = data.get("total_amount", 0)
        return GatewayEvent(
            gateway_reference=session_id,
            status=status,
            amount=str(total / 1000) if total else "",
            currency="OMR",
            raw=data,
        )

    def verify_webhook(self, request) -> GatewayEvent | None:
        # No signed webhook exists in Thawani's API; confirm_session() is the
        # only trustworthy confirmation path. Present for interface parity.
        return None
