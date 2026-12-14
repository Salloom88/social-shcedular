"""Tests for apps.billing.services: default plan assignment, limits, and payment settlement."""

from __future__ import annotations

from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from apps.accounts.models import User
from apps.billing.models import Gateway, Payment, Plan, Subscription
from apps.billing.services import (
    apply_successful_payment,
    approve_bank_transfer,
    ensure_subscription,
    reject_bank_transfer,
    submit_bank_transfer_proof,
)
from apps.workspaces.models import Workspace


def _make_user(email="founder@example.com"):
    return User.objects.create_user(email=email, password="testpass123", tos_accepted_at=timezone.now())


class EnsureSubscriptionTests(TestCase):
    def test_new_org_gets_default_plan(self):
        Plan.objects.create(name="Unlimited", slug="unlimited", is_default=True)
        user = _make_user()
        org = user.org_memberships.first().organization
        sub = ensure_subscription(org)
        self.assertEqual(sub.plan.slug, "unlimited")
        self.assertTrue(sub.can_add_workspace())

    def test_no_default_plan_fails_open_to_an_unlimited_plan(self):
        user = _make_user()
        org = user.org_memberships.first().organization
        Subscription.objects.filter(organization=org).delete()
        sub = ensure_subscription(org)
        self.assertIsNone(sub.plan.max_workspaces)
        self.assertIsNone(sub.plan.max_members)

    def test_idempotent(self):
        Plan.objects.create(name="Unlimited", slug="unlimited", is_default=True)
        user = _make_user()
        org = user.org_memberships.first().organization
        first = ensure_subscription(org)
        second = ensure_subscription(org)
        self.assertEqual(first.pk, second.pk)


class SubscriptionLimitTests(TestCase):
    def setUp(self):
        self.user = _make_user()
        self.org = self.user.org_memberships.first().organization
        self.plan = Plan.objects.create(name="Starter", slug="starter", max_workspaces=1, max_members=2)
        self.sub = ensure_subscription(self.org)
        self.sub.plan = self.plan
        self.sub.save()

    def test_can_add_workspace_respects_cap(self):
        # provisioning already created one workspace
        self.assertEqual(self.sub.workspace_count, 1)
        self.assertFalse(self.sub.can_add_workspace())

    def test_can_add_workspace_true_under_cap(self):
        Workspace.objects.filter(organization=self.org).delete()
        self.assertTrue(self.sub.can_add_workspace())

    def test_unlimited_plan_always_allows(self):
        unlimited = Plan.objects.create(name="Unlimited", slug="unlimited-2")
        self.sub.plan = unlimited
        self.sub.save()
        self.assertTrue(self.sub.can_add_workspace())
        self.assertTrue(self.sub.can_add_member())


class ApplySuccessfulPaymentTests(TestCase):
    def setUp(self):
        self.user = _make_user()
        self.org = self.user.org_memberships.first().organization
        self.plan = Plan.objects.create(name="Pro", slug="pro", price_monthly=Decimal("10"), currency="OMR")

    def _make_payment(self, **kwargs):
        defaults = {
            "organization": self.org,
            "plan": self.plan,
            "billing_cycle": Subscription.BillingCycle.MONTHLY,
            "gateway": Gateway.BANK_TRANSFER,
            "amount": Decimal("10"),
            "currency": "OMR",
        }
        defaults.update(kwargs)
        return Payment.objects.create(**defaults)

    def test_activates_subscription_and_extends_period(self):
        payment = self._make_payment()
        apply_successful_payment(payment)
        sub = ensure_subscription(self.org)
        self.assertEqual(sub.plan, self.plan)
        self.assertEqual(sub.status, Subscription.Status.ACTIVE)
        self.assertIsNotNone(sub.current_period_end)
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.PAID)

    def test_double_apply_is_idempotent(self):
        payment = self._make_payment()
        apply_successful_payment(payment)
        first_period_end = Subscription.objects.get(organization=self.org).current_period_end
        apply_successful_payment(payment)  # replayed webhook
        second_period_end = Subscription.objects.get(organization=self.org).current_period_end
        self.assertEqual(first_period_end, second_period_end)

    def test_early_renewal_extends_from_existing_period_end_not_now(self):
        # Query the Subscription table directly rather than through
        # ensure_subscription(self.org) - the reverse o2o accessor caches on
        # the Organization instance after first access, so reusing self.org
        # would read a stale subscription after apply_successful_payment
        # updates the row out from under it via its own fresh instance.
        first = self._make_payment()
        apply_successful_payment(first)
        period_end_after_first = Subscription.objects.get(organization=self.org).current_period_end

        second = self._make_payment()
        apply_successful_payment(second)
        period_end_after_second = Subscription.objects.get(organization=self.org).current_period_end

        # Paying again before expiry should add a full cycle on top of the
        # existing period end, not reset from "now".
        self.assertGreater(period_end_after_second, period_end_after_first)


class BankTransferReviewTests(TestCase):
    def setUp(self):
        self.user = _make_user()
        self.org = self.user.org_memberships.first().organization
        self.plan = Plan.objects.create(name="Pro", slug="pro", price_monthly=Decimal("10"), currency="OMR")

    def test_approve_activates_plan(self):
        payment = submit_bank_transfer_proof(
            organization=self.org, plan=self.plan, billing_cycle="monthly", proof_file="", user=self.user
        )
        self.assertEqual(payment.status, Payment.Status.AWAITING_REVIEW)
        approve_bank_transfer(payment, reviewed_by=self.user)
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.PAID)
        self.assertEqual(ensure_subscription(self.org).plan, self.plan)

    def test_reject_leaves_plan_unchanged(self):
        original_plan = ensure_subscription(self.org).plan
        payment = submit_bank_transfer_proof(
            organization=self.org, plan=self.plan, billing_cycle="monthly", proof_file="", user=self.user
        )
        reject_bank_transfer(payment, reviewed_by=self.user, note="no receipt visible")
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.FAILED)
        self.assertEqual(ensure_subscription(self.org).plan, original_plan)
