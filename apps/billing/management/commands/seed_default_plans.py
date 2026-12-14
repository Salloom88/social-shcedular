from django.core.management.base import BaseCommand

from apps.billing.models import Plan

PLANS = [
    dict(
        slug="starter",
        name="Starter",
        description="For solo creators getting started.",
        max_workspaces=1,
        max_members=3,
        currency=Plan.Currency.OMR,
        price_monthly="9.000",
        is_default=False,
        sort_order=0,
    ),
    dict(
        slug="team",
        name="Team",
        description="For small marketing teams and agencies.",
        max_workspaces=3,
        max_members=10,
        currency=Plan.Currency.OMR,
        price_monthly="29.000",
        is_default=True,
        sort_order=1,
    ),
    dict(
        slug="agency",
        name="Agency",
        description="For agencies managing many clients.",
        max_workspaces=None,
        max_members=None,
        currency=Plan.Currency.OMR,
        price_monthly="79.000",
        is_default=False,
        sort_order=2,
    ),
]


class Command(BaseCommand):
    help = (
        "One-off: create the Starter/Team/Agency plans if they don't already exist. "
        "Safe to run more than once (existing slugs are left untouched, never overwritten)."
    )

    def handle(self, *args, **options):
        for data in PLANS:
            slug = data["slug"]
            if Plan.objects.filter(slug=slug).exists():
                self.stdout.write(f"skip {slug}: already exists")
                continue
            Plan.objects.create(**data)
            self.stdout.write(self.style.SUCCESS(f"created {slug}"))
