"""Plans, subscriptions, and payments for Studio's own paid tiers.

This is a different product from ``apps.intelligence``: Intelligence is a
hosted AI add-on billed through a standalone microservice that owns Stripe
end-to-end (Studio never touches Stripe). This app is Studio's own
monetization — what an Organization pays *Studio itself* for workspace and
seat capacity — charged directly through Paymob, PayPal, Thawani, or a
manually-reviewed bank transfer.

There is no recurring-charge API common to all four gateways (bank transfer
in particular can never auto-charge), so a ``Subscription`` here is a
fixed-length period backed by one ``Payment`` per renewal, not an
auto-charged subscription object on any gateway. ``apps.billing.tasks``
sweeps subscriptions whose period has lapsed unpaid into ``past_due`` and
then ``canceled``.
"""

import uuid

from django.conf import settings
from django.db import models

from apps.common.encryption import EncryptedJSONField


class Gateway(models.TextChoices):
    PAYMOB = "paymob", "Paymob"
    PAYPAL = "paypal", "PayPal"
    THAWANI = "thawani", "Thawani"
    BANK_TRANSFER = "bank_transfer", "Bank transfer"


class Plan(models.Model):
    """A configurable pricing tier, managed by the platform super admin.

    ``max_workspaces`` / ``max_members`` of ``None`` means unlimited — used
    by the seeded "Unlimited" plan so a self-hosted deployment can keep the
    historical no-limits behaviour for every org until a super admin
    deliberately introduces paid tiers.
    """

    class Currency(models.TextChoices):
        OMR = "OMR", "Omani Rial"
        USD = "USD", "US Dollar"
        EGP = "EGP", "Egyptian Pound"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.CharField(max_length=500, blank=True, default="")

    max_workspaces = models.PositiveIntegerField(null=True, blank=True, help_text="Blank = unlimited.")
    max_members = models.PositiveIntegerField(null=True, blank=True, help_text="Blank = unlimited.")

    currency = models.CharField(max_length=3, choices=Currency.choices, default=Currency.OMR)
    # 3 decimal places so OMR's baisa subunit (1/1000 OMR) is represented
    # exactly; USD/EGP simply never populate the third digit.
    price_monthly = models.DecimalField(max_digits=10, decimal_places=3, default=0)
    price_yearly = models.DecimalField(
        max_digits=10, decimal_places=3, null=True, blank=True, help_text="Blank = 12x the monthly price."
    )

    is_active = models.BooleanField(
        default=True, help_text="Inactive plans are hidden from the upgrade page but keep existing subscribers."
    )
    is_default = models.BooleanField(
        default=False,
        help_text="Auto-assigned to every newly-created Organization. Only one plan should have this set.",
    )
    is_public = models.BooleanField(
        default=True,
        help_text="Shown on the org-facing upgrade page. Off = a custom/negotiated plan only a super admin can assign.",
    )
    sort_order = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "billing_plan"
        ordering = ["sort_order", "price_monthly"]

    def __str__(self):
        return self.name

    def price_for_cycle(self, cycle):
        if cycle == Subscription.BillingCycle.YEARLY:
            return self.price_yearly if self.price_yearly is not None else self.price_monthly * 12
        return self.price_monthly


class GatewayCredential(models.Model):
    """Per-gateway configuration, editable by the super admin.

    Mirrors the precedence rule ``apps.credentials`` already documents for
    platform OAuth credentials ("If a platform is configured in both
    places, the .env value takes precedence") — see
    ``apps.billing.gateways.resolve_gateway_config``. This table exists so a
    deployment with no .env access (managed hosting, or a super admin who
    isn't the one operating the server) can still turn a gateway on.

    ``config`` holds whichever keys that gateway's client needs; see each
    gateway module's ``REQUIRED_CONFIG_KEYS``. Bank transfer needs no API
    keys at all — only ``instructions``, shown to the customer before they
    upload proof of payment.
    """

    gateway = models.CharField(max_length=20, choices=Gateway.choices, unique=True)
    is_enabled = models.BooleanField(default=False)
    is_sandbox = models.BooleanField(default=True, help_text="Use the gateway's sandbox/test environment.")
    config = EncryptedJSONField(default=dict, blank=True)
    instructions = models.TextField(
        blank=True, default="", help_text="Bank transfer only: account details shown to the customer before upload."
    )
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        db_table = "billing_gateway_credential"

    def __str__(self):
        return self.get_gateway_display()


class Subscription(models.Model):
    """One per Organization — its current plan and billing state.

    Status lifecycle: ``active`` -> (period lapses unpaid) -> ``past_due``
    -> (grace period lapses) -> ``canceled``, at which point
    ``apps.billing.tasks.sweep_expired_subscriptions`` drops the org back to
    the default plan. A free/unlimited plan has no period at all
    (``billing_cycle="none"``, period fields null) and is never swept.
    """

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        PAST_DUE = "past_due", "Past due"
        CANCELED = "canceled", "Canceled"

    class BillingCycle(models.TextChoices):
        MONTHLY = "monthly", "Monthly"
        YEARLY = "yearly", "Yearly"
        NONE = "none", "N/A (free plan)"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.OneToOneField(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="subscription",
    )
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="subscriptions")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    billing_cycle = models.CharField(max_length=10, choices=BillingCycle.choices, default=BillingCycle.NONE)
    gateway = models.CharField(max_length=20, choices=Gateway.choices, blank=True, default="")

    current_period_start = models.DateTimeField(null=True, blank=True)
    current_period_end = models.DateTimeField(null=True, blank=True)
    # Past current_period_end, a lapsed-but-unpaid subscription has this long
    # before the sweep cancels it — see apps.billing.tasks.
    grace_period_ends_at = models.DateTimeField(null=True, blank=True)
    cancel_at_period_end = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "billing_subscription"

    def __str__(self):
        return f"Subscription({self.organization_id}, {self.plan.slug}, {self.status})"

    @property
    def is_active(self):
        return self.status == self.Status.ACTIVE

    @property
    def workspace_count(self):
        from apps.workspaces.models import Workspace

        return Workspace.objects.filter(organization_id=self.organization_id, is_archived=False).count()

    @property
    def member_count(self):
        """Members plus still-pending invitations, so a seat can't be double-booked by racing invites."""
        from django.utils import timezone

        from apps.members.models import Invitation, OrgMembership

        members = OrgMembership.objects.filter(organization_id=self.organization_id).count()
        pending_invites = Invitation.objects.filter(
            organization_id=self.organization_id,
            accepted_at__isnull=True,
            expires_at__gt=timezone.now(),
        ).count()
        return members + pending_invites

    def can_add_workspace(self):
        limit = self.plan.max_workspaces
        return limit is None or self.workspace_count < limit

    def can_add_member(self):
        limit = self.plan.max_members
        return limit is None or self.member_count < limit


class Payment(models.Model):
    """One row per attempted charge — a checkout session or a bank-transfer submission.

    ``gateway_reference`` is the gateway's own id for the charge (Paymob
    transaction id, PayPal order id, Thawani session id) and is unique
    together with ``gateway`` so a retried or replayed webhook can never
    double-count a payment as two rows.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        AWAITING_REVIEW = "awaiting_review", "Awaiting review"  # bank transfer only
        PAID = "paid", "Paid"
        FAILED = "failed", "Failed"
        REFUNDED = "refunded", "Refunded"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.CASCADE, related_name="billing_payments"
    )
    subscription = models.ForeignKey(
        Subscription, on_delete=models.SET_NULL, null=True, blank=True, related_name="payments"
    )
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="payments")
    billing_cycle = models.CharField(max_length=10, choices=Subscription.BillingCycle.choices)
    gateway = models.CharField(max_length=20, choices=Gateway.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)

    amount = models.DecimalField(max_digits=10, decimal_places=3)
    currency = models.CharField(max_length=3)

    gateway_reference = models.CharField(max_length=255, blank=True, default="", db_index=True)
    raw_payload = models.JSONField(default=dict, blank=True)

    period_start = models.DateTimeField(null=True, blank=True)
    period_end = models.DateTimeField(null=True, blank=True)

    # Bank transfer review flow only.
    proof_file = models.FileField(upload_to="billing/transfer_proofs/%Y/%m/", blank=True)
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    admin_note = models.TextField(blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "billing_payment"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["gateway", "gateway_reference"],
                condition=~models.Q(gateway_reference=""),
                name="billing_payment_unique_gateway_reference",
            ),
        ]

    def __str__(self):
        return f"Payment({self.organization_id}, {self.gateway}, {self.status}, {self.amount} {self.currency})"
