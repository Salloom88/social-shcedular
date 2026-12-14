"""Org-facing billing: current plan/usage, the upgrade page, and checkout.

Gated the same way apps.organizations.views gates its own settings pages
(org admin/owner via @require_org_role, relying on request.org from
RBACMiddleware) rather than apps.members.decorators.require_org_permission,
which needs an org_id URL kwarg this app's URLs don't carry — v1 is one org
per user, same as every other settings page in this codebase.
"""

import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from apps.members.decorators import require_org_role
from apps.members.models import OrgMembership

from .gateways import GatewayError, enabled_gateways, get_gateway
from .models import Gateway, Payment, Plan, Subscription
from .services import apply_successful_payment, ensure_subscription, start_checkout, submit_bank_transfer_proof
from .validators import proof_upload_name

logger = logging.getLogger(__name__)


@login_required
@require_org_role(OrgMembership.OrgRole.ADMIN)
def billing_settings(request):
    org = request.org
    subscription = ensure_subscription(org)
    payments = Payment.objects.filter(organization=org).select_related("plan")[:25]
    return render(
        request,
        "billing/org_billing.html",
        {
            "settings_active": "billing",
            "subscription": subscription,
            "plan": subscription.plan,
            "payments": payments,
            "workspace_count": subscription.workspace_count,
            "member_count": subscription.member_count,
        },
    )


@login_required
@require_org_role(OrgMembership.OrgRole.ADMIN)
@require_http_methods(["GET", "POST"])
def upgrade(request):
    org = request.org
    plans = Plan.objects.filter(is_active=True, is_public=True)
    gateways = enabled_gateways()

    if request.method == "POST":
        plan = get_object_or_404(Plan, id=request.POST.get("plan_id"), is_active=True)
        cycle = request.POST.get("billing_cycle")
        gateway_code = request.POST.get("gateway")
        if cycle not in Subscription.BillingCycle.values or gateway_code not in gateways:
            messages.error(request, "Invalid plan selection.")
            return redirect("billing:upgrade")

        if gateway_code == Gateway.BANK_TRANSFER:
            request.session["billing_bank_transfer_plan_id"] = str(plan.id)
            request.session["billing_bank_transfer_cycle"] = cycle
            return redirect("billing:bank_transfer_upload")

        try:
            payment, session = start_checkout(
                organization=org, plan=plan, billing_cycle=cycle, gateway_code=gateway_code, user=request.user
            )
        except (GatewayError, ValueError):
            logger.exception("Failed to start checkout for org %s", org.id)
            messages.error(request, "Could not start checkout with that payment method. Please try again or contact support.")
            return redirect("billing:upgrade")

        if session.iframe_url:
            return render(request, "billing/checkout_iframe.html", {"iframe_url": session.iframe_url, "payment": payment})
        if session.redirect_url:
            return redirect(session.redirect_url)
        messages.error(request, "Could not start checkout with that payment method.")
        return redirect("billing:upgrade")

    gateway_labels = dict(Gateway.choices)
    return render(
        request,
        "billing/upgrade.html",
        {
            "settings_active": "billing",
            "plans": plans,
            "gateways": gateways,
            "gateway_choices": [(code, gateway_labels[code]) for code in gateways],
            "current_plan_id": str(ensure_subscription(org).plan_id),
        },
    )


@login_required
@require_org_role(OrgMembership.OrgRole.ADMIN)
@require_http_methods(["GET", "POST"])
def bank_transfer_upload(request):
    org = request.org
    plan_id = request.session.get("billing_bank_transfer_plan_id")
    cycle = request.session.get("billing_bank_transfer_cycle")
    if not plan_id or not cycle:
        return redirect("billing:upgrade")
    plan = get_object_or_404(Plan, id=plan_id, is_active=True)
    gw = get_gateway(Gateway.BANK_TRANSFER)
    if gw is None:
        messages.error(request, "Bank transfer is not available right now.")
        return redirect("billing:upgrade")

    if request.method == "POST":
        upload = request.FILES.get("proof")
        if not upload:
            messages.error(request, "Please attach proof of your transfer.")
            return redirect("billing:bank_transfer_upload")
        safe_name = proof_upload_name(upload)
        if safe_name is None:
            messages.error(request, "Proof must be a JPEG, PNG, WebP, or PDF file under 10MB.")
            return redirect("billing:bank_transfer_upload")
        upload.name = safe_name
        submit_bank_transfer_proof(organization=org, plan=plan, billing_cycle=cycle, proof_file=upload, user=request.user)
        request.session.pop("billing_bank_transfer_plan_id", None)
        request.session.pop("billing_bank_transfer_cycle", None)
        messages.success(request, "Thanks — your transfer is awaiting review. We'll activate your plan once it's confirmed.")
        return redirect("billing:settings")

    amount = plan.price_for_cycle(cycle)
    return render(
        request,
        "billing/checkout_bank_transfer.html",
        {
            "settings_active": "billing",
            "plan": plan,
            "cycle": cycle,
            "amount": amount,
            "instructions": gw.config.get("instructions", ""),
        },
    )


@login_required
@require_org_role(OrgMembership.OrgRole.ADMIN)
def checkout_return_paypal(request):
    payment_id = request.GET.get("payment_id")
    payment = get_object_or_404(Payment, id=payment_id, organization=request.org, gateway=Gateway.PAYPAL)
    gw = get_gateway(Gateway.PAYPAL)
    if gw is None or not payment.gateway_reference:
        raise Http404
    event = gw.capture_order(payment.gateway_reference)
    if event and event.status == "paid":
        apply_successful_payment(payment)
        messages.success(request, f"Payment received — you're now on the {payment.plan.name} plan.")
    else:
        payment.status = Payment.Status.FAILED
        payment.save(update_fields=["status"])
        messages.error(request, "Your PayPal payment could not be completed.")
    return redirect("billing:settings")


@login_required
@require_org_role(OrgMembership.OrgRole.ADMIN)
def checkout_return_thawani(request):
    payment_id = request.GET.get("payment_id")
    payment = get_object_or_404(Payment, id=payment_id, organization=request.org, gateway=Gateway.THAWANI)
    gw = get_gateway(Gateway.THAWANI)
    if gw is None or not payment.gateway_reference:
        raise Http404
    event = gw.confirm_session(payment.gateway_reference)
    if event and event.status == "paid":
        apply_successful_payment(payment)
        messages.success(request, f"Payment received — you're now on the {payment.plan.name} plan.")
    else:
        payment.status = Payment.Status.FAILED
        payment.save(update_fields=["status"])
        messages.error(request, "Your Thawani payment could not be completed.")
    return redirect("billing:settings")
