"""Platform admin ("super admin") control panel: Plans, Gateways, Subscriptions, Payments.

Everything here is gated by @require_superuser (is_superuser, not any
org-level role — see decorators.py). Superusers can also reach the raw
Django-admin CRUD for these same models (apps/billing/admin.py); this
dashboard exists for the workflows that benefit from richer UX, above all
the bank-transfer proof review queue, which needs to show the uploaded
image/PDF inline.
"""

import uuid
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.views.decorators.http import require_http_methods, require_POST

from .decorators import require_superuser
from .models import Gateway, GatewayCredential, Payment, Plan, Subscription
from .services import approve_bank_transfer, reject_bank_transfer


@require_superuser
def plans_list(request):
    plans = Plan.objects.all()
    return render(request, "billing/admin/plans.html", {"admin_active": "plans", "plans": plans})


def _save_plan_from_post(request, plan):
    plan.name = request.POST.get("name", "").strip()
    plan.slug = slugify(request.POST.get("slug", "").strip() or plan.name)
    plan.description = request.POST.get("description", "").strip()
    plan.currency = request.POST.get("currency", Plan.Currency.OMR)

    def _decimal_or(field, default=None):
        raw = request.POST.get(field, "").strip()
        if not raw:
            return default
        try:
            return Decimal(raw)
        except InvalidOperation:
            return default

    def _int_or_none(field):
        raw = request.POST.get(field, "").strip()
        return int(raw) if raw.isdigit() else None

    plan.max_workspaces = _int_or_none("max_workspaces")
    plan.max_members = _int_or_none("max_members")
    plan.price_monthly = _decimal_or("price_monthly", Decimal("0"))
    plan.price_yearly = _decimal_or("price_yearly", None)
    plan.is_active = request.POST.get("is_active") == "on"
    plan.is_public = request.POST.get("is_public") == "on"
    plan.sort_order = _int_or_none("sort_order") or 0

    make_default = request.POST.get("is_default") == "on"
    plan.save()
    if make_default:
        Plan.objects.exclude(pk=plan.pk).update(is_default=False)
        plan.is_default = True
        plan.save(update_fields=["is_default"])


@require_superuser
@require_http_methods(["GET", "POST"])
def plan_create(request):
    if request.method == "POST":
        plan = Plan(id=uuid.uuid4())
        _save_plan_from_post(request, plan)
        messages.success(request, f'Plan "{plan.name}" created.')
        return redirect("billing_admin:plans")
    return render(request, "billing/admin/plan_form.html", {"admin_active": "plans", "plan": None})


@require_superuser
@require_http_methods(["GET", "POST"])
def plan_edit(request, plan_id):
    plan = get_object_or_404(Plan, id=plan_id)
    if request.method == "POST":
        _save_plan_from_post(request, plan)
        messages.success(request, f'Plan "{plan.name}" updated.')
        return redirect("billing_admin:plans")
    return render(request, "billing/admin/plan_form.html", {"admin_active": "plans", "plan": plan})


@require_superuser
def gateways_list(request):
    configured = {c.gateway: c for c in GatewayCredential.objects.all()}
    rows = [{"code": code, "label": label, "credential": configured.get(code)} for code, label in Gateway.choices]
    return render(request, "billing/admin/gateways.html", {"admin_active": "gateways", "rows": rows})


@require_superuser
@require_http_methods(["GET", "POST"])
def gateway_edit(request, code):
    valid_codes = dict(Gateway.choices)
    if code not in valid_codes:
        messages.error(request, "Unknown gateway.")
        return redirect("billing_admin:gateways")
    credential, _ = GatewayCredential.objects.get_or_create(gateway=code)

    if request.method == "POST":
        credential.is_enabled = request.POST.get("is_enabled") == "on"
        credential.is_sandbox = request.POST.get("is_sandbox") == "on"
        credential.instructions = request.POST.get("instructions", "").strip()
        if code != Gateway.BANK_TRANSFER:
            config = {}
            for key in request.POST.get("config_keys", "").split(","):
                key = key.strip()
                if key:
                    config[key] = request.POST.get(f"config_{key}", "").strip()
            credential.config = config
        credential.updated_by = request.user
        credential.save()
        messages.success(request, f"{valid_codes[code]} settings saved.")
        return redirect("billing_admin:gateways")

    return render(request, "billing/admin/gateway_form.html", {"admin_active": "gateways", "code": code, "label": valid_codes[code], "credential": credential})


@require_superuser
def subscriptions_list(request):
    subscriptions = Subscription.objects.select_related("organization", "plan").order_by("-updated_at")
    q = request.GET.get("q", "").strip()
    if q:
        subscriptions = subscriptions.filter(organization__name__icontains=q)
    plans = Plan.objects.filter(is_active=True)
    return render(request, "billing/admin/subscriptions.html", {"admin_active": "subscriptions", "subscriptions": subscriptions[:200], "plans": plans, "q": q})


@require_superuser
@require_POST
def subscription_override(request, subscription_id):
    """Manually assign a plan/status to any org's subscription — the "control everything" lever."""
    subscription = get_object_or_404(Subscription, id=subscription_id)
    plan_id = request.POST.get("plan_id")
    status = request.POST.get("status")
    if plan_id:
        subscription.plan = get_object_or_404(Plan, id=plan_id)
    if status in Subscription.Status.values:
        subscription.status = status
    subscription.save()
    messages.success(request, f"Subscription for {subscription.organization.name} updated.")
    return redirect("billing_admin:subscriptions")


@require_superuser
def payments_list(request):
    payments = Payment.objects.select_related("organization", "plan").all()
    status = request.GET.get("status", "")
    if status in Payment.Status.values:
        payments = payments.filter(status=status)
    return render(request, "billing/admin/payments.html", {"admin_active": "payments", "payments": payments[:200], "status": status})


@require_superuser
@require_POST
def payment_review(request, payment_id):
    payment = get_object_or_404(Payment, id=payment_id, gateway=Gateway.BANK_TRANSFER)
    action = request.POST.get("action")
    note = request.POST.get("note", "").strip()
    if action == "approve" and payment.status == Payment.Status.AWAITING_REVIEW:
        approve_bank_transfer(payment, reviewed_by=request.user, note=note)
        messages.success(request, f"Approved — {payment.organization.name} is now on {payment.plan.name}.")
    elif action == "reject" and payment.status == Payment.Status.AWAITING_REVIEW:
        reject_bank_transfer(payment, reviewed_by=request.user, note=note)
        messages.success(request, "Transfer rejected.")
    return redirect("billing_admin:payments")
