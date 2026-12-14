"""Payment gateway abstraction.

Each gateway module (``paymob``, ``paypal``, ``thawani``, ``bank_transfer``)
exposes a subclass of ``BaseGateway`` plus a module-level ``REQUIRED_CONFIG_KEYS``
tuple. ``get_gateway(code)`` resolves config (env first, then the DB
``GatewayCredential`` row — same precedence ``apps.credentials`` documents
for platform OAuth creds) and returns a ready-to-use instance, or ``None``
if that gateway isn't configured.

There is no recurring-billing call here: Paymob and Thawani have no
dependable subscription-object API, and bank transfer can never auto-charge
by definition. Every gateway is modeled the same way instead — one checkout
per billing period, verified by ``verify_webhook`` (or, for bank transfer, by
a super admin's manual review) — so a ``Subscription`` behaves identically
regardless of which gateway paid for it. See apps/billing/models.py.
"""

from __future__ import annotations

import dataclasses
from typing import Any

from apps.billing.models import Gateway


@dataclasses.dataclass
class CheckoutSession:
    """What a gateway hands back after create_checkout(); enough to render a redirect or an iframe."""

    redirect_url: str = ""
    iframe_url: str = ""
    gateway_reference: str = ""
    raw: dict = dataclasses.field(default_factory=dict)


@dataclasses.dataclass
class GatewayEvent:
    """A verified, normalized inbound webhook event."""

    gateway_reference: str
    status: str  # "paid" | "failed" | "refunded" — normalized across gateways
    amount: str = ""
    currency: str = ""
    raw: dict = dataclasses.field(default_factory=dict)


class GatewayError(Exception):
    """Raised for any gateway HTTP/API failure. Never carries raw secrets in its message."""


class BaseGateway:
    code: str = ""

    def __init__(self, config: dict[str, Any], *, is_sandbox: bool):
        self.config = config
        self.is_sandbox = is_sandbox

    def create_checkout(self, payment) -> CheckoutSession:
        """Start a checkout for ``payment`` (an unsaved or pending apps.billing.models.Payment).

        Must return a CheckoutSession with at least one of redirect_url /
        iframe_url set, and should set gateway_reference when the gateway
        issues one up front (most do).
        """
        raise NotImplementedError

    def verify_webhook(self, request) -> GatewayEvent | None:
        """Verify an inbound webhook request and return a normalized event, or None if invalid.

        Must reject (return None) anything that doesn't verify — this is the
        only thing standing between an unauthenticated POST and a free
        subscription.
        """
        raise NotImplementedError


def _env_config(gateway: str) -> dict[str, Any] | None:
    """Env-sourced config for ``gateway``, or None if no env vars are set for it at all."""
    from django.conf import settings as s

    env_map = {
        Gateway.PAYMOB: {
            "api_key": getattr(s, "PAYMOB_API_KEY", ""),
            "integration_id": getattr(s, "PAYMOB_INTEGRATION_ID", ""),
            "iframe_id": getattr(s, "PAYMOB_IFRAME_ID", ""),
            "hmac_secret": getattr(s, "PAYMOB_HMAC_SECRET", ""),
        },
        Gateway.PAYPAL: {
            "client_id": getattr(s, "PAYPAL_CLIENT_ID", ""),
            "client_secret": getattr(s, "PAYPAL_CLIENT_SECRET", ""),
            "webhook_id": getattr(s, "PAYPAL_WEBHOOK_ID", ""),
        },
        Gateway.THAWANI: {
            "secret_key": getattr(s, "THAWANI_SECRET_KEY", ""),
            "publishable_key": getattr(s, "THAWANI_PUBLISHABLE_KEY", ""),
        },
    }
    raw = env_map.get(gateway)
    if not raw or not any(str(v).strip() for v in raw.values()):
        return None
    return raw


def resolve_gateway_config(gateway: str) -> tuple[dict[str, Any] | None, bool, bool]:
    """Resolve (config, is_enabled, is_sandbox) for ``gateway``.

    Env vars take precedence over the DB ``GatewayCredential`` row, exactly
    as ``apps.credentials`` documents for platform OAuth creds — "If a
    platform is configured in both places, the .env value takes
    precedence." Env-configured gateways are implicitly enabled (there's no
    separate on/off switch for an operator who set real keys in .env) and
    always treated as live, not sandbox — .env is how a real deployment
    ships, and PAYMOB_IS_SANDBOX-style flags would be one more thing to
    remember to unset before going live.
    """
    env_cfg = _env_config(gateway)
    if env_cfg is not None:
        return env_cfg, True, False

    from apps.billing.models import GatewayCredential

    try:
        cred = GatewayCredential.objects.get(gateway=gateway)
    except GatewayCredential.DoesNotExist:
        return None, False, True
    if not cred.is_enabled or not cred.config:
        return None, cred.is_enabled, cred.is_sandbox
    return cred.config, cred.is_enabled, cred.is_sandbox


def get_gateway(code: str) -> BaseGateway | None:
    """A ready-to-use gateway instance for ``code``, or None if it isn't configured/enabled."""
    from .bank_transfer import BankTransferGateway
    from .paymob import PaymobGateway
    from .paypal import PayPalGateway
    from .thawani import ThawaniGateway

    registry = {
        Gateway.PAYMOB: PaymobGateway,
        Gateway.PAYPAL: PayPalGateway,
        Gateway.THAWANI: ThawaniGateway,
        Gateway.BANK_TRANSFER: BankTransferGateway,
    }
    cls = registry.get(code)
    if cls is None:
        return None

    if code == Gateway.BANK_TRANSFER:
        # No API credentials; "enabled" is purely the super admin's toggle +
        # whether instructions have been filled in.
        from apps.billing.models import GatewayCredential

        cred = GatewayCredential.objects.filter(gateway=code, is_enabled=True).first()
        if not cred or not cred.instructions.strip():
            return None
        return cls({"instructions": cred.instructions}, is_sandbox=False)

    config, is_enabled, is_sandbox = resolve_gateway_config(code)
    if not is_enabled or not config:
        return None
    missing = [k for k in cls.REQUIRED_CONFIG_KEYS if not str(config.get(k, "")).strip()]
    if missing:
        return None
    return cls(config, is_sandbox=is_sandbox)


def enabled_gateways() -> list[str]:
    """Gateway codes currently usable for checkout, in display order."""
    return [code for code in Gateway.values if get_gateway(code) is not None]
