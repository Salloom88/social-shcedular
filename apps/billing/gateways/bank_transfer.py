"""Manual bank transfer: no API, no webhook — a human reviews the proof.

There is nothing to verify server-side here: the customer uploads a receipt
and a super admin approves or rejects it in the platform admin panel
(apps.billing.views_admin.review_payment). ``create_checkout`` exists only
so apps.billing.views can treat every gateway uniformly; it never redirects
anywhere, it just hands back the instructions to render on the upload page.
"""

from __future__ import annotations

from . import BaseGateway, CheckoutSession, GatewayEvent
from ..models import Gateway

REQUIRED_CONFIG_KEYS: tuple[str, ...] = ()


class BankTransferGateway(BaseGateway):
    code = Gateway.BANK_TRANSFER
    REQUIRED_CONFIG_KEYS = REQUIRED_CONFIG_KEYS

    def create_checkout(self, payment) -> CheckoutSession:
        return CheckoutSession(raw={"instructions": self.config.get("instructions", "")})

    def verify_webhook(self, request) -> GatewayEvent | None:
        # No inbound webhook exists for this gateway; nothing can ever call
        # this. Present so BaseGateway's interface is uniform across gateways.
        return None
