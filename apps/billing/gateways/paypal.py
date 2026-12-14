"""PayPal — Orders v2 API (one-time CAPTURE order per billing period, not Subscriptions API).

Using Orders rather than PayPal's Subscriptions API keeps PayPal's shape
identical to Paymob/Thawani/bank transfer: one checkout per period, no
gateway-native recurring object to keep in sync. Docs:
https://developer.paypal.com/docs/api/orders/v2/
https://developer.paypal.com/docs/api/webhooks/v1/#verify-webhook-signature
"""

from __future__ import annotations

import logging

import httpx

from . import BaseGateway, CheckoutSession, GatewayError, GatewayEvent
from ..models import Gateway

logger = logging.getLogger(__name__)

REQUIRED_CONFIG_KEYS: tuple[str, ...] = ("client_id", "client_secret", "webhook_id")

_TIMEOUT = 20

_CAPTURE_EVENT_STATUS = {
    "PAYMENT.CAPTURE.COMPLETED": "paid",
    "PAYMENT.CAPTURE.DENIED": "failed",
    "PAYMENT.CAPTURE.REFUNDED": "refunded",
}


class PayPalGateway(BaseGateway):
    code = Gateway.PAYPAL
    REQUIRED_CONFIG_KEYS = REQUIRED_CONFIG_KEYS

    @property
    def _api_base(self) -> str:
        return "https://api-m.sandbox.paypal.com" if self.is_sandbox else "https://api-m.paypal.com"

    def _access_token(self, client: httpx.Client) -> str:
        resp = client.post(
            f"{self._api_base}/v1/oauth2/token",
            data={"grant_type": "client_credentials"},
            auth=(self.config["client_id"], self.config["client_secret"]),
        )
        if resp.status_code != 200:
            raise GatewayError(f"PayPal auth failed (status {resp.status_code})")
        return resp.json()["access_token"]

    def create_checkout(self, payment) -> CheckoutSession:
        from django.conf import settings

        return_url = f"{settings.APP_URL}/organizations/billing/return/paypal/?payment_id={payment.id}"
        cancel_url = f"{settings.APP_URL}/organizations/billing/upgrade/"

        with httpx.Client(timeout=_TIMEOUT) as client:
            token = self._access_token(client)
            resp = client.post(
                f"{self._api_base}/v2/checkout/orders",
                headers={"Authorization": f"Bearer {token}"},
                json={
                    "intent": "CAPTURE",
                    "purchase_units": [
                        {
                            "reference_id": str(payment.id),
                            "amount": {"currency_code": payment.currency, "value": str(payment.amount)},
                        }
                    ],
                    "application_context": {
                        "return_url": return_url,
                        "cancel_url": cancel_url,
                        "user_action": "PAY_NOW",
                    },
                },
            )
        if resp.status_code != 201:
            raise GatewayError(f"PayPal order creation failed (status {resp.status_code})")
        data = resp.json()
        approve_url = next((link["href"] for link in data.get("links", []) if link.get("rel") == "approve"), "")
        if not approve_url:
            raise GatewayError("PayPal order response had no approve link")
        return CheckoutSession(redirect_url=approve_url, gateway_reference=data["id"], raw=data)

    def capture_order(self, order_id: str) -> GatewayEvent | None:
        """Called from the return-URL view after the customer approves on PayPal.

        The order_id in the query string is only a reference the browser
        carried back; what's trusted here is PayPal's own response to this
        server-to-server call, not anything the client supplied.
        """
        with httpx.Client(timeout=_TIMEOUT) as client:
            token = self._access_token(client)
            resp = client.post(
                f"{self._api_base}/v2/checkout/orders/{order_id}/capture",
                headers={"Authorization": f"Bearer {token}"},
            )
        if resp.status_code not in (200, 201):
            logger.warning("PayPal capture failed for order %s (status %s)", order_id, resp.status_code)
            return None
        data = resp.json()
        if data.get("status") != "COMPLETED":
            return GatewayEvent(gateway_reference=order_id, status="failed", raw=data)

        capture = data["purchase_units"][0]["payments"]["captures"][0]
        amount = capture.get("amount", {})
        return GatewayEvent(
            gateway_reference=order_id,
            status="paid",
            amount=amount.get("value", ""),
            currency=amount.get("currency_code", ""),
            raw=data,
        )

    def verify_webhook(self, request) -> GatewayEvent | None:
        """Verify via PayPal's own verify-webhook-signature endpoint.

        Computing the signature locally would mean fetching and caching
        PayPal's certificate chain ourselves; calling their verification API
        is what PayPal's own docs recommend and is what this does.
        """
        import json

        try:
            event = json.loads(request.body or b"{}")
        except ValueError:
            return None

        event_type = event.get("event_type", "")
        if event_type not in _CAPTURE_EVENT_STATUS:
            return None

        verification_body = {
            "auth_algo": request.headers.get("Paypal-Auth-Algo", ""),
            "cert_url": request.headers.get("Paypal-Cert-Url", ""),
            "transmission_id": request.headers.get("Paypal-Transmission-Id", ""),
            "transmission_sig": request.headers.get("Paypal-Transmission-Sig", ""),
            "transmission_time": request.headers.get("Paypal-Transmission-Time", ""),
            "webhook_id": self.config["webhook_id"],
            "webhook_event": event,
        }
        if not all(verification_body[k] for k in ("auth_algo", "cert_url", "transmission_id", "transmission_sig", "transmission_time")):
            logger.warning("PayPal webhook: missing verification headers")
            return None

        with httpx.Client(timeout=_TIMEOUT) as client:
            token = self._access_token(client)
            resp = client.post(
                f"{self._api_base}/v1/notifications/verify-webhook-signature",
                headers={"Authorization": f"Bearer {token}"},
                json=verification_body,
            )
        if resp.status_code != 200 or resp.json().get("verification_status") != "SUCCESS":
            logger.warning("PayPal webhook: signature did not verify")
            return None

        resource = event.get("resource", {})
        amount = resource.get("amount", {})
        return GatewayEvent(
            gateway_reference=resource.get("supplementary_data", {}).get("related_ids", {}).get("order_id", "")
            or resource.get("id", ""),
            status=_CAPTURE_EVENT_STATUS[event_type],
            amount=amount.get("value", ""),
            currency=amount.get("currency_code", ""),
            raw=event,
        )
