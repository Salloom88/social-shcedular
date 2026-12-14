"""Paymob (Egypt) — classic Accept API: auth token -> order -> payment key -> iframe.

Docs: https://docs.paymob.com/docs/accept-standard-redirect (classic flow).
Three chained calls are needed before a customer can pay at all, which is
why create_checkout does three httpx round-trips rather than one.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging

import httpx

from . import BaseGateway, CheckoutSession, GatewayError, GatewayEvent
from ..models import Gateway

logger = logging.getLogger(__name__)

REQUIRED_CONFIG_KEYS: tuple[str, ...] = ("api_key", "integration_id", "iframe_id", "hmac_secret")

_BASE_URL = "https://accept.paymob.com/api"
_TIMEOUT = 20

# Exact field order Paymob's "Transaction processed callback" HMAC is computed
# over — documented at https://docs.paymob.com/docs/accept-hmac and stable
# since the classic API shipped. Order matters: this is a straight
# concatenation, not a signed structure, so getting it wrong always fails
# verification rather than failing loudly.
_HMAC_FIELD_PATHS = (
    ("amount_cents",),
    ("created_at",),
    ("currency",),
    ("error_occured",),
    ("has_parent_transaction",),
    ("id",),
    ("integration_id",),
    ("is_3d_secure",),
    ("is_auth",),
    ("is_capture",),
    ("is_refunded",),
    ("is_standalone_payment",),
    ("is_voided",),
    ("order", "id"),
    ("owner",),
    ("pending",),
    ("source_data", "pan"),
    ("source_data", "sub_type"),
    ("source_data", "type"),
    ("success",),
)


def _stringify(value) -> str:
    """Paymob's HMAC source strings render JSON booleans as lowercase true/false, not Python's True/False."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return "None"
    return str(value)


def _dig(obj: dict, path: tuple[str, ...]) -> str:
    current = obj
    for key in path:
        if not isinstance(current, dict):
            return ""
        current = current.get(key)
    return _stringify(current)


class PaymobGateway(BaseGateway):
    code = Gateway.PAYMOB
    REQUIRED_CONFIG_KEYS = REQUIRED_CONFIG_KEYS

    def _auth_token(self, client: httpx.Client) -> str:
        resp = client.post(f"{_BASE_URL}/auth/tokens", json={"api_key": self.config["api_key"]})
        if resp.status_code != 201:
            raise GatewayError(f"Paymob auth failed (status {resp.status_code})")
        return resp.json()["token"]

    def create_checkout(self, payment) -> CheckoutSession:
        amount_cents = int(payment.amount * 100)
        org = payment.organization
        with httpx.Client(timeout=_TIMEOUT) as client:
            token = self._auth_token(client)

            order_resp = client.post(
                f"{_BASE_URL}/ecommerce/orders",
                json={
                    "auth_token": token,
                    "delivery_needed": False,
                    "amount_cents": amount_cents,
                    "currency": payment.currency,
                    "merchant_order_id": str(payment.id),
                    "items": [],
                },
            )
            if order_resp.status_code not in (200, 201):
                raise GatewayError(f"Paymob order creation failed (status {order_resp.status_code})")
            order_id = order_resp.json()["id"]

            # Paymob's classic payment_keys endpoint requires a full billing_data
            # block even for non-shipped digital goods — "NA" placeholders for
            # the shipping-only fields are the standard workaround (Paymob has
            # no concept of "no shipping info" in this API version).
            billing_data = {
                "apartment": "NA",
                "email": org.billing_email or "billing@example.com",
                "floor": "NA",
                "first_name": org.name[:50] or "Customer",
                "street": "NA",
                "building": "NA",
                "phone_number": "+000000000000",
                "shipping_method": "NA",
                "postal_code": "NA",
                "city": "NA",
                "country": "NA",
                "last_name": "NA",
                "state": "NA",
            }
            key_resp = client.post(
                f"{_BASE_URL}/acceptance/payment_keys",
                json={
                    "auth_token": token,
                    "amount_cents": amount_cents,
                    "expiration": 3600,
                    "order_id": order_id,
                    "billing_data": billing_data,
                    "currency": payment.currency,
                    "integration_id": self.config["integration_id"],
                },
            )
            if key_resp.status_code != 201:
                raise GatewayError(f"Paymob payment key request failed (status {key_resp.status_code})")
            payment_token = key_resp.json()["token"]

        iframe_url = f"{_BASE_URL.replace('/api', '')}/api/acceptance/iframes/{self.config['iframe_id']}?payment_token={payment_token}"
        return CheckoutSession(iframe_url=iframe_url, gateway_reference=str(order_id), raw={"order_id": order_id})

    def verify_webhook(self, request) -> GatewayEvent | None:
        """Verify the server-to-server "Transaction processed callback" POST.

        Paymob also redirects the customer's browser back with the same
        ``hmac``/transaction fields as GET query params — that redirect is
        for UX only (showing a "payment received" page) and must never be
        trusted to activate a subscription: an unauthenticated visitor can
        craft that URL by hand. Only this POST webhook, hit server-to-server
        from Paymob's own infrastructure, is checked here.
        """
        received_hmac = request.GET.get("hmac", "")
        if not received_hmac:
            return None
        try:
            payload = json.loads(request.body or b"{}")
        except ValueError:
            return None

        obj = payload.get("obj") or {}
        source = "".join(_dig(obj, path) for path in _HMAC_FIELD_PATHS)
        expected = hmac.new(self.config["hmac_secret"].encode(), source.encode(), hashlib.sha512).hexdigest()
        if not hmac.compare_digest(expected, received_hmac.lower()):
            logger.warning("Paymob webhook: HMAC did not verify")
            return None

        success = obj.get("success") is True
        return GatewayEvent(
            gateway_reference=str(obj.get("order", {}).get("id", "")),
            status="paid" if success else "failed",
            amount=str((obj.get("amount_cents") or 0) / 100),
            currency=obj.get("currency", ""),
            raw=obj,
        )
