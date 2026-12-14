"""Plan assignment, checkout initiation, and payment-settlement logic.

Kept separate from views.py and gateways/ so the same logic backs the
org-facing checkout view, the webhook handlers, and the management-command
backfill for orgs created before this app existed.
"""

from __future__ import annotations

import logging

from dateutil.relativedelta import relativedelta
from django.db import transaction
from django.utils import timezone

from .models import Gateway, Payment, Plan, Subscription

logger = logging.getLogger(__name__)

# How long a past_due subscription is allowed to stay past its period end
# before the sweep cancels it and drops the org back to the default plan.
GRACE_PERIOD_DAYS = 3


def get_default_plan() -> Plan | None:
    return Plan.objects.filter(is_default=True, is_active=True).first()


def ensure_subscription(organization) -> Subscription:
    """The org's Subscription, creating one on the default plan if it has none.

    Called on every new Organization (apps.accounts.signals) and defensively
    anywhere a Subscription is read, so an org created before this app
    existed — or before any Plan had is_default=True — still gets a working
    (if permissive) row rather than raising.
    """
    try:
        return organization.subscription
    except Subscription.DoesNotExist:
        pass

    plan = get_default_plan()
    if plan is None:
        # No default plan configured yet (e.g. mid-migration, or a fresh
        # deployment before the super admin has set one). Fail open with an
        # unlimited plan created on the fly rather than raising — nothing
        # about creating an Organization should ever depend on billing setup
        # having happened first.
        plan, _ = Plan.objects.get_or_create(
            slug="unlimited",
            defaults={"name": "Unlimited", "is_default": True, "is_public": False},
        )

    subscription, _ = Subscription.objects.get_or_create(
        organization=organization,
        defaults={"plan": plan, "status": Subscription.Status.ACTIVE},
    )
    return subscription


def start_checkout(*, organization, plan: Plan, billing_cycle: str, gateway_code: str, user) -> tuple[Payment, object]:
    """Create a pending Payment and open a checkout session for it.

    Returns (payment, CheckoutSession). Raises gateways.GatewayError if the
    gateway call itself fails; the Payment row is kept either way (as
    "pending") so a failed checkout attempt is still visible to the org and
    to the super admin, not silently lost.
    """
    from .gateways import get_gateway

    gw = get_gateway(gateway_code)
    if gw is None:
        raise ValueError(f"Gateway {gateway_code!r} is not configured or enabled.")

    amount = plan.price_for_cycle(billing_cycle)
    payment = Payment.objects.create(
        organization=organization,
        plan=plan,
        billing_cycle=billing_cycle,
        gateway=gateway_code,
        amount=amount,
        currency=plan.currency,
        submitted_by=user,
    )
    session = gw.create_checkout(payment)
    if session.gateway_reference:
        payment.gateway_reference = session.gateway_reference
        payment.save(update_fields=["gateway_reference"])
    return payment, session


@transaction.atomic
def apply_successful_payment(payment: Payment) -> None:
    """Mark ``payment`` paid and extend/activate its Organization's subscription.

    Idempotent: a payment already marked paid is left alone, so a replayed
    webhook or a double confirm-session call can never double-extend a
    subscription's period.
    """
    payment = Payment.objects.select_for_update().get(pk=payment.pk)
    if payment.status == Payment.Status.PAID:
        return

    now = timezone.now()
    delta = relativedelta(years=1) if payment.billing_cycle == Subscription.BillingCycle.YEARLY else relativedelta(months=1)

    subscription = ensure_subscription(payment.organization)
    subscription = Subscription.objects.select_for_update().get(pk=subscription.pk)

    # Early renewal extends from the existing period end rather than "now",
    # so paying before expiry never costs the org the days it already paid
    # for. A lapsed-or-first-time payment starts the new period from now.
    period_start = subscription.current_period_end if subscription.status == Subscription.Status.ACTIVE and subscription.current_period_end and subscription.current_period_end > now else now
    period_end = period_start + delta

    subscription.plan = payment.plan
    subscription.status = Subscription.Status.ACTIVE
    subscription.billing_cycle = payment.billing_cycle
    subscription.gateway = payment.gateway
    subscription.current_period_start = period_start
    subscription.current_period_end = period_end
    subscription.grace_period_ends_at = None
    subscription.cancel_at_period_end = False
    subscription.save()

    payment.status = Payment.Status.PAID
    payment.paid_at = now
    payment.period_start = period_start
    payment.period_end = period_end
    payment.subscription = subscription
    payment.save(update_fields=["status", "paid_at", "period_start", "period_end", "subscription"])

    logger.info("Subscription for org %s activated on plan %s until %s", subscription.organization_id, payment.plan.slug, period_end)


def downgrade_to_default(subscription: Subscription) -> None:
    """Drop a canceled subscription back to the default plan, unlimited-period."""
    default_plan = get_default_plan()
    if default_plan is None:
        return
    subscription.plan = default_plan
    subscription.status = Subscription.Status.ACTIVE
    subscription.billing_cycle = Subscription.BillingCycle.NONE
    subscription.gateway = ""
    subscription.current_period_start = None
    subscription.current_period_end = None
    subscription.grace_period_ends_at = None
    subscription.cancel_at_period_end = False
    subscription.save()


def submit_bank_transfer_proof(*, organization, plan: Plan, billing_cycle: str, proof_file, user) -> Payment:
    """Create a Payment awaiting a super admin's manual review."""
    amount = plan.price_for_cycle(billing_cycle)
    return Payment.objects.create(
        organization=organization,
        plan=plan,
        billing_cycle=billing_cycle,
        gateway=Gateway.BANK_TRANSFER,
        status=Payment.Status.AWAITING_REVIEW,
        amount=amount,
        currency=plan.currency,
        proof_file=proof_file,
        submitted_by=user,
    )


def approve_bank_transfer(payment: Payment, *, reviewed_by, note: str = "") -> None:
    payment.reviewed_by = reviewed_by
    payment.reviewed_at = timezone.now()
    payment.admin_note = note
    payment.save(update_fields=["reviewed_by", "reviewed_at", "admin_note"])
    apply_successful_payment(payment)


def reject_bank_transfer(payment: Payment, *, reviewed_by, note: str = "") -> None:
    payment.status = Payment.Status.FAILED
    payment.reviewed_by = reviewed_by
    payment.reviewed_at = timezone.now()
    payment.admin_note = note
    payment.save(update_fields=["status", "reviewed_by", "reviewed_at", "admin_note"])
