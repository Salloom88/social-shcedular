"""Daily sweep that ages out unpaid subscriptions.

There is no gateway-native recurring charge in this app (see models.py), so
nothing ever auto-renews a subscription — a lapsed period just sits there
until either the org pays again or this sweep moves it along:
active -> past_due (period ended) -> canceled (grace period also elapsed),
at which point the org drops back to the default plan.
"""

import logging
from datetime import timedelta

from background_task import background
from django.utils import timezone

from .models import Subscription
from .services import GRACE_PERIOD_DAYS, downgrade_to_default

logger = logging.getLogger(__name__)

SUBSCRIPTION_SWEEP_INTERVAL_SECONDS = 60 * 60 * 6  # every 6 hours


def sweep_expired_subscriptions_now():
    now = timezone.now()

    lapsed = Subscription.objects.filter(
        status=Subscription.Status.ACTIVE,
        current_period_end__lt=now,
    ).exclude(billing_cycle=Subscription.BillingCycle.NONE)
    for subscription in lapsed:
        subscription.status = Subscription.Status.PAST_DUE
        subscription.grace_period_ends_at = now + timedelta(days=GRACE_PERIOD_DAYS)
        subscription.save(update_fields=["status", "grace_period_ends_at"])
        logger.info("Subscription for org %s is past due (period ended %s)", subscription.organization_id, subscription.current_period_end)

    overdue = Subscription.objects.filter(
        status=Subscription.Status.PAST_DUE,
        grace_period_ends_at__lt=now,
    )
    for subscription in overdue:
        org_id = subscription.organization_id
        downgrade_to_default(subscription)
        logger.info("Subscription for org %s canceled after grace period; downgraded to default plan", org_id)


@background(schedule=0)
def sweep_expired_subscriptions():
    sweep_expired_subscriptions_now()
