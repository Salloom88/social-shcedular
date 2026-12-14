from django.urls import path

from .webhooks import paymob_webhook, paypal_webhook

urlpatterns = [
    path("billing/paymob/", paymob_webhook, name="billing_paymob_webhook"),
    path("billing/paypal/", paypal_webhook, name="billing_paypal_webhook"),
]
