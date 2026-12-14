"""Inbound payment-gateway webhooks: Paymob and PayPal only.

Thawani has no signed webhook (confirmed server-side via confirm_session on
the return view instead, see views.py) and bank transfer has none by
definition — a human reviews it. Both views here are deliberately quiet on
anything that doesn't verify: a webhook caller that can't prove it's the
gateway gets a 403 and nothing else, never a hint about why.
"""

import logging

from django.http import HttpResponse, HttpResponseForbidden
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django_ratelimit.decorators import ratelimit

from .gateways import get_gateway
from .models import Gateway, Payment
from .services import apply_successful_payment

logger = logging.getLogger(__name__)


def _settle(gateway_code, event):
    try:
        payment = Payment.objects.get(gateway=gateway_code, gateway_reference=event.gateway_reference)
    except Payment.DoesNotExist:
        logger.warning("%s webhook: no Payment found for reference %s", gateway_code, event.gateway_reference)
        return
    except Payment.MultipleObjectsReturned:
        logger.error("%s webhook: multiple Payments share reference %s", gateway_code, event.gateway_reference)
        return

    if event.status == "paid":
        apply_successful_payment(payment)
    elif event.status == "failed" and payment.status == Payment.Status.PENDING:
        payment.status = Payment.Status.FAILED
        payment.save(update_fields=["status"])
    elif event.status == "refunded" and payment.status == Payment.Status.PAID:
        payment.status = Payment.Status.REFUNDED
        payment.save(update_fields=["status"])


@csrf_exempt
@require_POST
@ratelimit(key="ip", rate="60/m", block=True)
def paymob_webhook(request):
    gw = get_gateway(Gateway.PAYMOB)
    if gw is None:
        return HttpResponseForbidden("Paymob is not configured.")
    event = gw.verify_webhook(request)
    if event is None:
        logger.warning("Paymob webhook: signature did not verify")
        return HttpResponseForbidden("Invalid signature.")
    _settle(Gateway.PAYMOB, event)
    return HttpResponse(status=200)


@csrf_exempt
@require_POST
@ratelimit(key="ip", rate="60/m", block=True)
def paypal_webhook(request):
    gw = get_gateway(Gateway.PAYPAL)
    if gw is None:
        return HttpResponseForbidden("PayPal is not configured.")
    event = gw.verify_webhook(request)
    if event is None:
        logger.warning("PayPal webhook: signature did not verify")
        return HttpResponseForbidden("Invalid signature.")
    _settle(Gateway.PAYPAL, event)
    return HttpResponse(status=200)
