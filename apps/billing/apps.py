from django.apps import AppConfig


class BillingConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.billing"
    verbose_name = "Billing"

    def ready(self):
        from django.db.models.signals import post_migrate

        post_migrate.connect(self._register_tasks, sender=self)

    @staticmethod
    def _register_tasks(sender, **kwargs):
        from apps.billing.tasks import SUBSCRIPTION_SWEEP_INTERVAL_SECONDS, sweep_expired_subscriptions
        from apps.common.background import register_recurring_task

        register_recurring_task(
            sweep_expired_subscriptions,
            repeat=SUBSCRIPTION_SWEEP_INTERVAL_SECONDS,
            verbose_name="sweep_expired_subscriptions",
        )
