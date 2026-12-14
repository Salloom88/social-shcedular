"""Integration tests: plan limits actually block workspace creation and invites."""

from __future__ import annotations

from django.test import TestCase
from django.utils import timezone

from apps.accounts.models import User
from apps.billing.models import Plan
from apps.billing.services import ensure_subscription
from apps.members.services import create_invitation
from apps.workspaces.models import Workspace


def _make_user(email="founder@example.com"):
    return User.objects.create_user(email=email, password="testpass123", tos_accepted_at=timezone.now())


class WorkspaceLimitEnforcementTests(TestCase):
    def test_workspace_create_view_blocked_at_cap(self):
        user = _make_user()
        org = user.org_memberships.first().organization
        plan = Plan.objects.create(name="Starter", slug="starter", max_workspaces=1)
        sub = ensure_subscription(org)
        sub.plan = plan
        sub.save()

        self.client.force_login(user)
        before = Workspace.objects.filter(organization=org).count()
        self.client.post("/workspaces/create/", {"name": "Second Workspace"})
        after = Workspace.objects.filter(organization=org).count()

        self.assertEqual(before, 1)
        self.assertEqual(after, before)  # blocked, not created


class InviteLimitEnforcementTests(TestCase):
    def test_create_invitation_raises_at_member_cap(self):
        owner = _make_user("owner@example.com")
        org = owner.org_memberships.first().organization
        plan = Plan.objects.create(name="Starter", slug="starter", max_members=1)
        sub = ensure_subscription(org)
        sub.plan = plan
        sub.save()

        # org already has 1 member (the owner) == cap of 1.
        with self.assertRaises(ValueError):
            create_invitation(org, "new-teammate@example.com", "member", [], owner)

    def test_create_invitation_succeeds_under_cap(self):
        owner = _make_user("owner2@example.com")
        org = owner.org_memberships.first().organization
        plan = Plan.objects.create(name="Pro", slug="pro-2", max_members=5)
        sub = ensure_subscription(org)
        sub.plan = plan
        sub.save()

        invitation = create_invitation(org, "new-teammate2@example.com", "member", [], owner)
        self.assertIsNotNone(invitation.pk)
